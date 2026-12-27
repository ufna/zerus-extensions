"""Prepare a local withdrawal of all versions of an offered ID. No commit, PR or upload."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

if __name__ == "__main__":
    # Importing the local validators must not dirty an otherwise clean checkout.
    sys.dont_write_bytecode = True

import submit
from submit import official, publishers, release, review


def prepare(folder, key, digest):
    latest = review.inspect_namespace(folder)
    current = next((p for p in latest["packages"] if p["id"] == key), None)
    if current is None:
        raise ValueError("the package is not currently offered")
    if current["digest"] != digest:
        raise ValueError("review the digest of the current offer before withdrawing it")

    # The immutable review records were reproduced above. Listing history can
    # omit older versions and a later release can repeat an unchanged offer.
    retired = {(p["id"], p["version"]): p for p in latest["withdrawn"]}
    added = []
    for path in sorted((folder / "releases").iterdir(), key=lambda p: release.version(p.name)):
        for row in review.document(path / "review.json")["packages"]:
            identity = (row["id"], row["version"])
            if row["id"] == key and identity not in retired:
                record = {field: row[field] for field in ("id", "version", "digest")}
                retired[identity] = record
                added.append(record)
    if len(retired) > 32:
        raise ValueError("the catalog supports 32 withdrawals, keep all prior withdrawals and contact a maintainer")

    remaining = [row for row in latest["packages"] if row["id"] != key]
    offers = [path.name for path in release.sources(folder, remaining)]
    withdrawals = [path.name for path in release.sources(folder, retired.values())]
    card = folder / "listings" / (key.partition(".")[2] + ".json")
    original = official.read(card, 16 << 10)
    card.unlink()
    number = submit.next_release(latest)
    created = release.create(folder, number, offers, withdrawals)
    # Check the completed tree, including the review file and byte budgets.
    _, published, notices = official.reproduce(folder.parent, folder.name)
    if ([row["digest"] for row in published] != [row["digest"] for row in remaining] or
            notices != [{"namespace": folder.name, **p} for p in retired.values()]):
        raise ValueError("the reproduced catalog differs from the intended withdrawal")
    return created, card, original, added


def materialize(root, folder, created, card, original):
    dest = root / folder.name / "listings" / card.name
    if root.is_symlink() or dest.parent.parent.is_symlink() or dest.parent.is_symlink():
        raise ValueError("linked destination directory")
    target = root / folder.name / "releases" / created.name
    if target.parent.is_symlink() or target.is_symlink() or target.exists():
        raise ValueError("use a fresh local release directory")
    if official.read(dest, 16 << 10) != original:
        raise ValueError("listing changed during preparation")
    files = [created / f"{folder.name}.json", created / "review.json"]
    # Preserve the exact old file until both release files are in place.
    # An intervening editor save must never get overwritten on recovery.
    saved = Path(tempfile.mkdtemp(dir=dest.parent, prefix=".restore-listing-")) / card.name
    try:
        dest.rename(saved)
        try:
            if official.read(saved, 16 << 10) != original:
                raise ValueError("listing changed during preparation")
            submit.materialize(root, folder, files, None)
        except BaseException:
            try:
                os.link(saved, dest, follow_symlinks=False)
            except OSError as error:
                raise ValueError(f"concurrent edit, original preserved in listings/{saved.parent.name}") from error
            saved.unlink()
            raise
        saved.unlink()
    finally:
        submit.remove_empty(saved.parent)


def run(repo, args):
    key = args.package
    if (len(key) > 96 or "." not in key or
            any(not re.fullmatch(review.NAME, part) or part.endswith("-") for part in key.split("."))):
        raise ValueError("expected a complete package ID")
    if not re.fullmatch("[0-9a-f]{64}", args.digest):
        raise ValueError("expected the current package digest as 64 lowercase hex characters")
    namespace = key.partition(".")[0]
    head = submit.clean(repo)
    root = repo / "catalog"
    registry = publishers.load(review.registry_at(repo, head))
    owner = submit.check_actor(registry, namespace, args.actor, args.actor_id)
    with tempfile.TemporaryDirectory(prefix="zerus-extension-withdraw-") as tmp:
        folder = Path(tmp).resolve() / namespace
        prefix = f"catalog/{namespace}/"
        entries = review.entries(repo, head, prefix)
        if not entries:
            raise ValueError("the namespace has no catalog releases")
        for path, oid in entries.items():
            dest = folder / path.removeprefix(prefix)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(review.blob(repo, oid))
        created, card, original, added = prepare(folder, key, args.digest)
        if submit.clean(repo) != head or official.registry(root) != registry:
            raise ValueError("checkout changed during preparation")
        materialize(root, folder, created, card, original)
    return {"apiVersion": 1, "status": "prepared", "namespace": namespace, "owner": owner,
            "id": key, "digest": args.digest, "release": created.name, "withdrawalsAdded": added,
            "removedListing": f"{prefix}listings/{card.name}", "base": head.decode()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("package", metavar="ID", help="currently offered package, e.g. ember.watch")
    parser.add_argument("--digest", required=True, metavar="HEX", help="reviewed current package SHA-256")
    parser.add_argument("--actor", help="check the expected GitHub submitter and account ID")
    parser.add_argument("--actor-id", type=int)
    parser.add_argument("--hgs", type=Path, help="trusted absolute hgs executable, default PATH")
    args = parser.parse_args(argv)
    previous = release.HGS
    try:
        hgs = args.hgs or Path(shutil.which("hgs") or "")
        if not hgs.is_absolute() or not hgs.is_file() or not os.access(hgs, os.X_OK):
            raise ValueError("choose a trusted absolute hgs executable")
        release.HGS = hgs
        print(json.dumps(run(Path.cwd(), args), sort_keys=True))
        return 0
    except (OSError, ValueError, RecursionError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        detail = str(exc)[:320] if isinstance(exc, ValueError) else "check files, versions and checkout"
        print(json.dumps({"apiVersion": 1, "status": "blocked", "reason": detail}), file=sys.stderr)
        return 1
    finally:
        release.HGS = previous


if __name__ == "__main__":
    raise SystemExit(main())
