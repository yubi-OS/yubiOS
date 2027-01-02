"""Verify the recovery archive without deserializing Python objects or calling a service."""

import argparse
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from restore_early import DATA, check, collect, join

D = DATA / "recovery-audit"
FOLDS = "4a6ab03160a4aaaf5a9dd11297c747d87867483123b8420ba64361e824b34237"


def verify():
    folder = D / "additional"
    records = collect(folder, "SHA256SUMS")
    if len(records) != 5:
        raise ValueError("control inventory")
    for name, h in records.items():
        raw = check((folder / name).read_bytes(), h)
        if name.endswith(".zip"):
            with ZipFile(io.BytesIO(raw)) as z:
                if z.testzip():
                    raise ValueError(name)
        else:
            json.loads(raw)
    parts = check(join(D / "folds", "SHA256SUMS", "q60-folds.npz"), FOLDS)
    receipts = json.loads((D / "weights/q60-folds.json").read_bytes())
    with np.load(io.BytesIO(parts), allow_pickle=False) as z:
        if len(receipts) != 132 or set(receipts) != set(z.files):
            raise ValueError("fold inventory")
        for n, r in receipts.items():
            a = z[n]
            if (
                list(a.shape) != r["shape"]
                or a.dtype.str != "<f8"
                or not np.isfinite(a).all()
            ):
                raise ValueError(n)
            check(a.tobytes(), r["sha256"])
    return parts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folds", type=Path)
    args = p.parse_args()
    data = verify()
    if args.folds:
        with args.folds.open("xb") as stream:
            stream.write(data)
    print("Five historical controls and 132 Q60 fold matrices verified.")
