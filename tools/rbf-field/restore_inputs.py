"""Verify seven split SSM input kits and restore to a fresh directory offline."""

import argparse
import hashlib
import re
import stat
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile

from replay_split import BANK, ROOT, checksums, groups, read_part

DATA = ROOT / BANK
EARLY = {"ssm-q65e-inputs.zip": "primary", "ssm-q65e-undated.zip": "undated"}
LATER = {
    "ssm-q66-inputs.zip": ("original", 5, "q66/inputs.sha256"),
    "ssm-q66b-probe-inputs.zip": ("probe", 2, "q66b/inputs.sha256"),
    "ssm-q66b-inputs.zip": ("prior", 15, "q66b/numerical.sha256"),
    "ssm-q66c-inputs.zip": ("pilot", 3, "q66c/numerical.sha256"),
    "ssm-q66c-trial-inputs.zip": ("trial", 25, "q66c/trial/inputs.sha256"),
}


def kits():
    """Use the original 17 Q65e part hashes and the newly published 50 parts."""
    for target, (digest, chunks) in groups().items():
        if target.name in EARLY:
            paths = {ROOT / key: sha for key, sha in chunks.items()}
            if (
                set((ROOT / target).parent.glob(target.name + ".part-*"))
                != paths.keys()
            ):
                raise ValueError(
                    f"Q65e parts missing or unexpected. Run replay_split.py for {target}"
                )
            yield EARLY[target.name], paths, digest, None
    folder = DATA / "replay-inputs"
    hashes = checksums(DATA / "REPLAY-KITS.sha256")
    chunks = checksums(DATA / "REPLAY-PARTS.sha256")
    if (
        hashes.keys() != LATER.keys()
        or {p.name for p in folder.glob("*.part-*")} != chunks.keys()
    ):
        raise ValueError("Q66 archive or part inventory mismatch")
    for name, (label, count, manifest) in LATER.items():
        paths = {}
        for i in range(count):
            key = f"{name}.part-{i:02d}"
            if key not in chunks:
                raise ValueError(f"missing part {key}")
            paths[folder / key] = chunks.pop(key)
        yield label, paths, hashes[name], DATA / manifest
    if chunks:
        raise ValueError("unexpected parts")


def assemble(parts, expected, output):
    h = hashlib.sha256()
    for path, sha in parts.items():
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"invalid part {path}")
        with path.open("rb") as stream:
            block = read_part(stream, path.name, sha)
        h.update(block)
        output.write(block)
    if h.hexdigest() != expected:
        raise ValueError("assembled archive mismatch")
    output.seek(0)


def unpack(z, folder, manifest, check):
    """Only expand checked members. Existing destinations are read-only."""
    names = z.namelist()
    if len(set(names)) != len(names):
        raise ValueError("duplicate archive entry")
    if manifest is None:
        expected = checksums(zipfile.Path(z, "SHA256SUMS"))
        extras = {"SHA256SUMS"}
    else:
        expected = checksums(manifest)
        extras = set()
        if manifest.name == "inputs.sha256" and manifest.parent.name in ("q66", "q66b"):
            if z.read("inputs.sha256") != manifest.read_bytes():
                raise ValueError("embedded input manifest mismatch")
            extras = {"inputs.sha256", "README.txt"}
    if set(names) - {"vectors/"} != expected.keys() | extras:
        raise ValueError("archive members differ from file manifest")
    for entry in z.infolist():
        name = entry.filename
        if name == "vectors/" and manifest is None:
            continue
        if not re.fullmatch(
            r"(?:vectors/)?[A-Za-z0-9][A-Za-z0-9_.-]*", name
        ) or stat.S_ISLNK(entry.external_attr >> 16):
            raise ValueError(f"unsafe member {name}")
        dest = folder / name
        if folder.is_symlink() or dest.parent.is_symlink() or dest.is_symlink():
            raise ValueError(f"linked output {dest}")
        if not check:
            dest.parent.mkdir(parents=True, exist_ok=True)
        with z.open(entry) as member:
            if check:
                digest = hashlib.file_digest(member, "sha256").hexdigest()
            else:
                h = hashlib.sha256()
                with dest.open("xb") as out:
                    while block := member.read(1 << 20):
                        h.update(block)
                        out.write(block)
                digest = h.hexdigest()
        if name in expected and digest != expected[name]:
            raise ValueError(f"file manifest mismatch {name}")
        with dest.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"restored file mismatch {dest}")
    return len(expected)


def restore(base, *, check=False):
    if base.is_symlink():
        raise ValueError(f"linked base {base}")
    base = base.absolute()
    if base.exists() and any(base.iterdir()):
        check = True
    if not check:
        base.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=None if check else base.parent) as temp:
        target = base if check else Path(temp) / "inputs"
        total = 0
        for label, parts, digest, manifest in kits():
            with TemporaryFile() as raw:
                assemble(parts, digest, raw)
                with zipfile.ZipFile(raw) as z:
                    count = unpack(z, target / label, manifest, check)
            print(
                f"{label} verified ({len(parts)} parts, {count} file hashes)",
                flush=True,
            )
            total += count
        if not check:
            target.rename(base)
    return total


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--check", action="store_true", help="only verify existing outputs")
    args = p.parse_args()
    print(f"Verified {restore(args.base, check=args.check)} file hashes")
