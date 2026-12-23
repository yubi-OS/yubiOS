"""Hydrate only manifested, byte-verified replay assets from a pinned GitHub snapshot."""

import argparse
import hashlib
import io
import os
from pathlib import Path
import tarfile
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "papers/data/rbf-field"
REV = "98f89db24033bd080a71f2363d91fb7e80ced871"
URL = f"https://codeload.github.com/yubi-OS/yubiOS/tar.gz/{REV}"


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
    if source is None and len(todo) == 1:
        key, h = next(iter(todo.items()))
        url = f"https://raw.githubusercontent.com/yubi-OS/yubiOS/{REV}/papers/data/rbf-field/{key}"
        with urlopen(url, timeout=120) as response:
            raw = response.read(16 * 1024**2)
        verify(raw, h)
        path = dest / key
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as out:
            out.write(raw)
        return
    with (
        open(source, "rb") if source else urlopen(URL, timeout=180)
    ) as stream, tarfile.open(fileobj=stream, mode="r|*") as archive:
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
