"""Reproduce a publisher PR and report API, listing and withdrawal changes. Never vote."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

from preflight import ROOT, review
import github_review as github
import release


def catalog_run(number, base, head):
    # A check name alone does not bind it to this workflow, PR and base.
    result = github.api(
        f"{github.API}/actions/workflows/catalog.yml/runs?event=pull_request&head_sha={head}&per_page=20",
        """{total_count, runs:[.workflow_runs[] | {
             id, run_attempt, path, event, status, conclusion, head_sha, repo:.repository.full_name,
             prs:[.pull_requests[] | {number, base:.base.sha, head:.head.sha}]}]}""")
    if result["total_count"] != len(result["runs"]) or len(result["runs"]) > 20:
        raise ValueError("too many catalog runs to verify")
    pair = {"number": number, "base": base, "head": head}
    matches = [r for r in result["runs"] if pair in r["prs"]]
    if len(matches) != 1:
        raise ValueError("need one catalog run linked to this PR, base and head")
    run = matches[0]
    if (run["repo"] != github.REPO or run["path"] != ".github/workflows/catalog.yml"
            or run["event"] != "pull_request" or run["head_sha"] != head
            or run["status"] != "completed" or run["conclusion"] != "success"
            or not all(type(run[k]) is int and run[k] > 0 for k in ("id", "run_attempt"))):
        raise ValueError("catalog CI has not passed on this PR and base")
    return {"id": run["id"], "attempt": run["run_attempt"]}


def prior_release(repo, files, prefix):
    records = [path for path in files if path.startswith(prefix + "releases/")
               and path.endswith("/review.json")]
    if not records:
        return {"catalogVersion": None, "packages": [], "withdrawn": []}
    latest = max(records, key=lambda p: release.version(p.split("/")[-2]))
    return json.loads(review.blob(repo, files[latest]), object_pairs_hook=review.unique)


def listing_info(before, after):
    """Report changed fields and hosts. Never relay arbitrary listing prose to an agent."""
    fields = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    old, new = before.get("locales", {}), after.get("locales", {})
    locales = {tag: [key for key in ("name", "description", "dataUse")
                     if old.get(tag, {}).get(key) != new.get(tag, {}).get(key)]
               for tag in sorted(old.keys() | new.keys()) if old.get(tag) != new.get(tag)}

    def hosts(card):
        links = [card[key] for key in ("homepage", "support") if key in card]
        links.extend(shot["url"] for shot in card.get("screenshots", []))
        return {urlsplit(link).hostname for link in links}

    return {"changedFields": fields, "changedLocales": locales,
            "locales": sorted(new), "license": after.get("license"),
            "linkHosts": sorted(hosts(after)), "addedLinkHosts": sorted(hosts(after) - hosts(before))}


def effective_queries(data, row, queries):
    # Read the selected manifest from the checked Git tree, never the worktree.
    preview = json.loads(release.native("dev", "-", data=data), object_pairs_hook=review.unique)
    if (preview["compatible"] is not True or preview["synthetic"] is not True
            or any(preview[k] != row[k] for k in ("id", "version", "digest", "permissions"))):
        raise ValueError("native preview differs from the verified release")
    effects = []
    for item in preview["contributions"]:
        info = queries[(item["slot"], item["query"])]
        effect = {k: info[k] for k in ("slot", "query", "permission", "coverage", "dataUse")}
        effects.append({**effect, "scope": item["scope"]})
    if {item["permission"] for item in effects} != set(row["permissions"]):
        raise ValueError("native permissions disagree with query descriptions")
    return effects


def package_changes(repo, proposal):
    prefix = f'catalog/{proposal["namespace"]}/'
    before, after = [review.entries(repo, proposal[k], prefix) for k in ("base", "head")]
    previous = prior_release(repo, before, prefix)
    current = proposal["release"]
    old, new = [{row["id"]: row for row in release_data["packages"]}
                for release_data in (previous, current)]
    descriptions = json.loads(release.native("describe"), object_pairs_hook=review.unique)
    queries = {(q["slot"], q["query"]): q for q in descriptions["queries"]}
    if descriptions["apiVersion"] != 1 or len(queries) != len(descriptions["queries"]):
        raise ValueError("need the trusted CLI query descriptions")
    packages = []
    for key in sorted(old.keys() | new.keys()):
        stem = key.partition(".")[2]
        path = f"{prefix}listings/{stem}.json"
        prior, active = old.get(key), new.get(key)
        if prior == active and before.get(path) == after.get(path):
            continue
        cards = [review.blob(repo, tree[path]) if path in tree else None for tree in (before, after)]
        first, last = [json.loads(data, object_pairs_hook=review.unique) if data else {} for data in cards]
        card = listing_info(first, last)
        card["path"] = path
        card["sha256"] = hashlib.sha256(cards[1]).hexdigest() if cards[1] else None
        earlier = set(prior["permissions"]) if prior else set()
        requested = set(active["permissions"]) if active else set()
        added, removed = requested - earlier, earlier - requested
        effects = []
        if active:
            source = f'{prefix}manifests/{stem}-{active["version"]}.json'
            effects = effective_queries(review.blob(repo, after[source]), active, queries)
        flags = []
        if prior == active:
            flags.append("listing_only")
        if added:
            flags.append("new_access")
        if added and prior:
            card["unchangedDataUse"] = [tag for tag in card["locales"]
                                        if "dataUse" not in card["changedLocales"].get(tag, [])]
        if card.get("unchangedDataUse"):
            flags.append("unchanged_data_use_for_new_access")
        if any(item["coverage"] == "allComputers" for item in effects):
            flags.append("all_computers")
        if prior and active and prior["requires"] != active["requires"]:
            flags.append("api_changed")
        if prior and active and "license" in card["changedFields"]:
            flags.append("license_changed")
        if card["addedLinkHosts"]:
            flags.append("new_link_host")
        if not active:
            flags.append("removed_offer")
        packages.append({"id": key, "before": prior, "after": active, "attention": flags,
                         "permissionsAdded": sorted(added), "permissionsRemoved": sorted(removed),
                         "effectiveQueries": effects, "listing": card})
    return {"previousVersion": previous["catalogVersion"], "catalogVersion": current["catalogVersion"],
            "catalogSha256": current["sha256"], "packages": packages,
            "newWithdrawals": [w for w in current["withdrawn"] if w not in previous["withdrawn"]]}


def trusted_base(repo):
    if review.git(repo, "--no-optional-locks", "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("use a clean checkout of trusted main")
    return review.git(repo, "rev-parse", "--verify", "HEAD").decode().strip()


def inspect(repo, number, expected=None):
    if not 0 < number < 10**10:
        raise ValueError("invalid PR number")
    base = trusted_base(repo)
    current = github.pull(number, base)
    head = current["head"]
    if not re.fullmatch(review.SHA, head) or (expected is not None and [base, head] != expected):
        raise ValueError("base or head changed since review")
    votes = github.decisions(number, head)
    run = catalog_run(number, base, head)
    try:
        # No votes go into this preflight. Only catalog/review.py can issue a decision.
        proposal = review.review(repo, base, head, current["author"].lower(), current["id"])
        if "release" not in proposal:
            raise ValueError("expected a publisher release or listing change")
        changes = package_changes(repo, proposal)
    except (ValueError, KeyError, TypeError, RecursionError, AttributeError) as error:
        # Never pass free-form candidate strings or validator stderr to downstream agents.
        raise ValueError("could not reproduce publisher data, check local Git objects and native preflight") from error
    if (catalog_run(number, base, head) != run or github.decisions(number, head) != votes
            or github.pull(number, base) != current or trusted_base(repo) != base):
        raise ValueError("checkout, proposal, reviews or CI changed during verification")
    return {"apiVersion": 1, "status": "needs_review", "pr": number, "catalogRun": run,
            "approvalGranted": False, "independentMaintainerRequired": True,
            "manualChecks": ["authorship", "claims_in_every_locale", "license_and_contact",
                             "withdrawal_intent", "independent_review_on_exact_head"],
            **{k: proposal[k] for k in ("actor", "actorId", "namespace", "base", "head")}, **changes}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("number", type=int, help="open publisher PR number")
    parser.add_argument("--hgs", type=Path, required=True, help="absolute path to a trusted installed hgs")
    parser.add_argument("--expect", nargs=2, metavar=("BASE", "HEAD"), help="require both full commit IDs")
    args = parser.parse_args()
    try:
        if not args.hgs.is_absolute() or not args.hgs.is_file():
            raise ValueError("choose a trusted absolute hgs path")
        release.HGS = args.hgs
        output = json.dumps(inspect(ROOT, args.number, args.expect), sort_keys=True, allow_nan=False)
        if len(output) > review.LIMIT:
            raise ValueError("report exceeds 256 KiB, split the submission")
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, RecursionError, OSError,
            subprocess.SubprocessError) as error:
        reason = str(error)[:250] if type(error) is ValueError else "cannot verify the review evidence"
        print(json.dumps({"apiVersion": 1, "status": "blocked", "reason": reason}), file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
