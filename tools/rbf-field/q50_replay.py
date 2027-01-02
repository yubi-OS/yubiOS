"""Offline replay from raw embeddings. Use the locked numerical stack and one BLAS thread."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from q50_audit import audit, native
from q50_freeze import D, digest, load, run
from q50_model import collect, train
from q50_null import run as nulls
from q50_voice import train as voice


def replay(archive, refit):
    lock = load(D / "frozen.json")
    names = [name + "." + ext for name in lock["inputs"] for ext in ("json", "f32")]
    names += [
        "group/" + name + "." + ext for name in ("cross", "frames") for ext in ("json", "f32")
    ]
    names += ["maps.npz", "voice.npz"]
    if refit:
        names.extend(f"development/{i}.f32" for i in range(40))
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        root = Path(tmp)
        for name in names:
            if z.getinfo(name).file_size > 8 * 1024 * 1024:
                raise ValueError(name)
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(z.read(name))
        for name in ("maps.npz", "voice.npz"):
            assert digest(root / name) == lock["frozen"][name]
        if refit:
            dev = root / "development"
            assert train(collect(dev)) == load(D / "model.json")
            maps = dict(np.load(root / "voice.npz"))
            for key, a in voice(dev).items():
                np.testing.assert_allclose(a, maps[key], atol=1e-10)
            assert nulls(dev) == load(D / "null.json")
            print("Development fit and all 36 null selections reproduced.", flush=True)
        assert run(root) == lock
        for name, report in audit(root, D).items():
            assert json.loads(json.dumps(report, default=native, allow_nan=False)) == load(
                D / (name + ".json")
            ), name
        print(
            "Q50 inputs, votes, parity, queues, receipts, geometry and all outcome tables reproduced."
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    p.add_argument("--refit", action="store_true")
    args = p.parse_args()
    replay(args.archive, args.refit)
