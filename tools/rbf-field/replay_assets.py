"""Verify tracked replay assets or copy them from an offline checkout or archive."""

import argparse
import hashlib
import io
import os
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "papers/data/rbf-field"
REV = "98f89db24033bd080a71f2363d91fb7e80ced871"


def manifest():
    rows = {}
    for line in (BANK / "ASSETS.sha256").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if (
            name in rows
            or Path(name).is_absolute()
            or ".." in Path(name).parts
            or len(digest) != 64
        ):
            raise ValueError(name)
        rows[name] = digest
    if len(rows) != 124:
        raise ValueError("Expected all 124 historical inputs")
    return rows


def verify(buf, expected):
    if hashlib.sha256(buf).hexdigest() != expected:
        raise ValueError("asset digest mismatch")


def restore(dest, source=None, only=None, check=False):
    rows = manifest()
    todo = {}
    for key, h in rows.items():
        if only and key not in only:
            continue
        path = dest / key
        if not path.resolve().is_relative_to(dest.resolve()):
            raise ValueError(key)
        if path.exists() or check:
            verify(path.read_bytes(), h)
        else:
            todo[key] = h
    if only and set(only) - rows.keys():
        raise ValueError("unknown asset")
    if not todo:
        return
    if source is None:
        for key, digest in todo.items():
            raw = (BANK / key).read_bytes()
            verify(raw, digest)
            path = dest / key
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as out:
                out.write(raw)
        return
    with tarfile.open(source, mode="r|*") as archive:
        for member in archive:
            name = member.name.removeprefix(f"yubiOS-{REV}/papers/data/rbf-field/")
            if name not in todo:
                continue
            if not member.isfile() or member.size > 16 * 1024**2:
                raise ValueError(name)
            raw = archive.extractfile(member).read()
            verify(raw, todo.pop(name))
            path = dest / name
            path.parent.mkdir(exist_ok=True, parents=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                tmp.write(raw)
            try:
                os.link(tmp.name, path)
            finally:
                Path(tmp.name).unlink()
    if todo:
        raise ValueError(list(todo))


def pack(dest, output):
    with tarfile.open(output, "x:gz") as tf:
        for name, h in manifest().items():
            raw = (dest / name).read_bytes()
            verify(raw, h)
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            tf.addfile(info, io.BytesIO(raw))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dest", type=Path, default=BANK)
    p.add_argument("--archive", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--check", action="store_true")
    p.add_argument("--only", nargs="+")
    args = p.parse_args()
    restore(args.dest, args.archive, args.only, args.check)
    if args.pack:
        pack(args.dest, args.pack)
