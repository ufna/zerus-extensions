"""Owner decisions on synthetic API replies and local Git objects. No network."""

import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import owner


class Gate(unittest.TestCase):
    def setUp(self):
        def page(items):
            return {"nodes": items, "pageInfo": {"hasNextPage": False}}

        self.base, self.head, self.merged = "a" * 40, "b" * 40, "c" * 40
        self.pins = [self.base, self.head]
        user = {"login": "ufna", "databaseId": 7}
        self.run = {"path": ".github/workflows/catalog.yml", "event": "pull_request",
                    "status": "completed", "conclusion": "success", "head_sha": self.head,
                    "repo": owner.github.REPO,
                    "prs": [{"number": 2, "base": self.base, "head": self.head}]}
        self.check = {"name": "catalog", "conclusion": "SUCCESS", "status": "COMPLETED",
                      "checkSuite": {"app": {"databaseId": 15368},
                                     "workflowRun": {"event": "pull_request", "databaseId": 123}}}
        rollup = {"state": "SUCCESS", "contexts": page([self.check])}
        self.pr = {
            "state": "OPEN", "isDraft": False, "baseRefName": "main",
            "baseRefOid": self.base, "headRefOid": self.head,
            "headRepository": {"nameWithOwner": owner.github.REPO},
            "author": user.copy(), "viewerCanMergeAsAdmin": True,
            "reviewDecision": "REVIEW_REQUIRED", "mergeable": "MERGEABLE",
            "labels": page([]), "reviewThreads": page([]),
            "commits": {"nodes": [{"commit": {"oid": self.head, "statusCheckRollup": rollup}}]},
        }
        self.data = {"viewer": user.copy(), "repository": {
            "owner": user.copy(), "viewerPermission": "ADMIN", "pullRequest": self.pr}}
        self.apis = {
            "rules/branches/main": [],
            "branches/main/protection": {
                "checks": [{"app_id": 15368, "context": "catalog"}], "strict": True,
                "count": 1, "codeOwners": False, "lastPush": False, "dismiss": True,
                "admins": False, "locked": False, "signed": False, "linear": False,
            },
            "actions/runs/123": self.run, "commits/main": {"sha": self.base},
            "pulls/2/reviews?per_page=100&page=1": [],
            "pulls/2": {"merged": True, "branch": "main", "head": self.head, "commit": self.merged},
            "commits/" + self.merged: self.pins,
        }
        self.files = ["README.md"]
        api = patch.object(owner.github, "api", lambda endpoint, _: self.apis[
            endpoint.removeprefix(owner.github.API + "/")])
        changes = patch.object(owner, "scope", return_value={"kind": "maintenance", "paths": self.files})
        env = patch.dict(os.environ, {"GITHUB_ACTIONS": ""})
        command = patch.object(subprocess, "run")
        for p in (api, changes, env, command):
            self.addCleanup(p.stop)
            self.shell = p.start()
        self.shell.return_value.returncode = 0

    def decide(self, pins):
        return owner.decide(2, pins, lambda _: self.data)

    def test_preview_and_exact_merge_without_review_vote(self):
        self.assertEqual(self.decide(None)["status"], "owner_decision_required")
        self.shell.assert_not_called()
        result = self.decide(self.pins)
        self.assertEqual(result["status"], "merged")
        self.assertEqual(result["mergeCommit"], self.merged)
        self.shell.assert_called_once()
        self.assertEqual(self.shell.call_args.args[0], [
            "gh", "pr", "merge", "2", "--repo", "github.com/ufna/zerus-extensions",
            "--merge", "--admin", "--match-head-commit", self.head])

    def test_failures_never_submit(self):
        for obj, change in (
                (self.pr, {"isDraft": True}), (self.pr, {"baseRefName": "dev"}),
                (self.pr, {"author": {"login": "ufna", "databaseId": 8}}),
                (self.pr, {"viewerCanMergeAsAdmin": False}),
                (self.pr, {"reviewDecision": "CHANGES_REQUESTED"}),
                (self.pr["headRepository"], {"nameWithOwner": "other/repo"}),
                (self.data["viewer"], {"databaseId": 9}),
                (self.pr["labels"], {"nodes": [{"name": "deferred"}]}),
                (self.pr["reviewThreads"], {"nodes": [{"isResolved": False}]}),
                (self.check, {"conclusion": "SKIPPED"}),
                (self.run, {"prs": []}), (self.run, {"path": "other.yml"}),
                (self.apis, {"rules/branches/main": ["pull_request"]}),
                (self.apis["branches/main/protection"], {"count": 2}),
                (self.apis["commits/main"], {"sha": "d" * 40}),
                (self.apis, {"pulls/2/reviews?per_page=100&page=1": [
                    {"state": "CHANGES_REQUESTED", "uid": 12}]})):
            with self.subTest(change=change), patch.dict(obj, change), self.assertRaises(ValueError):
                self.decide(self.pins)
        for pins in (list(reversed(self.pins)), [self.base, self.merged]):
            with self.assertRaises(ValueError):
                self.decide(pins)
        for restricted in ("tools/owner.py", "tools/preflight.py"):
            self.files[:] = [restricted]
            with self.assertRaises(ValueError):
                self.decide(self.pins)
        self.shell.assert_not_called()

    def test_late_change_and_ambiguous_merge(self):
        later = copy.deepcopy(self.data)
        later["repository"]["pullRequest"]["isDraft"] = True
        answers = iter([self.data, later])
        with self.assertRaises(ValueError):
            owner.decide(2, self.pins, lambda _: next(answers))
        self.shell.assert_not_called()
        self.apis["commits/" + self.merged] = ["d" * 40, self.head]
        self.assertEqual(self.decide(self.pins)["status"], "unknown")
        self.shell.assert_called_once()
        self.shell.side_effect = subprocess.TimeoutExpired("gh", 1)
        self.assertEqual(self.decide(self.pins)["status"], "unknown")
        self.assertEqual(self.shell.call_count, 2)


class Paths(unittest.TestCase):
    def test_help_and_no_write_flag_abbreviation(self):
        for tool in ("owner.py", "preflight.py"):
            args = [sys.executable, "-B", str(Path(__file__).with_name(tool))]
            self.assertEqual(subprocess.run(args + ["--help"], capture_output=True).returncode, 0)
        with patch.object(sys, "argv", ["owner", "2", "--mer", "a", "b"]), \
                patch.object(owner, "decide") as check, patch("sys.stderr"), self.assertRaises(SystemExit):
            owner.main()
        check.assert_not_called()

    def test_paths_and_generated_selection(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(owner, "ROOT", Path(temp)):
            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=Trial",
                     "-c", "user.email=trial@example.invalid", "-c", "commit.gpgsign=false",
                     *args], cwd=temp, text=True).strip()

            git("init", "--quiet")
            git("commit", "--allow-empty", "-qm", "base")
            base = git("rev-parse", "HEAD")
            for name in ("README.md", "catalog/README.md", "catalog.json", "catalog/publishers.json",
                         ".github/workflows/catalog.yml", "catalog/ember/listings/watch.json", "link.md"):
                path = Path(temp, name)
                path.parent.mkdir(parents=True, exist_ok=True)
                if name == "link.md":
                    path.symlink_to("README.md")
                else:
                    path.write_text("test")
                git("add", name)
                git("commit", "-qm", name)
                head = git("rev-parse", "HEAD")
                git("switch", "--quiet", "--detach", base)
                if name in ("README.md", "catalog/README.md"):
                    self.assertEqual(owner.scope(base, head)["paths"], [name])
                elif name == "catalog.json":
                    with patch.object(owner.preflight, "check_selection", return_value="sample") as check:
                        self.assertEqual(owner.scope(base, head)["catalogSha256"], "sample")
                        check.assert_called_once_with(base, head)
                else:
                    with self.assertRaises(ValueError):
                        owner.scope(base, head)
