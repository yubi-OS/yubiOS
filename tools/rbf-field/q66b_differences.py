"""Per-offer score offsets in the frozen menu order. No vector coordinates."""

import argparse
from pathlib import Path

import numpy as np
from q53_data import load
from q54_decoder import unit
from q66_switch import matrix
from q66_switch_run import add_stream
from q66b_quantity import previous


def offsets(work, primary, original):
    bank = previous(primary, original)
    add_stream(work, "keys", load(work / "keys.json"), bank)
    inputs = unit(matrix(work / "trial.f32", 3072))
    menus = load(work / "offers.json")
    chosen = load(work / "chosen.json")
    diffs = []
    for row, (m, n, *_), pick in zip(inputs, menus, chosen, strict=True):
        if not m or not pick:
            raise ValueError("this receipt requires complete menus")
        a = unit(np.stack([bank[t] for t in m])) @ row
        b = unit(np.stack([bank[t] for t in n])) @ row
        ref = a[pick[3]]
        diffs.append([a - ref, b - ref])
    a, b = np.stack(diffs, axis=1)
    np.savez_compressed(work / "offer-differences.npz", original=a, dated=b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("work", "primary", "original"):
        parser.add_argument(arg, type=Path)
    offsets(**vars(parser.parse_args()))
