"""Restore split public SSM inputs and checkpoints from their immutable snapshot."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
BANK = Path("papers/data/rbf-field")
REV = "df915135d879c30be1b2181e983e87941dd39edf"
URL = f"https://raw.githubusercontent.com/yubi-OS/yubiOS/{REV}/"
CHUNK = 8 * 1024**2
INPUTS = {"ssm-q65e-inputs.zip": 9, "ssm-q65e-undated.zip": 8}
WEIGHTS = {"archive/q61/q61-slots.npz": 2, "language.npz": 2}


def checksums(path):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if name in rows or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"Invalid checksum entry: {name}")
        rows[name] = digest
    return rows


def groups():
    """Derive all paths from known filenames, never from downloaded metadata."""
    source = ROOT / BANK
    parts = checksums(source / "SPLIT-ASSETS.sha256")
    inputs = checksums(source / "q65e/inputs/SHA256SUMS")
    weights = json.loads((source / "weights/manifest.json").read_bytes())
    if inputs.keys() != INPUTS.keys():
        raise ValueError("Unexpected Q65e input inventory")
    result = {}
    for folder, files in (("q65e/inputs", INPUTS), ("weights", WEIGHTS)):
        for name, count in files.items():
            target = BANK / folder / name
            expected = inputs[name] if folder != "weights" else weights[name]["sha256"]
            keys = [f"{target.as_posix()}.part-{i:02d}" for i in range(count)]
            result[target] = (expected, {key: parts.pop(key) for key in keys})
    if parts:
        raise ValueError(f"Unexpected parts: {list(parts)}")
    return result


def read_part(stream, key, digest):
    data = stream.read(CHUNK + 1)
    if len(data) > CHUNK or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Part size or checksum mismatch: {key}")
    return data


def restore(dest=ROOT, *, source=None, check=False, weights_only=False):
    """Verify existing parts. Publish each missing part only after it validates."""
    dest = dest.resolve()
    restored = 0
    for target, (expected, parts) in groups().items():
        if weights_only and target.suffix != ".npz":
            continue
        folder = dest / target.parent
        if folder.resolve() != folder:
            raise ValueError(f"Linked destination: {folder}")
        # Q65e readers concatenate a glob. Reject unlisted local fragments too.
        for part in folder.glob(f"{target.name}.part-*"):
            if part.is_symlink() or part.relative_to(dest).as_posix() not in parts:
                raise ValueError(f"Unexpected part: {part}")
        assembled = hashlib.sha256()
        for key, digest in parts.items():
            path = dest / key
            if path.exists() or check:
                with path.open("rb") as stream:
                    data = read_part(stream, key, digest)
            else:
                with (
                    (source / key).open("rb")
                    if source is not None
                    else urlopen(URL + key, timeout=120)
                ) as stream:
                    data = read_part(stream, key, digest)
                folder.mkdir(parents=True, exist_ok=True)
                with TemporaryDirectory(dir=folder) as temp:
                    tmp = Path(temp) / "part"
                    tmp.write_bytes(data)
                    os.link(tmp, path)
                restored += 1
            assembled.update(data)
        if assembled.hexdigest() != expected:
            raise ValueError(f"Assembled checksum mismatch: {target}")
        print(f"{target} verified ({len(parts)} parts)")
    return restored


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dest", type=Path, default=ROOT, help="destination checkout root"
    )
    parser.add_argument("--weights-only", action="store_true", help="omit Q65e ZIPs")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check", action="store_true", help="verify offline, never fetch"
    )
    mode.add_argument("--source", type=Path, help="offline source checkout root")
    print(f"Restored {restore(**vars(parser.parse_args()))} missing parts")
