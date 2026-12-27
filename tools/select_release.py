"""Reproduce the next browser and desktop selection from a reviewed main commit.

The default mode prints a summary. --patch prints just a proposed diff on
stdout for inspection and git apply. Neither mode publishes anything.
"""

import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import preflight
from preflight import ROOT, SELECTION, SNAPSHOT, official, review
import release


def generate(base, namespace):
    if (not re.fullmatch(review.SHA, base)
            or review.git(ROOT, "rev-parse", "HEAD").decode().strip() != base
            or review.git(ROOT, "status", "--porcelain", "--untracked-files=normal")):
        raise ValueError("use a clean checkout at the exact reviewed main commit")
    if not re.fullmatch(review.NAME, namespace):
        raise ValueError("invalid publisher name")
    old_lock = preflight.metadata(base, SELECTION)
    old_snapshot = preflight.snapshot(base)
    before = json.loads(old_snapshot, object_pairs_hook=review.unique)
    names = preflight.namespaces(old_lock)
    lock = json.loads(old_lock, object_pairs_hook=review.unique)
    with tempfile.TemporaryDirectory(prefix="zerus-selection-") as directory:
        root = Path(directory)
        (root / "publishers.json").write_bytes(preflight.metadata(base, review.REGISTRY))
        owners = official.registry(root)
        if namespace not in owners or not names <= owners.keys():
            raise ValueError("unknown publisher")
        selected = names | {namespace}
        if len(selected) > official.MAX_SOURCES:
            raise ValueError("too many publishers")
        for name in sorted(selected):
            prefix = f"catalog/{name}/"
            for path, oid in review.entries(ROOT, base, prefix).items():
                target = root / name / path.removeprefix(prefix)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(review.blob(ROOT, oid))
        pin = official.candidate(root, namespace)
        if namespace in names:
            lock["sources"] = [pin if item["namespace"] == namespace else item
                               for item in lock["sources"]]
        else:
            lock["sources"].append(pin)
        new_lock = (json.dumps(lock, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
        (root / official.LOCK).write_bytes(new_lock)
        new_snapshot = official.export(root)
    after = json.loads(new_snapshot)
    if any(row not in after["withdrawn"] for row in before["withdrawn"]):
        raise ValueError("cannot drop an earlier withdrawal")
    patch = "".join(
        line for name, old, new in [(SELECTION, old_lock, new_lock), (SNAPSHOT, old_snapshot, new_snapshot)]
        for line in difflib.unified_diff(old.decode().splitlines(True), new.decode().splitlines(True),
                                         "a/" + name, "b/" + name))
    if review.git(ROOT, "rev-parse", "HEAD").decode().strip() != base:
        raise ValueError("the checkout moved during review")
    return {"apiVersion": 1, "status": "needs_operator_review" if patch else "current",
            "base": base, "selection": pin, "publisherStatus": owners[namespace].status,
            "catalogSha256": hashlib.sha256(new_snapshot).hexdigest(),
            "withdrawn": len(after["withdrawn"]), "offers": len(after["entries"])}, patch


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("namespace")
    parser.add_argument("--base", required=True, help="exact reviewed main commit")
    parser.add_argument("--hgs", type=Path, required=True, help="absolute path of a trusted hgs")
    parser.add_argument("--patch", action="store_true", help="emit only the proposed diff")
    args = parser.parse_args()
    if not args.hgs.is_absolute() or not args.hgs.is_file():
        parser.error("choose an absolute path to hgs")
    release.HGS = args.hgs
    try:
        summary, patch = generate(args.base, args.namespace)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        print(json.dumps({"apiVersion": 1, "status": "blocked", "reason": str(error)}), file=sys.stderr)
        return 1
    if args.patch:
        sys.stdout.buffer.write(patch.encode())
    else:
        print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
