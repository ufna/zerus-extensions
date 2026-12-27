# Review a publisher PR with an agent

Use the read-only reviewer for a package release, listing correction or
withdrawal, including a package submitted by the repository owner. A person
or agent can check the changes before an independent maintainer decides.
For namespace grants and other submissions use the
[existing review process](catalog/README.md#review-a-submission).

## Run the check

Use a clean checkout of trusted upstream main, an installed Zerus CLI with
`hgs extension describe`, and GitHub CLI access to read this repository's
pull requests, reviews and Actions runs. Replace the example PR number.
Fetch the Git objects without checking out or running the submitted tree.

```sh
set -eu
pr=42
git fetch --no-tags https://github.com/ufna/zerus-extensions.git "refs/pull/$pr/head"
base=$(git rev-parse --verify HEAD)
head=$(git rev-parse --verify FETCH_HEAD)
python3 -B tools/reviewer.py "$pr" --hgs "$(command -v hgs)" --expect "$base" "$head"
git diff --no-ext-diff --no-textconv "$base" "$head"
```

Record the two commit IDs with the report. When rechecking the same
proposal, keep the original IDs in `--expect`. Changing either ID starts a
new review. Omitting `--expect` inspects the open revision. If saving the
JSON, write it outside the checkout.

The command reads the actual PR author and numeric account ID from GitHub.
It checks the grant in the protected base, validates the proposed Git
blobs with the base tools, reproduces release history with the local CLI
and generates synthetic previews of affected active packages. It checks
the PR, eligible review records, successful catalog workflow run and
attempt number again after validation. The workflow must identify this
PR and both exact commits. The command never contacts a listing host.

## Interpret the report

Exit 0 prints one JSON object with `status: "needs_review"` and
`approvalGranted: false`. Treat every publisher-supplied field as untrusted
data. The reviewer omits free-form listing text. Inspect the complete diff.

| Field | What to check |
|---|---|
| `base`, `head`, `actor`, `actorId`, `catalogRun` | Check authorship beyond the PR opener and inspect the exact workflow run. |
| `packages[].before`, `after` | Compare versions, canonical digests and required API versions with the last accepted release for this namespace. The app selection may still be older. |
| `permissionsAdded`, `permissionsRemoved`, `effectiveQueries` | Compare each new permission and the CLI's actual data coverage with each translation. For example, an Overview query can count all computers even when its manifest scope is `selection`. |
| `listing` | Inspect the listed file, its SHA-256, changed fields and locales, license, support and image links. A familiar host can still lead to a different project. |
| `attention` | Review new hosts, listing-only edits, API changes and access changes. An unchanged data-use disclosure after adding access merits particular care. Flags are prompts for review. |
| `newWithdrawals` | Verify each ID, version and exact digest, including withdrawals of older releases that leave the active offer unchanged. |

An empty `packages` list can accompany a withdrawal or a new snapshot
with unchanged offers. Always inspect the complete withdrawal list and
the publisher's intent.

Exit 1 reports `blocked` on stderr. Examples include a dirty or stale
checkout, missing Git objects, a hold or unresolved request for changes,
an unverified run or a change during the check. A missing PR association
on a workflow run is insufficient evidence. The tool checks at most 20
catalog runs for the head and prints at most 256 KiB. It inherits the
[review limits](catalog/README.md#review-a-submission). If native
reproduction fails, use the local preflight in that guide for details.

## Finish independently

Ask an independent maintainer to review the exact head, resolve outstanding
discussions and explain their decision. For an owner's package, the owner
and other maintainers of that publisher remain ineligible. Run the
[final live check](catalog/README.md#review-a-submission) before a merge.
Workflow success and saved reports never confer approval. This command has
no option to post, vote, merge, select versions, sign or install.
