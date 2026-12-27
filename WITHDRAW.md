# Withdraw a package at the end of support

Use this procedure while you still have an active publisher grant. It
withdraws **all released versions of one ID**, including earlier versions
that a user might still have installed or saved for rollback. To keep an
older or newer version available, prepare a separate, manually reviewed
selection of withdrawals instead. For a security incident use the private
reporting route immediately. A catalog withdrawal warns users and leaves
local copies in place.

## Example with a single remaining offer

Suppose `ember.watch` shipped as 1.0.0, then 1.1.0. The namespace's latest
catalog release is 1.0.1. You want to end support for both versions.

1. Make a clean branch from current, trusted upstream main. Check the
   active package ID, version and digest in
   `catalog/ember/releases/1.0.1/review.json`. Compare the digest with the
   release you intended to withdraw and reproduce it from the manifest.

   ```sh
   hgs extension check catalog/ember/manifests/watch-1.1.0.json
   ```

2. Set `CURRENT_DIGEST` to that reviewed 64-character lowercase package
   digest. Keep it pinned if the branch changes. If a newer offer has
   appeared, stop and decide whether to withdraw that version too.

   ```sh
   python3 -B tools/withdraw.py ember.watch --digest "$CURRENT_DIGEST"
   git status --short --untracked-files=all
   ```

   Use `--actor LOGIN --actor-id ID` to check a proposed submitter against
   the local registry. The trusted reviewer verifies the actual PR author
   separately. Use `--hgs /absolute/path/to/hgs` to choose a trusted
   executable explicitly. The default comes from PATH.

3. A successful command returns JSON with `apiVersion: 1`, `status:
   "prepared"`, the base commit, new release, removed listing and exact
   `withdrawalsAdded`. In this example the new release contains zero offers
   and two withdrawals. Inspect exactly these changes.

   | File | Change |
   | --- | --- |
   | `catalog/ember/releases/1.0.2/ember.json` | New catalog snapshot |
   | `catalog/ember/releases/1.0.2/review.json` | Reproduced review record |
   | `catalog/ember/listings/watch.json` | Removed listing |

   All historical releases and manifests stay in Git. Other package
   offers, earlier withdrawals and the operator's selection stay intact.
   A snapshot may have at most 32 withdrawals. If the limit prevents
   this change, contact a maintainer and keep every prior withdrawal.

4. Commit only those changes when authorized. Follow the
   [fork and submission instructions](README.md#submit-a-package). Explain
   why support is ending and list the affected versions. After review and
   merge the operator [selects the new snapshot](catalog/OFFICIAL.md)
   separately. Keep the namespace in that selection even with zero offers
   so the notices reach users. [Retiring the publisher](catalog/PUBLISHERS.md)
   is a separate decision.

The helper works offline. Exit 0 prepares a local change. Exit 1 reports
`status: "blocked"` on stderr. Exit 2 reports incorrect arguments. After an
interruption or concurrent edit inspect the working tree and any reported
backup before trying again. Never discard an editor's changes to continue.
