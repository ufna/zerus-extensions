# Catalog operations

Use a free lowercase namespace starting with a letter. Reserve `review`,
`studio` and `zerus`. Use the separate [registration](PUBLISHERS.md) and
[listing](LISTINGS.md) procedures. Keep the existing releases, source
manifests and every withdrawal. Give a changed package a higher version.
Use a trusted installed CLI throughout this repository. The pinned Rust
examples in CI implement the same catalog and manifest checks.

## Review a submission

The triaging maintainer assigns an independent reviewer on GitHub. Keep
registration, later grant changes, a release for one namespace, and changes
to tools in separate PRs. Use an up-to-date main. The PR opener submits the
change and is accountable for the entire proposed commit. Check who wrote
and pushed the changes, including contributions made by agents.

Use the **trusted main checkout** for all commands below. Never check out a
proposal there. Fetch the proposed Git objects from upstream without running
their code or scripts. Keep the working copy and tools clean and trusted.
Use the installed CLI by absolute path.

To check the trusted tree on its own, run
`python3 -B catalog/review.py --audit --hgs "$(command -v hgs)"`.
This reproduces the releases and checks the registry, manifests and cards.
It cannot establish who proposed or approved a change.

For a local proposal, replace the example number, author and account ID.
Use the GitHub PR opener's public account ID, independent of the Git author.

```sh
pr=42
git fetch --no-tags https://github.com/ufna/zerus-extensions.git "refs/pull/$pr/head"
proposal=$(git rev-parse --verify FETCH_HEAD)
python3 -B catalog/review.py --head "$proposal" --actor alex --actor-id 10 --hgs "$(command -v hgs)"
```

The local check accepts claims as inputs for rehearsal. Its best possible
result is `needs_review`. Catalog CI runs this preflight for catalog data PRs
using the base revision's tools, the PR author and the exact head. The
one-time Kiln migration predates this registry and needs manual review.
As with all external PRs, a maintainer separately approves workflow runs.
Treat results from proposed workflows as advisory. Reproduce independently.

The repository owner can [check a maintenance or selection PR](../OWNER.md)
separately. That command cannot approve publisher data. For a final
withdrawal see the [end-of-support procedure](../WITHDRAW.md).

For a release, inspect `permissionChanges`, the listing claims, license and
support contact against the package. Old manifests, release pairs and
withdrawals must survive. Append at most one higher snapshot. Dropping
an active package requires withdrawal of its exact digest. Listing corrections
can stand alone. For a registry event, check the [evidence](PUBLISHERS.md)
independently, including control of the name and contact route. GitHub
can establish that a reference exists. It cannot verify the claim it contains.

Request changes with a reason and use `waiting-on-author`. To correct an
unpublished release, start another working copy from the protected base,
copy in only the corrected new sources and cards and regenerate the proposed
snapshot there. Reply with the new commit and permission diff. The maintainer
removes the hold when review resumes. File an appeal on the PR, link the
disputed decision and request another uninvolved maintainer. Freeze disputed
names pending resolution. Follow the private reporting route for sensitive
details.

Before merging, fetch the exact open PR again and run the live check from a
clean, current upstream main checkout with the read-only GitHub CLI access
needed to see reviews and collaborator permissions.

```sh
python3 -B catalog/review.py --pr "$pr" --hgs "$(command -v hgs)"
```

For a `reviewed` result the PR must be ready, have no queue holds or
unresolved requests for changes, and have an explained approval on the exact
head from an independent repository maintainer with write access. For a registry
event every declared reviewer must qualify. Comments and stale approvals do
not count. Have a maintainer resolve or dismiss an obsolete change request.
The result records the base, head, actor, review IDs and either the proposed
decision or the reproduced release. A nonzero exit reports `blocked` on
stderr. Recheck after any change. Never rely on a saved receipt for a later
decision. This is a read-only maintainer check. It cannot enforce branch
protection, merge, sign, publish, enroll a client or authorize a download.

Current pilot bounds are 256 KiB for the registry, 16 KiB per card, 512
ordinary data files and 8 MiB per namespace, 512 changed paths, fewer than
500 review records and up to 16 qualifying reviewers. If a limit is
reached, keep the proposal on hold. Never drop history to fit.

## Release a selection

From trusted main, prepare the [reviewed pins](OFFICIAL.md), reproduce
`catalog.json` in a new file, inspect the diff and open a selection PR
containing only that file and the lock. Never remove previously selected
namespaces or withdrawals. After merge, the main workflow checks the exact
bytes and uploads a copy with the revision and pins. Use the immutable
main commit and checksum for the app integration PR. Data submissions
leave the previously released selection unchanged until promotion.
