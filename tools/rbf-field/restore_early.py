"""Offline reconstruction of the original Q1–Q46 archive exports, without extracting code."""

import argparse
import hashlib
import io
import json
import re
import tempfile
import zlib
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "papers/data/rbf-field"
EARLY = DATA / "recovery-audit/early"


def check(b, expected):
    if hashlib.sha256(b).hexdigest() != expected:
        raise ValueError("digest mismatch: " + expected)
    return b


def single(name):
    if Path(name).name != name or name in ("", ".", ".."):
        raise ValueError("expected basename")
    return name


def collect(d, filename):
    lines = (d / filename).read_text().splitlines()
    out = {}
    for line in lines:
        h, n = line.split("  ", 1)
        if n in out or not re.fullmatch("[0-9a-f]{64}", h):
            raise ValueError("invalid checksum manifest")
        out[n] = h
    return out


def join(parts, filename, name):
    checks = collect(parts, filename)
    names = [n for n in sorted(checks) if n.startswith(name + ".part-")]
    if not names or names != [name + f".part-{i:02d}" for i in range(len(names))]:
        raise ValueError("missing part")
    return b"".join(check((parts / n).read_bytes(), checks[n]) for n in names)


def repository(name):
    p = (ROOT / name).resolve(strict=True)
    if p.relative_to(ROOT).parts[0] not in ("papers", "tools", ".github"):
        raise ValueError("unexpected source")
    return p.read_bytes()


def reconstruct(item, source, structure):
    if "blob" in item:
        return source(item["blob"])
    data = bytearray()
    for name, pos, length, level, key, member_hash in item["entries"]:
        data += structure[pos : pos + length]
        b = source(key)
        if level >= 0:
            z = zlib.compressobj(level, zlib.DEFLATED, -15)
            b = z.compress(b) + z.flush()
        data += b
    pos, length = item["end"]
    data += structure[pos : pos + length]
    return bytes(data)


def restore(folder=None, selected=()):
    index = json.loads((EARLY / "catalogue.json").read_bytes())
    pkg = join(EARLY, "PARTS.sha256", "parts/legacy.zip")
    direct = collect(EARLY, "ARCHIVES.sha256")
    items = index["archives"]
    names = set(direct) | set(items) | {"ssm-q46-inputs.zip"}
    if set(selected) - names:
        raise ValueError("unknown archive")
    chosen = sorted(set(selected) or names)
    if folder and folder.exists():
        raise FileExistsError(folder)
    if folder:
        folder.parent.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory(dir=folder.parent if folder else None) as tmp,
        ZipFile(io.BytesIO(check(pkg, index["supplement_sha256"]))) as z,
    ):

        def source(key):
            loc = index["sources"].get(key)
            if loc is None:
                b = z.read("members/" + key)
            elif isinstance(loc, list):
                b = b"".join(repository(x) for x in loc)
            else:
                b = repository(loc)
            return check(b, key)

        structure = z.read("zip-structure.bin")
        total = 0
        for name in chosen:
            single(name)
            if name in direct:
                raw = check(join(EARLY, "PARTS.sha256", "parts/" + name), direct[name])
            elif name in items:
                item = items[name]
                raw = check(reconstruct(item, source, structure), item["sha256"])
                if len(raw) != item["size"]:
                    raise ValueError(name)
            else:
                raw = check(
                    join(DATA / "survival/inputs", "SHA256SUMS", name),
                    "41b222de6ce7ef4f03ff37cc8a9e892e510aea833a711b95eedc9f6f543ca302",
                )
            if name.endswith(".zip"):
                with ZipFile(io.BytesIO(raw)) as archive:
                    if archive.testzip() is not None:
                        raise ValueError("corrupt archive " + name)
            if folder:
                (Path(tmp) / name).write_bytes(raw)
            total += len(raw)
        if folder:
            Path(tmp).rename(folder)
    print(f"{len(chosen)} exports verified, {total} bytes")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--output",
        type=Path,
        help="new directory for the selected files, otherwise verify only",
    )
    p.add_argument("names", nargs="*", help="archive basenames, default all")
    opts = p.parse_args()
    restore(opts.output, opts.names)
