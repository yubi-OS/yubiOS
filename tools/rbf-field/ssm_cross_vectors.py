"""Generate private, label-blind trajectory packets from the sealed CLS capture."""

import argparse
from pathlib import Path

import numpy as np
import ssm_cross_fit as fit
import ssm_cross_route as geom
from q53_data import load, save, sha
from ssm_cross_panel import ROOT


def _number(x):
    return float(f"{x:.9g}") if x else 0.0


def _pairs(z):
    """Keep complex coordinates in the last dimension, including genuine zeros."""
    return np.stack([z.real, z.imag], axis=-1)


def _trace(block, bank, model):
    k, erased, meta, queries, ref = fit.observations(bank, block, True)
    n = sum(len(r["lines"]) for r in block)
    field = model["field"]
    lex = geom.observe(geom.lexical(ref, queries), field)
    observed = geom.observe(k, field)
    native = k[:n, 0]
    last = k[:n, -1]
    scores = {
        "native_gibbs": geom.soft(64 * native) @ geom.Y,
        "erased": geom.observe(erased[:n, -1], field).real,
        "swap": geom.observe(last[:, geom.SWAP], field).real,
    }
    explicit = np.zeros(n)
    for head, values in [("native", native), ("field", last)]:
        read = geom.read(values, model[head])
        for key, v in read.items():
            scores[f"{head}_{key}"] = v.real
        explicit = np.maximum(explicit, abs(read["adaptive"] - read["explicit"]))
    # S12 is the actual readout of the field at S11. Receipts for both
    # participants follow the input queries, alternating in registry order.
    arrays = {
        "z": _pairs(np.column_stack([lex[:n], observed[:n], observed[:n, -1]])),
        "lex": _pairs(lex[n:].reshape(n, 2)),
        "return": _pairs(observed[n:, -1].reshape(n, 2)),
    }
    equivariance = abs(scores["swap"] + scores["field_adaptive"])
    start = 0
    for row in block:
        s = slice(start, start + len(row["lines"]))
        yield {
            **{
                key: [[[_number(x), _number(y)] for x, y in trace] for trace in arr[s]]
                for key, arr in arrays.items()
            },
            "scores": {key: list(map(_number, v[s])) for key, v in scores.items()},
            "check": {
                "depth": meta["depth"],
                "gate": meta["gate"],
                "v2": _number(meta["v2"]),
                "walsh_error": _number(meta["walsh_error"]),
                "equivariance": _number(max(equivariance[s])),
                "explicit": _number(max(explicit[s])),
            },
        }
        start = s.stop


def packets(rows, bank, model):
    """Route one bank at a time and restore panel order even for interleaved rows."""
    cases = [r for r in rows if r["split"] != "train"]
    traced = {}
    for block in fit.groups(cases):
        for row, packet in zip(block, _trace(block, bank, model), strict=True):
            traced[id(row)] = packet
    result = {}
    for row in cases:
        result.setdefault(row["split"], []).append(traced[id(row)])
    return result


def generate(raw, folder):
    capture = load(ROOT / "capture.json")
    if sha(ROOT / "fit.json") != capture["hash"]:
        raise ValueError("changed fit")
    rows, (bank, batches) = fit.load_bank(raw)
    if batches != capture["batches"] or len(bank) != capture["rows"]:
        raise ValueError("changed capture")
    for split, records in packets(rows, bank, load(ROOT / "fit.json")).items():
        save(folder / f"vectors-{split}.json", records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    generate(args.raw, args.output)
