"""Replay Q49 from the saved inputs and model without API calls."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from q49_audit import audit_all, native
from q49_data import D, digest
from q49_freeze import predict_all
from q49_model import load


def replay(archive):
    lock = load(D / "lock.json")
    names = [name + "." + ext for name in lock["inputs"] for ext in ["json", "f32"]]
    names += ["group/" + name + ext for name in ["cross", "frames"] for ext in [".f32", ".json"]]
    names += ["fit.json", "maps.npz"]
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        root = Path(tmp)
        (root / "group").mkdir()
        for name in names:
            if z.getinfo(name).file_size > 8 * 1024 * 1024:
                raise ValueError(name)
            (root / name).write_bytes(z.read(name))
        assert digest(root / "maps.npz") == lock["maps"]
        assert load(root / "fit.json") == lock["fit"]
        for name, h in lock["inputs"].items():
            assert digest(root / (name + ".f32")) == h
        assert predict_all(root) == lock
        for name, data in audit_all(root, D).items():
            assert json.loads(json.dumps(data, default=native, allow_nan=False)) == load(
                D / (name + ".json")
            ), name
        print(
            "Q49 isolated votes, queues, receipts, geometry, parity and outcome summaries reproduced."
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    replay(p.parse_args().archive)
