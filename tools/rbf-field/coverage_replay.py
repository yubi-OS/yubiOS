"""Replay the independent Q50 validation from raw CLS rows without further embedding calls."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from coverage_audit import audit
from coverage_data import D, N, generate
from coverage_freeze import run
from coverage_reach import run as reach
from coverage_sparse import simulate
from q48_data import digest
from q48_model import load


def replay(archive):
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        root = Path(tmp)
        generate(root)
        assert load(root / "manifest.json") == load(D / "manifest.json")
        (root / "group").mkdir()
        names = [f"{i}.f32" for i in range(N)]
        names += [
            "group/" + name + "." + ext for name in ("frames", "cross") for ext in ("f32", "json")
        ]
        for name in names:
            if z.getinfo(name).file_size > 2 * 1024 * 1024:
                raise ValueError(name)
            (root / name).write_bytes(z.read(name))
        for i in range(N):
            assert z.read(f"{i}.json") == (root / f"{i}.json").read_bytes()
        lock = load(D / "blind.json")
        for n, h in lock["vectors"].items():
            assert digest(root / f"{n}.f32") == h
        assert run(root) == lock
        result = audit(root)
        assert result == load(D / "results.json")
        assert simulate(root) == load(D / "sparse.json")
        assert reach(root) == load(D / "reach.json")
        for name in ("plans", "blocks", "former-receipts", "names-receipts"):
            assert z.read(name + ".json") == (root / (name + ".json")).read_bytes()
        print(
            "Reproduced fresh vectors' hashes, plans, tensor checks, EV02 replies, block counts, reduced pools and comparisons."
        )


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
