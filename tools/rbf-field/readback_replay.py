"""Replay from the fresh archive in a temporary directory, without network access."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from q48_data import digest
from q48_model import load
from readback_audit import audit
from readback_contrast import fresh
from readback_data import D, N, generate
from readback_freeze import run


def replay(path):
    lock = load(D / "blind.json")
    with ZipFile(path) as z, TemporaryDirectory() as tmp:
        root = Path(tmp)
        generate(root)
        assert load(root / "manifest.json") == load(D / "manifest.json")
        (root / "group").mkdir()
        files = [f"{i}.f32" for i in range(N)]
        files.extend(
            f"group/{name}.{ext}" for name in ("cross", "frames") for ext in ("f32", "json")
        )
        for name in files:
            if z.getinfo(name).file_size > 2 * 1024 * 1024:
                raise ValueError(name)
            (root / name).write_bytes(z.read(name))
        for i in range(N):
            assert (root / f"{i}.json").read_bytes() == z.read(f"{i}.json")
            assert digest(root / f"{i}.f32") == lock["vectors"][str(i)]
        assert run(root) == lock
        assert audit(root) == load(D / "results.json")
        report = load(D / "contrast.json")
        assert fresh(root) == {key: report[key] for key in ("fresh", "sparse")}
        for key in ("plans", "receipts", "blocks"):
            assert z.read(key + ".json") == (root / (key + ".json")).read_bytes()
        print(
            "Fresh inputs, purchases, tensor checks, receipts, sparse pools, receiver scores and results reproduced."
        )


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
