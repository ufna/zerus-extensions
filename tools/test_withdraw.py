"""Rehearse end of support in local fixture repositories with the real validator."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import withdraw
from withdraw import official, publishers, release, review, submit


HGS = os.environ.get("HGS_TEST_BIN") or shutil.which("hgs")
ID = "ember.team.watch"
OTHER = "ember.other"


@unittest.skipUnless(HGS, "set HGS_TEST_BIN to a trusted installed hgs")
class Withdrawal(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=Test",
             "-c", "user.email=test.invalid", "-c", "commit.gpgSign=false", *args],
            cwd=self.repo, text=True, timeout=30).strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "Synthetic catalog")
        return self.git("rev-parse", "HEAD")

    def add(self, key, version):
        manifest = json.loads(subprocess.check_output([HGS, "extension", "create", key],
                                                      cwd=self.repo, timeout=30))
        manifest["version"] = version
        stem = key.partition(".")[2]
        name = f"{stem}-{version}.json"
        (self.folder / "manifests" / name).write_bytes(official.encoded(manifest))
        listing = {"schema": 1, "id": key, "version": version, "defaultLocale": "en",
                   "locales": {"en": {"name": "Watch", "description": "Count sessions",
                                       "dataUse": "Session totals"}},
                   "license": "MIT", "support": "https://example.test/support",
                   "history": [{"version": version, "summary": "Added counters"}]}
        (self.folder / "listings" / f"{stem}.json").write_bytes(official.encoded(listing))
        return name

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        self.git("init", "--quiet")
        self.catalog = self.repo / "catalog"
        self.folder = self.catalog / "ember"
        (self.folder / "manifests").mkdir(parents=True)
        (self.folder / "listings").mkdir()
        self.card = self.folder / "listings/team.watch.json"
        registry = {"schema": 1, "events": [publishers._BOOTSTRAP, {
            "action": "register", "namespace": "ember", "actor": "alex", "subject": "alex",
            "subjectId": 10, "reviewers": ["nora"], "evidence": "issue:1", "reason": "Synthetic grant",
        }]}
        (self.catalog / "publishers.json").write_bytes(official.encoded(registry))
        (self.catalog / "official-sources.lock").write_text("unchanged")
        self.addCleanup(setattr, release, "HGS", release.HGS)
        release.HGS = HGS
        self.first = self.add(ID, "1.0.0")
        release.create(self.folder, "1.0.0", [self.first], [])
        self.commit()
        self.digest = self.latest()["packages"][0]["digest"]

    def latest(self):
        return review.inspect_namespace(self.folder)

    def invoke(self, key, digest, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", withdraw.__file__, key, "--digest", digest, "--hgs", HGS, *args],
            cwd=self.repo, capture_output=True, timeout=60, text=True)
        self.assertEqual(result.returncode, 0 if ok else 1, result)
        self.assertFalse(result.stderr if ok else result.stdout)
        report = json.loads(result.stdout if ok else result.stderr)
        self.assertEqual(report["status"], "prepared" if ok else "blocked")
        return report

    def test_last_offer_includes_earlier_versions_and_passes_review(self):
        second = self.add(ID, "1.1.0")
        release.create(self.folder, "1.0.1", [second], [])
        release.create(self.folder, "1.0.2", [second], [])
        base = self.commit()
        digest = self.latest()["packages"][0]["digest"]
        self.invoke(ID, self.digest, ok=False)
        self.assertFalse(self.git("status", "--porcelain"))
        receipt = self.invoke(ID, digest, "--actor", "alex", "--actor-id", "10")
        self.assertEqual(receipt["base"], base)
        self.assertEqual(receipt["release"], "1.0.3")
        self.assertEqual(receipt["withdrawalsAdded"], [
            {"id": ID, "version": "1.0.0", "digest": self.digest},
            {"id": ID, "version": "1.1.0", "digest": digest},
        ])
        self.assertFalse(self.card.exists())
        head = self.commit()
        self.assertEqual(self.git("diff", "--name-only", base, head).splitlines(), [
            "catalog/ember/listings/team.watch.json",
            "catalog/ember/releases/1.0.3/ember.json",
            "catalog/ember/releases/1.0.3/review.json",
        ])
        result = review.review(self.repo, base, head, "alex", 10)
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["release"]["packages"], [])
        self.assertEqual(result["release"]["withdrawn"], receipt["withdrawalsAdded"])
        self.invoke(ID, digest, ok=False)
        self.assertFalse(self.git("status", "--porcelain"))

    def test_keeps_other_offers_and_all_prior_withdrawals(self):
        second = self.add(ID, "1.1.0")
        other = self.add(OTHER, "1.0.0")
        replacement = self.add(OTHER, "1.2.0")
        release.create(self.folder, "1.0.1", [replacement, second], [other, self.first])
        self.commit()
        before = self.latest()
        original = {p: p.read_bytes() for p in self.folder.rglob("*.json") if p != self.card}
        digest = before["packages"][1]["digest"]
        receipt = self.invoke(ID, digest)
        self.assertEqual(receipt["withdrawalsAdded"], [{"id": ID, "version": "1.1.0", "digest": digest}])
        after = self.latest()
        self.assertEqual(after["packages"], before["packages"][:1])
        self.assertEqual(after["withdrawn"], before["withdrawn"] + receipt["withdrawalsAdded"])
        for path, data in original.items():
            self.assertEqual(path.read_bytes(), data)

    def test_refuses_untrusted_inputs_and_dirty_tree(self):
        for key in ["../ember", "ember", "ember.watch", "ember.team..watch", "trial.unknown", "Ember.watch"]:
            self.invoke(key, self.digest, ok=False)
        for pin in ["0" * 64, self.digest.upper(), self.digest[:-1]]:
            self.invoke(ID, pin, ok=False)
        self.invoke(ID, self.digest, "--actor", "alex", "--actor-id", "99", ok=False)
        self.invoke(ID, self.digest, "--actor", "nora", ok=False)
        self.assertFalse(self.git("status", "--porcelain"))
        self.card.write_text("editor save")
        self.invoke(ID, self.digest, ok=False)
        self.assertEqual(self.card.read_text(), "editor save")
        self.assertFalse((self.folder / "releases/1.0.1").exists())

    def test_ignored_local_release_directory_stays_untouched(self):
        (self.repo / ".git/info/exclude").write_text("catalog/ember/releases/1.0.1/\n")
        other = self.folder / "releases/1.0.1/edit.txt"
        other.parent.mkdir()
        other.write_text("uncommitted")
        self.assertFalse(self.git("status", "--porcelain"))
        self.invoke(ID, self.digest, ok=False)
        self.assertEqual(list(other.parent.iterdir()), [other])
        self.assertEqual(other.read_text(), "uncommitted")
        self.assertFalse(self.git("status", "--porcelain"))

    def test_second_output_failure_restores_listing_and_first_output(self):
        args = SimpleNamespace(package=ID, digest=self.digest, actor=None, actor_id=None)
        link = os.link

        def fail_second(source, dest, **kwargs):
            if dest.name == "review.json":
                raise OSError("write failed")
            link(source, dest, **kwargs)

        with patch.object(os, "link", fail_second):
            self.assertRaises(OSError, withdraw.run, self.repo, args)
        self.assertFalse(self.git("status", "--porcelain"))
        self.assertFalse((self.folder / "releases/1.0.1").exists())

    def test_concurrent_save_during_restore_never_overwrites_edits(self):
        original = self.card.read_bytes()

        def race(*args):
            self.card.write_text("editor save")
            raise FileExistsError()

        with patch.object(submit, "materialize", race):
            with self.assertRaisesRegex(ValueError, "original preserved"):
                withdraw.materialize(self.catalog, self.folder, self.folder / "releases/1.0.1",
                                     self.card, original)
        self.assertEqual(self.card.read_text(), "editor save")
        self.assertEqual([p.read_bytes() for p in self.card.parent.glob(".restore-*/team.watch.json")],
                         [original])


if __name__ == "__main__":
    unittest.main()
