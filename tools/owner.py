"""Check a repository owner's maintenance PR. Only --merge BASE HEAD requests a merge."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import preflight
import github_review as github
import release
import review


QUERY = """query($number:Int!) {
  viewer {login databaseId}
  repository(owner:"ufna",name:"zerus-extensions") {
    owner {login ... on User {databaseId}}
    viewerPermission
    pullRequest(number:$number) {
      state isDraft baseRefName baseRefOid headRefOid headRepository {nameWithOwner}
      author {login ... on User {databaseId}}
      viewerCanMergeAsAdmin reviewDecision mergeable
      labels(first:20) {nodes {name} pageInfo {hasNextPage}}
      reviewThreads(first:50) {nodes {isResolved} pageInfo {hasNextPage}}
      commits(last:1) {nodes {commit {oid statusCheckRollup {
        state contexts(first:20) {nodes {... on CheckRun {
          name conclusion status checkSuite {app {databaseId} workflowRun {event databaseId}}
        }} pageInfo {hasNextPage}}
      }}}}
    }
  }
}"""
ROOT = preflight.ROOT
INDEX = {preflight.SELECTION, preflight.SNAPSHOT}
MAINTENANCE = re.compile(r"(?:[A-Za-z0-9_-]+\.md|catalog/[A-Z_]+\.md|tools/[a-z][a-z0-9_]*\.py)")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def nodes(connection):
    require(connection["pageInfo"]["hasNextPage"] is False, "too many items to confirm review")
    return connection["nodes"]


def metadata(number):
    result = subprocess.run(
        ["gh", "api", "--hostname", "github.com", "graphql",
         "-F", f"number={number}", "-f", f"query={QUERY}"],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=30,
    )
    require(not result.returncode and len(result.stdout) <= 256 * 1024, "cannot verify the PR")
    data = json.loads(result.stdout)
    require(not data.get("errors"), "incomplete GitHub evidence")
    return data["data"]


def policy():
    rules = github.api(f"{github.API}/rules/branches/main", "map(.type)")
    protection = github.api(f"{github.API}/branches/main/protection", """{
        checks:.required_status_checks.checks, strict:.required_status_checks.strict,
        count:.required_pull_request_reviews.required_approving_review_count,
        codeOwners:.required_pull_request_reviews.require_code_owner_reviews,
        lastPush:.required_pull_request_reviews.require_last_push_approval,
        dismiss:.required_pull_request_reviews.dismiss_stale_reviews,
        admins:.enforce_admins.enabled, locked:.lock_branch.enabled,
        signed:.required_signatures.enabled, linear:.required_linear_history.enabled
    }""")
    require(rules == [] and protection == {
        "checks": [{"app_id": 15368, "context": "catalog"}], "strict": True,
        "count": 1, "codeOwners": False, "lastPush": False, "dismiss": True,
        "admins": False, "locked": False, "signed": False, "linear": False,
    }, "branch policy changed, review the owner procedure")


def verify(number, data):
    repo = data["repository"]
    pr = repo["pullRequest"]
    user = data["viewer"]
    require(user["login"] == github.REPO.split("/")[0] and type(user["databaseId"]) is int
            and user["databaseId"] > 0 and repo["owner"] == user == pr["author"]
            and repo["viewerPermission"] == "ADMIN" and pr["viewerCanMergeAsAdmin"] is True,
            "only the repository owner can accept their own maintenance PR")
    require(pr["headRepository"]["nameWithOwner"] == github.REPO and pr["baseRefName"] == "main"
            and pr["state"] == "OPEN" and pr["isDraft"] is False and pr["mergeable"] == "MERGEABLE"
            and pr["reviewDecision"] == "REVIEW_REQUIRED", "expected a ready internal PR missing approval")
    require(not any(row["name"] in {"waiting-on-author", "blocked", "deferred", "needs-decision"}
                    for row in nodes(pr["labels"])), "resolve review holds first")
    require(all(row["isResolved"] is True for row in nodes(pr["reviewThreads"])),
            "resolve all review discussions first")
    base, head = pr["baseRefOid"], pr["headRefOid"]
    require(all(re.fullmatch(review.SHA, sha) for sha in (base, head)), "invalid commit")
    commit, = pr["commits"]["nodes"]
    rollup = commit["commit"]["statusCheckRollup"]
    require(commit["commit"]["oid"] == head and rollup["state"] == "SUCCESS",
            "checks must pass on this head")
    checks = [row for row in nodes(rollup["contexts"]) if row.get("name") == "catalog"]
    require(len(checks) == 1, "expected one catalog check")
    check = checks[0]
    suite = check["checkSuite"]
    job = suite["workflowRun"]
    require(check["status"] == "COMPLETED" and check["conclusion"] == "SUCCESS"
            and suite["app"]["databaseId"] == 15368 and job["event"] == "pull_request"
            and type(job["databaseId"]) is int, "expected successful GitHub Actions catalog check")
    run = github.api(f'{github.API}/actions/runs/{job["databaseId"]}', """{
        path, event, status, conclusion, head_sha, repo:.head_repository.full_name,
        prs:[.pull_requests[] | {number, base:.base.sha, head:.head.sha}]}""")
    require(run["path"] == ".github/workflows/catalog.yml" and run["event"] == "pull_request"
            and run["status"] == "completed" and run["conclusion"] == "success"
            and run["head_sha"] == head and run["repo"] == github.REPO
            and {"number": number, "base": base, "head": head} in run["prs"],
            "catalog CI did not verify this PR and base")
    policy()
    github.decisions(number, head)  # Reject outstanding requests for changes, including older ones.
    require(github.api(f"{github.API}/commits/main", "{sha}")["sha"] == base,
            "main moved during verification")
    return dict(pr=number, base=base, head=head, run=job["databaseId"], owner=user["login"])


def scope(base, head):
    require(review.git(ROOT, "rev-parse", "HEAD").decode().strip() == base
            and not review.git(ROOT, "status", "--porcelain", "--untracked-files=normal"),
            "use a clean checkout of trusted main")
    require(review.git(ROOT, "merge-base", base, head).decode().strip() == base,
            "refresh the branch from main")
    raw = review.git(ROOT, "diff-tree", "-r", "--no-renames", "--no-ext-diff",
                     "--name-only", "-z", base, head)
    paths = sorted(p.decode() for p in raw.split(b"\0") if p)
    require(0 < len(paths) <= 64, "expected a bounded maintenance change")
    if set(paths) <= INDEX:
        return dict(kind="selection", paths=paths, catalogSha256=preflight.check_selection(base, head))
    require(all(MAINTENANCE.fullmatch(path) for path in paths),
            "publisher data, workflows, other changes and mixed proposals need ordinary review")
    for path in paths:
        for commit in (base, head):
            row = review.git(ROOT, "ls-tree", "-z", commit, "--", path)
            require(not row or row.startswith(b"100644 blob "), "only ordinary maintenance files")
    return dict(kind="maintenance", paths=paths)


def decide(number, pins, inspect=metadata):
    require(0 < number < 10**10, "invalid PR number")
    item = verify(number, inspect(number))
    base, head = item["base"], item["head"]
    if pins is not None:
        require(pins == [base, head], "base or head changed since review")
    change = scope(base, head)
    result = dict(apiVersion=1, **item, **change, status="owner_decision_required")
    if pins is None:
        return result
    require(not any(p in {"tools/owner.py", "tools/preflight.py"} for p in change["paths"]),
            "changes to the owner check or CI gate require separate manual review")
    require(not os.getenv("GITHUB_ACTIONS"), "run this from the owner's trusted checkout")
    require(verify(number, inspect(number)) == item, "review evidence changed")
    # GitHub compares the expected head at merge time. Never retry an uncertain write.
    try:
        submitted = subprocess.run(
            ["gh", "pr", "merge", str(number), "--repo", f"github.com/{github.REPO}",
             "--merge", "--admin", "--match-head-commit", head],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
        )
        if submitted.returncode == 0:
            saved = github.api(f"{github.API}/pulls/{number}", """{
                merged, branch:.base.ref, head:.head.sha, commit:.merge_commit_sha
            }""")
            commit = saved["commit"]
            if (saved["merged"] is True and saved["branch"] == "main" and saved["head"] == head
                    and re.fullmatch(review.SHA, commit) and github.api(
                        f"{github.API}/commits/{commit}", "[.parents[].sha]") == [base, head]):
                return {**result, "status": "merged", "mergeCommit": commit}
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        pass
    return {**result, "status": "unknown", "reason": "inspect the PR before any further action"}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("number", type=int)
    parser.add_argument("--merge", nargs=2, metavar=("BASE", "HEAD"),
                        help="explicitly merge this exact maintenance PR as administrator")
    parser.add_argument("--hgs", type=Path, default=shutil.which("hgs"), help="trusted absolute hgs path")
    args = parser.parse_args()
    try:
        if args.hgs:
            require(args.hgs.is_absolute() and args.hgs.is_file(), "use an absolute trusted CLI path")
            release.HGS = args.hgs
        result = decide(args.number, args.merge)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as error:
        reason = "cannot verify GitHub evidence or local commits"
        if type(error) is ValueError:
            reason = str(error)[:250]
        result = dict(apiVersion=1, status="blocked", reason=reason)
    print(json.dumps(result, sort_keys=True))
    return int(result["status"] in {"blocked", "unknown"})


if __name__ == "__main__":
    sys.exit(main())
