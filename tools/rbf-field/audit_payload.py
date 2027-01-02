"""Recount the PR 342 review snapshot from Git objects, ignoring hydrated files."""

import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEAD = "df915135d879c30be1b2181e983e87941dd39edf"
BASE = "1b1be364cb193708ff699e499d18ba3e0098f944"


def git(*args, data=None):
    return subprocess.check_output(["git", *args], cwd=ROOT, input=data)


def kind(path, size):
    if ".part-" in path:
        return "split"
    if path.endswith(".npz"):
        return "npz"
    if path.endswith(".json") and size >= 1_000_000:
        return "large_json"
    return "other"


def audit():
    if git("merge-base", BASE, HEAD).strip().decode() != BASE:
        raise ValueError("fetch the full base and reviewed branch ancestry")
    changed = set(
        git("diff", "--name-only", "-z", BASE, HEAD).decode().split("\0")[:-1]
    )
    counts, sizes, rows = Counter(), Counter(), []
    for entry in git("ls-tree", "-rlz", HEAD).split(b"\0")[:-1]:
        meta, path = entry.decode().split("\t", 1)
        if path not in changed:
            continue
        changed.remove(path)
        _, _, oid, length = meta.split()
        size = int(length)
        group = kind(path, size)
        counts[group] += 1
        sizes[group] += size
        if group != "other":
            digest = hashlib.sha256(git("cat-file", "blob", oid)).hexdigest()
            rows.append({"path": path, "bytes": size, "sha256": digest, "group": group})
    if changed:
        raise ValueError("unexpected deleted paths")
    # Unique objects reachable from the review head but absent from the base.
    # Uncompressed blob bytes are independent of local delta packing.
    objects = git("rev-list", "--objects", "--no-object-names", BASE + ".." + HEAD)
    history = git("cat-file", "--batch-check=%(objecttype) %(objectsize)", data=objects)
    blobs = [
        int(line.split()[1])
        for line in history.splitlines()
        if line.startswith(b"blob ")
    ]
    return {
        "head": HEAD,
        "base": BASE,
        "commits": int(git("rev-list", "--count", BASE + ".." + HEAD)),
        "changed_paths": sum(counts.values()),
        "changed_path_bytes": sum(sizes.values()),
        "counts": counts,
        "bytes": sizes,
        "unique_new_blobs": len(blobs),
        "unique_new_blob_bytes": sum(blobs),
        "inventory": rows,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
