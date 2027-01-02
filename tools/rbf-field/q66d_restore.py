"""Restore the nine Q66d streams and both readback traces offline."""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

TOOLS = Path(__file__).resolve().parent
DATA = TOOLS.parents[1] / "papers/data/rbf-field/q66d"
INPUTS = DATA / "inputs"
CHUNK = 1_550_000
ROWS = {
    "d/queries": 320,
    "d/keys": 2409,
    "d/feedback": 477,
    "transfer/queries": 288,
    "transfer/keys": 1851,
    "transfer/feedback": 697,
    "extension/refs": 114,
    "extension/edits": 777,
    "extension/lexical": 9,
}
FILES = [stem + ext for stem in ROWS for ext in (".json", ".f32")] + [
    "extension/residual-trace.npz",
    "extension/residual-receiver.npz",
]


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def compact(blob):
    """Only accept coordinates with bit-exact recovery, including signed zero."""
    values = np.frombuffer(blob, "<f4")
    if not np.isfinite(values).all():
        raise ValueError("non-finite coordinate")
    small = values.astype("<f2")
    if small.astype("<f4").tobytes() != blob:
        raise ValueError("inexact binary16")
    return small.tobytes()


def validate(files):
    """Tie the restored streams back to the original receipts, before installing."""
    hashes = {name: digest(files[name]) for name in FILES}
    for stem, n in ROWS.items():
        texts = json.loads(files[stem + ".json"])
        if (
            not isinstance(texts, list)
            or len(texts) != n
            or not all(isinstance(s, str) and s for s in texts)
            or len(files[stem + ".f32"]) != n * 4096
        ):
            raise ValueError(f"bad stream {stem}")
    for folder, panel in [("d", "routing"), ("transfer", "transfer")]:
        receipt = json.loads((DATA / f"{panel}-receipts.json").read_bytes())
        if receipt["inputs"] != {
            name.split("/")[1]: value
            for name, value in hashes.items()
            if name.startswith(folder + "/")
        }:
            raise ValueError(f"{panel} fingerprint mismatch")
    for name, value in json.loads((DATA / "residual-inputs.json").read_bytes())[
        "vectors_and_order"
    ].items():
        if name.startswith("extension/") and hashes[name] != value:
            raise ValueError(f"residual fingerprint mismatch for {name}")
    if (
        hashes["extension/lexical.f32"]
        != json.loads((DATA / "lexical.json").read_bytes())["lexical_cls_sha256"]
    ):
        raise ValueError("lexical fingerprint mismatch")
    return hashes


def member(name):
    return name.removesuffix(".f32") + ".f16" if name.endswith(".f32") else name


def part(index):
    return f"q66d.zip.part-{index:02d}"


def pack(base, dest):
    files = {name: (base / name).read_bytes() for name in FILES}
    hashes = validate(files)
    data = io.BytesIO()
    with ZipFile(data, "w") as z:
        for name, blob in files.items():
            if name.endswith(".f32"):
                blob = compact(blob)
            z.writestr(ZipInfo(member(name)), blob, compress_type=ZIP_DEFLATED)
    raw = data.getvalue()
    dest.mkdir(parents=True, exist_ok=False)
    parts = {}
    for i, start in enumerate(range(0, len(raw), CHUNK)):
        chunk = raw[start : start + CHUNK]
        (dest / part(i)).write_bytes(chunk)
        parts[part(i)] = digest(chunk)
    manifest = {"parts": parts, "archive": digest(raw), "restored": hashes}
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def read_inputs(source=INPUTS):
    manifest = json.loads((source / "manifest.json").read_bytes())
    parts = manifest["parts"]
    expected = [part(i) for i in range(len(parts))]
    if (
        sorted(parts) != expected
        or sorted(p.name for p in source.glob("q66d.zip.part-*")) != expected
    ):
        raise ValueError("part inventory mismatch")
    data = io.BytesIO()
    for name in expected:
        path = source / name
        if path.is_symlink() or path.stat().st_size > CHUNK:
            raise ValueError(f"invalid part {name}")
        blob = path.read_bytes()
        if digest(blob) != parts[name]:
            raise ValueError(f"damaged part {name}")
        data.write(blob)
    if digest(data.getvalue()) != manifest["archive"]:
        raise ValueError("archive fingerprint mismatch")
    files = {}
    with ZipFile(data) as z:
        if z.namelist() != list(map(member, FILES)):
            raise ValueError("unexpected ZIP contents")
        for name in FILES:
            with z.open(member(name)) as stream:
                blob = stream.read(5_000_001)
            if len(blob) > 5_000_000:
                raise ValueError(f"oversized member {name}")
            if name.endswith(".f32"):
                blob = np.frombuffer(blob, "<f2").astype("<f4").tobytes()
            files[name] = blob
    if validate(files) != manifest["restored"]:
        raise ValueError("restored fingerprint mismatch")
    return files


def restore(base, *, check=False, source=INPUTS):
    files = read_inputs(source)
    absent = []
    for name, blob in files.items():
        path = base / name
        if path.parent.is_symlink() or path.is_symlink():
            raise ValueError(f"linked destination {path}")
        if path.exists():
            if path.read_bytes() != blob:
                raise ValueError(f"changed input {path}")
        elif check:
            raise FileNotFoundError(path)
        else:
            absent.append(path)
    for path in absent:
        path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=path.parent) as temp:
            staged = Path(temp) / "stream"
            staged.write_bytes(files[path.relative_to(base).as_posix()])
            os.link(staged, path)
    return len(absent)


def replay(base, weights):
    """Compare fresh decisions in scratch. Never regenerate over the evidence."""
    from q66d_infer import infer

    with TemporaryDirectory() as temporary:
        out = Path(temporary)
        for folder, panel in [("d", "routing"), ("transfer", "transfer")]:
            infer(base / folder, weights, "deliver", folder == "transfer", output=out)
            name = panel + "-receipts.json"
            if (out / name).read_bytes() != (DATA / name).read_bytes():
                raise ValueError(f"numerical replay drift in {name}")
            print(name, "byte-exact", flush=True)
    for script, args in [
        ("q66d_score.py", []),
        ("q66d_score.py", ["--transfer"]),
        ("q66d_residual.py", ["verify", base, "--weights", weights]),
        ("q66d_residual_score.py", ["--base", base]),
        ("q66d_residual_receiver.py", ["--base", base]),
        ("q66d_lexical_study.py", [base, weights]),
    ]:
        subprocess.run([sys.executable, "-B", TOOLS / script, *args], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--pack", type=Path, metavar="NEW_DIR")
    group.add_argument(
        "--check", action="store_true", help="verify existing outputs only"
    )
    group.add_argument("--replay", type=Path, metavar="WEIGHTS")
    args = parser.parse_args()
    if args.pack:
        pack(args.base, args.pack)
    else:
        count = restore(args.base.resolve(), check=args.check)
        print(f"{len(FILES)} files verified, {count} restored", flush=True)
        if args.replay:
            replay(args.base, args.replay)
