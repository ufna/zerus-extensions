# Owner decisions

A repository owner can merge their own maintenance PR when the branch
allows administrator merges. GitHub does not let the author approve their
own PR. This command makes the owner's decision explicit, without adding a
bot, a token or a standing exception for other contributors.

## Check the exact proposal

Use a clean checkout of trusted upstream main with the current tools. Never
run this command from the proposed branch or a workflow. Use the same
GitHub account as the repository owner. A trusted installed hgs on PATH
is needed for operator selections. Replace the example PR number.

```sh
pr=42
git fetch --no-tags https://github.com/ufna/zerus-extensions.git "refs/pull/$pr/head"
git diff --no-ext-diff --no-textconv HEAD FETCH_HEAD
python3 -B tools/owner.py "$pr"
```

Check every change. The read-only result names the exact base and head,
the file list, the CI run and the decision still required. A selection must
also reproduce byte for byte from the reviewed data on main. Review the entire diff, including commits by other people. The PR
opener alone does not establish authorship of every change. Inspect the
selection against the original publisher decisions.

## Accept a reviewed maintenance change

When the owner decides to accept, pass the two reviewed full commit IDs.
Agents must use the exact values from that decision. Never fill them in
from a newer checkout to resolve a refusal.

```sh
python3 -B tools/owner.py "$pr" --merge "$REVIEWED_BASE" "$REVIEWED_HEAD"
gh pr view "$pr" --repo ufna/zerus-extensions --json state,mergeCommit,headRefOid
```

The command checks the PR again, requires the successful catalog workflow
on this PR and commit pair, and uses the existing administrator merge right.
It rejects unresolved discussions, changes requested, review holds and
non-owner or fork submissions. A merge creates a merge commit and no
approval. GitHub checks the expected head atomically. The base is checked
immediately before submitting but GitHub does not offer an atomic base pin
for this operation. Coordinate main updates and check the merge parents
and subsequent main CI. The command also verifies both parent IDs after
submission and stops on a change to the expected branch protection. On an unknown result inspect the PR before taking
any further action. Never replay a merge automatically.

## Boundaries

The owner shortcut accepts only ordinary Markdown documentation and Python
files directly under tools, or a separately reproduced operator selection.
Changes to the owner command and preflight gate require separate manual
review and a manual merge on GitHub. The command cannot accept publisher events, packages, listings, workflow changes or
mixed data and tooling. Use the [publisher review](catalog/README.md)
for those data changes, including the owner's own packages. An unrelated
maintainer must review a publisher's proposal. CI success alone never
supplies that review. The shortcut is a local guard for the operator.
It does not restrict what administrators can do directly on GitHub.

See the GitHub documentation on [required reviews](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews)
and [administrator merges](https://cli.github.com/manual/gh_pr_merge).
