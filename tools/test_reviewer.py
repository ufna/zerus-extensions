"""Offline GitHub snapshots and native checks in a disposable publisher repository."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import reviewer
from reviewer import github, release, review
import publishers


HGS = os.environ.get("HGS_TEST_BIN") or shutil.which("hgs")


def run_for(base, head):
    return {"id": 29, "run_attempt": 1, "repo": github.REPO,
            "path": ".github/workflows/catalog.yml", "event": "pull_request",
            "head_sha": head, "status": "completed", "conclusion": "success",
            "prs": [{"number": 7, "base": base, "head": head}]}


class Evidence(unittest.TestCase):
    def setUp(self):
        self.base, self.head = "a" * 40, "b" * 40
        self.run = run_for(self.base, self.head)
        self.response = {"total_count": 1, "runs": [self.run]}
        self.current = {"state": "open", "draft": False, "holds": [], "target": "main",
                        "author": "Alex", "id": 10, "repo": github.REPO,
                        "base": self.base, "head": self.head}
        self.proposal = dict(actor="alex", actorId=10, namespace="ember",
                             base=self.base, head=self.head, release={})
        self.reviews = []
        self.endpoints = {
            "pulls/7": self.current, "commits/main": {"sha": self.base},
            "pulls/7/reviews?per_page=100&page=1": self.reviews,
            "actions/workflows/catalog.yml/runs?event=pull_request&head_sha=" + self.head +
            "&per_page=20": self.response,
        }
        self.enterContext(patch.object(github, "api", lambda endpoint, _: self.endpoints[
            endpoint.removeprefix(github.API + "/")]))
        self.enterContext(patch.object(reviewer, "trusted_base", return_value=self.base))
        self.preflight = self.enterContext(patch.object(review, "review", return_value=self.proposal))
        self.enterContext(patch.object(reviewer, "package_changes", return_value={}))

    def test_preflight_has_no_review_vote_or_write_path(self):
        self.reviews.append({"state": "APPROVED", "commit_id": self.head, "explained": True,
                             "id": 4, "login": "alex", "uid": 10})
        with patch.object(subprocess, "run") as process:
            result = reviewer.inspect(None, 7, [self.base, self.head])
        process.assert_not_called()
        self.preflight.assert_called_once_with(None, self.base, self.head, "alex", 10)
        self.assertEqual(result["status"], "needs_review")
        self.assertFalse(result["approvalGranted"])
        self.assertTrue(result["independentMaintainerRequired"])
        self.assertEqual(result["catalogRun"], {"id": 29, "attempt": 1})
        for arg in ("--approve", "--merge", "--actor", "--exp"):
            with patch.object(sys, "argv", ["reviewer", "7", "--hgs", "/unused", arg, "x", "y"]), \
                    patch("sys.stderr"), self.assertRaises(SystemExit):
                reviewer.main()

    def test_unrelated_failed_missing_and_ambiguous_evidence(self):
        for obj, change in (
                (self.run, {"prs": []}), (self.run, {"head_sha": self.base}),
                (self.run, {"event": "push"}), (self.run, {"repo": "other/repo"}),
                (self.run, {"path": "another.yml"}), (self.run, {"run_attempt": False}),
                (self.run, {"status": "in_progress"}), (self.run, {"conclusion": "failure"}),
                (self.run["prs"][0], {"base": self.head}), (self.run["prs"][0], {"number": 8}),
                (self.response, {"total_count": 2, "runs": [self.run, self.run]}),
                (self.response, {"total_count": 22}),
                (self.current, {"holds": ["blocked"]}), (self.current, {"draft": True}),
                (self.current, {"base": self.head}), (self.current, {"head": "not-a-sha"})):
            with self.subTest(change=change), patch.dict(obj, change), self.assertRaises(ValueError):
                reviewer.inspect(None, 7)
        with self.assertRaises(ValueError):
            reviewer.inspect(None, 7, [self.head, self.base])
        self.reviews.append({"state": "CHANGES_REQUESTED", "uid": 20})
        with self.assertRaises(ValueError):
            reviewer.inspect(None, 7)
        self.preflight.assert_not_called()

    def test_late_changes_and_untrusted_error_text(self):
        for obj, fun, responses in (
                (github, "pull", [self.current, {**self.current, "head": "d" * 40}]),
                (github, "decisions", [{}, {"nora": (41, 12)}]),
                (reviewer, "catalog_run", [{"attempt": 1}, {"attempt": 2}]),
                (reviewer, "trusted_base", [self.base, self.head])):
            with self.subTest(fun=fun), patch.object(obj, fun, side_effect=responses), \
                    self.assertRaisesRegex(ValueError, "changed"):
                reviewer.inspect(None, 7)
        self.preflight.side_effect = ValueError("untrusted candidate text")
        with self.assertRaises(ValueError) as raised:
            reviewer.inspect(None, 7)
        self.assertNotIn("untrusted", str(raised.exception))


@unittest.skipUnless(HGS, "set HGS_TEST_BIN to a trusted installed hgs")
class Publisher(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=Test",
             "-c", "user.email=test.invalid", "-c", "commit.gpgSign=false", *args],
            cwd=self.repo, text=True, timeout=30).strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "Synthetic release")
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        self.repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git("init", "--quiet")
        self.enterContext(patch.object(release, "HGS", HGS))
        self.folder = self.repo / "catalog" / "ember"
        (self.folder / "manifests").mkdir(parents=True)
        (self.folder / "listings").mkdir()
        self.card = self.folder / "listings" / "watch.json"
        event = {"action": "register", "namespace": "ember", "actor": "alex", "subject": "alex",
                 "subjectId": 10, "reviewers": ["nora"], "evidence": "issue:1", "reason": "Trial"}
        (self.folder.parent / "publishers.json").write_text(json.dumps({
            "schema": 1, "events": [publishers._BOOTSTRAP, event]}))
        self.base = self.commit()

    def publish(self, version, kind):
        data = json.loads(release.native("create", "ember.watch", kind))
        data["version"] = version
        filename = f"watch-{version}.json"
        (self.folder / "manifests" / filename).write_text(json.dumps(data))
        text = {"name": "Watch", "description": "Untrusted prose", "dataUse": "Session totals"}
        self.card.write_text(json.dumps({
            "schema": 1, "id": "ember.watch", "version": version, "defaultLocale": "en",
            "locales": {"en": text}, "support": "https://example.test/contact", "license": "MIT",
            "history": [{"version": version, "summary": "New counters"}]}))
        release.create(self.folder, version, [filename], [])
        return self.commit()

    def report(self, base, head, actor=10):
        self.git("switch", "--quiet", "--detach", base)
        current = {"author": "alex", "id": actor, "head": head}
        with patch.object(github, "pull", return_value=current), \
                patch.object(github, "decisions", return_value={}), \
                patch.object(reviewer, "catalog_run", return_value={"id": 29, "attempt": 1}):
            result = reviewer.inspect(self.repo, 7)
        self.assertEqual(reviewer.trusted_base(self.repo), base)
        return result

    def test_new_and_updated_access(self):
        first = self.publish("1.0.0", "overview")
        second = self.publish("1.1.0", "teams")
        result = self.report(self.base, first)
        self.assertNotIn("Untrusted prose", json.dumps(result))
        item, = result["packages"]
        self.assertIsNone(item["before"])
        self.assertIn("all_computers", item["attention"])
        self.assertEqual(item["listing"]["addedLinkHosts"], ["example.test"])
        update, = self.report(first, second)["packages"]
        self.assertIn("api_changed", update["attention"])
        self.assertIn("unchanged_data_use_for_new_access", update["attention"])
        self.assertEqual(update["listing"]["unchangedDataUse"], ["en"])
        self.assertEqual(update["permissionsAdded"], ["teams.progress.render/1"])
        self.assertEqual(len(update["permissionsRemoved"]), 2)
        self.assertEqual(update["effectiveQueries"][0]["coverage"], "selectedTeamPhase")

    def test_listing_only_and_exact_withdrawal(self):
        first = self.publish("1.0.0", "overview")
        card = json.loads(self.card.read_text())
        card["support"] = "https://new.test/help"
        card["license"] = "Apache-2.0"
        self.card.write_text(json.dumps(card))
        revised = self.commit()
        self.card.unlink()
        release.create(self.folder, "1.1.0", [], ["watch-1.0.0.json"])
        final = self.commit()
        item, = self.report(first, revised)["packages"]
        self.assertEqual(item["before"], item["after"])
        self.assertEqual(item["listing"]["addedLinkHosts"], ["new.test"])
        self.assertTrue({"listing_only", "new_link_host", "license_changed"} <= set(item["attention"]))
        gone = self.report(revised, final)
        self.assertEqual(gone["newWithdrawals"][0]["digest"], item["before"]["digest"])
        self.assertIn("removed_offer", gone["packages"][0]["attention"])
        self.assertEqual(gone["packages"][0]["permissionsRemoved"], sorted(item["before"]["permissions"]))

    def test_withdrawing_an_older_version_keeps_the_offer_unchanged(self):
        self.publish("1.0.0", "overview")
        active = self.publish("1.1.0", "teams")
        release.create(self.folder, "1.1.1", ["watch-1.1.0.json"], ["watch-1.0.0.json"])
        report = self.report(active, self.commit())
        self.assertEqual(report["packages"], [])
        retired, = report["newWithdrawals"]
        self.assertEqual(retired["version"], "1.0.0")

    def test_conflicting_native_evidence_is_blocked(self):
        head = self.publish("1.0.0", "teams")
        native = release.native

        def altered(command, *args, **kwargs):
            result = native(command, *args, **kwargs)
            if command == "dev":
                value = json.loads(result)
                value["digest"] = "0" * 64
                return json.dumps(value).encode()
            return result

        with patch.object(release, "native", altered), self.assertRaisesRegex(ValueError, "reproduce"):
            self.report(self.base, head)

    def test_wrong_actor_dirty_checkout_and_code_are_refused(self):
        head = self.publish("1.0.0", "teams")
        (self.repo / "example.py").write_text("raise RuntimeError('untrusted')\n")
        mixed = self.commit()
        with self.assertRaises(ValueError):
            self.report(self.base, head, actor=11)
        with self.assertRaises(ValueError):
            self.report(self.base, mixed)
        (self.repo / "untracked").touch()
        with self.assertRaisesRegex(ValueError, "clean"):
            self.report(self.base, head)


if __name__ == "__main__":
    unittest.main()
