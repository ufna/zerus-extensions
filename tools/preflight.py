"""Review exact Git objects with trusted base tools. A successful preflight grants no approval."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "catalog"))
import official
import review


SNAPSHOT = "catalog.json"
SELECTION = "catalog/" + official.LOCK


def snapshot(commit):
    # Only this exact top-level generated object has the larger limit.
    # Registry, lock and publisher files keep review.entries' 256 KiB cap.
    row = review.git(ROOT, "ls-tree", "-lz", commit, "--", SNAPSHOT)
    match = re.fullmatch(rb"100644 blob ([0-9a-f]{40}) +([0-9]{1,10})\tcatalog\.json\0", row)
    if not match or not 0 < int(match[2]) <= official.MAX_BYTES:
        raise ValueError("expected an ordinary catalog.json of at most 1 MiB")
    return review.git(ROOT, "cat-file", "blob", match[1].decode(), limit=official.MAX_BYTES)


def metadata(commit, path):
    files = review.entries(ROOT, commit, path)
    if set(files) != {path}:
        raise ValueError("missing registry or operator selection")
    return review.blob(ROOT, files[path])


def namespaces(raw):
    lock = json.loads(raw.decode(), object_pairs_hook=review.unique)
    sources = lock.get("sources") if isinstance(lock, dict) else None
    if not isinstance(sources, list) or not 1 <= len(sources) <= official.MAX_SOURCES:
        raise ValueError("invalid operator selection")
    names = set()
    for item in sources:
        name = item.get("namespace") if isinstance(item, dict) else None
        if not isinstance(name, str) or not re.fullmatch(review.NAME, name) or name in names:
            raise ValueError("invalid or duplicate selected namespace")
        names.add(name)
    return names


def check_selection(base, head):
    lock = metadata(head, SELECTION)
    names = namespaces(lock)
    if not namespaces(metadata(base, SELECTION)) <= names:
        raise ValueError("cannot drop an existing publisher")
    data = snapshot(head)
    # Copy only committed base data. Neither a candidate namespace nor an
    # untracked local file can contribute to an operator selection.
    with tempfile.TemporaryDirectory(prefix="zerus-selection-") as tmp:
        source = Path(tmp)
        (source / "publishers.json").write_bytes(metadata(base, review.REGISTRY))
        (source / official.LOCK).write_bytes(lock)
        if not names <= set(official.registry(source)):
            raise ValueError("unregistered namespace in operator selection")
        for name in sorted(names):
            prefix = f"catalog/{name}/"
            for path, oid in review.entries(ROOT, base, prefix).items():
                target = source / name / path.removeprefix(prefix)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(review.blob(ROOT, oid))
        if official.export(source) != data:
            raise ValueError("the selection does not match the reviewed data")
    before = json.loads(snapshot(base).decode(), object_pairs_hook=review.unique)
    after = json.loads(data.decode(), object_pairs_hook=review.unique)
    if any(row not in after["withdrawn"] for row in before["withdrawn"]):
        raise ValueError("cannot remove a withdrawal")
    return hashlib.sha256(data).hexdigest()


def preflight(head, actor, number):
    if not re.fullmatch(review.SHA, head) or review.git(ROOT, "cat-file", "-t", head) != b"commit\n":
        raise ValueError("use an exact candidate commit")
    actor, number = review.account(actor.lower(), int(number))
    base = review.git(ROOT, "rev-parse", "HEAD").decode().strip()
    if review.git(ROOT, "merge-base", base, head).decode().strip() != base:
        raise ValueError("refresh this branch from main")
    raw = review.git(ROOT, "diff-tree", "-r", "--no-renames", "--no-ext-diff",
                     "--name-only", "-z", base, head)
    changed = {path.decode() for path in raw.split(b"\0") if path}
    if not changed:
        raise ValueError("the proposal has no changes")
    selected = {SNAPSHOT, SELECTION}
    scope = {"apiVersion": 1, "base": base, "head": head, "actor": actor, "actorId": number}
    if selected & changed:
        if not changed <= selected:
            raise ValueError("select reviewed material separately")
        digest = check_selection(base, head)
        return {**scope, "status": "needs_operator_review", "catalogSha256": digest}
    if any(p == review.REGISTRY or p.startswith("catalog/") and p.count("/") >= 2 for p in changed):
        return review.review(ROOT, base, head, actor, number)
    return {**scope, "status": "needs_maintainer_review"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("head", help="full proposed Git commit ID, already fetched locally")
    parser.add_argument("login", help="GitHub login that opened the proposal")
    parser.add_argument("account", help="numeric GitHub account ID")
    # Keep positional validation and machine-readable rejection semantics.
    if sys.argv[1:] in (["-h"], ["--help"]):
        parser.print_help()
        raise SystemExit(0)
    try:
        print(json.dumps(preflight(*sys.argv[1:]), sort_keys=True))
    except (ValueError, KeyError, TypeError, RecursionError, OSError, subprocess.SubprocessError) as error:
        reason = str(error)[:320] if isinstance(error, ValueError) else "cannot verify the proposed revision"
        print(json.dumps({"apiVersion": 1, "status": "blocked", "reason": reason}), file=sys.stderr)
        raise SystemExit(1)
