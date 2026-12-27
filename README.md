# Zerus Extensions

[Browse extensions](https://ufna.github.io/zerus-extensions/) / [Submit a package](#submit-a-package) / [Review queue](https://github.com/ufna/zerus-extensions/pulls) / [Publishers](catalog/publishers.json) / [Desktop selection](catalog.json)

Find packages in **Zerus → Settings → Extensions → Catalog** on a build that
includes the selection. Check the publisher and access, install, then enable in
**My extensions**. The official catalog travels with each app build. It works
offline. Packages are declarative JSON. They use supported Zerus interfaces
and cannot ship executable scripts, native providers or arbitrary UI.

| Available in the first selection | What you get |
|---|---|
| [Batch Watch](catalog/kiln/listings/batch-watch.json) | Tool outcomes and plan progress |
| [Fleet Pulse](catalog/kiln/listings/fleet-pulse.json) | Active and total session counts |
| [Shift Handoff](catalog/kiln/listings/shift-handoff.json) | A session summary for the next person |

These three first-party packages preserve the [original Kiln release](https://github.com/ufna/zerus/tree/c2cfcc506c46ad607057043e319a3d77220b415d/catalog/kiln).
They predate this submission queue. Batch Watch 1.0.0 remains withdrawn.

## Submit a package

1. Use a Zerus CLI with `hgs guide extension-submit`. People and their agents
   use the same commands. See the [author guide](https://github.com/ufna/zerus/blob/main/docs/extension-author.md).
2. Pick your namespace, [request registration](https://github.com/ufna/zerus-extensions/issues/new?template=publisher.md)
   and follow [the publisher process](catalog/PUBLISHERS.md). Prepare locally
   while waiting. A separate registration PR must land before a package PR.
3. In a working folder outside this checkout, replace the example ID with
   yours. Edit the generated JSON, then preview and validate it.

```sh
hgs extension create ember.watch inspector > watch.json
hgs extension dev watch.json
hgs extension validate watch.json
hgs extension submit watch.json > proposal.json
```

For an update, increment the package version and use
`hgs extension submit watch.json --previous published.json > proposal.json`
with the last accepted manifest. Confirm that each command succeeded.
Create [listing.json](catalog/LISTINGS.md) beside the proposal. Include the
exact package ID, version, current history, support and license. Never put
private data, credentials or signing material in these files.

4. Fork this repository. From the same working folder prepare a branch
   from current upstream main. Set `FORK_OWNER` to the GitHub login that owns
   your fork. Use trusted tools only.

```sh
git clone https://github.com/ufna/zerus-extensions.git
cd zerus-extensions
git remote add fork "https://github.com/${FORK_OWNER}/zerus-extensions.git"
git switch -c submit-watch
python3 -B tools/submit.py ../proposal.json ../listing.json
git status --short
```

5. Inspect the files and permissions. Commit only the proposed namespace
   under `catalog/`. When authorized, run `git push -u fork HEAD` and
   open a PR against `ufna/zerus-extensions` main. The helper creates local files only. It can check an
   expected submitter with `--actor LOGIN --actor-id ID`. The online review
   always checks the actual PR author and the exact head revision.
6. Respond on the PR. Every change needs fresh review. After acceptance
   the immutable release files are public at the merged commit. The operator
   selects approved versions for the next app build in a separate PR.

## For reviewers

Use the [read-only reviewer](REVIEWER.md) to reproduce an open package
proposal and inspect changes in data use, permissions, listings and
withdrawals. It checks the exact commits and CI run. The report leaves the
approval to an independent maintainer.

Use the [review instructions](catalog/README.md#review-a-submission) before
merging. Maintainers select releases with [the offline exporter](catalog/OFFICIAL.md).
Never use an unsigned download of `catalog.json` as installation authority.
The app carries a reproducible snapshot in its own distribution. Direct online
updates and third-party executable plugins are outside this release.

For end of support, use the [withdrawal guide](WITHDRAW.md). It covers
removing the final offer without losing a release or withdrawal.

For the repository owner's own documentation, tools and reproducible
operator selections, see [owner decisions](OWNER.md). This path does
not accept publisher changes or cast a review vote.

## Release a reviewed selection

After a release or listing decision merges, use the exact reviewed main
commit in a clean trusted checkout. Inspect the proposed pin, the listing
hashes, the offer and withdrawal counts and the complete generated diff.

```sh
python3 -B tools/select_release.py kiln --base "$REVIEWED_MAIN" --hgs "$(command -v hgs)"
python3 -B tools/select_release.py kiln --base "$REVIEWED_MAIN" --hgs "$(command -v hgs)" --patch > ../selection.patch
git apply --check ../selection.patch
```

A `current` result has no patch. Otherwise create a branch at that exact
commit, apply the inspected patch, and open a separate selection PR.
[Owner review](OWNER.md) checks both files against the protected base.
After merge, the catalog workflow publishes the browser from the exact
selection. The desktop uses its [own reviewed sync](https://github.com/ufna/zerus/blob/main/catalog/OFFICIAL.md).
A browser link can only open a review of the matching desktop package.
