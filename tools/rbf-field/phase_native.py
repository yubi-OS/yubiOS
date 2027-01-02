"""Exploratory native attribution. Freeze independently of the outcome join."""

import argparse
import tempfile
from pathlib import Path
import numpy as np
from group_attention import read, decode
from group_bank import training
from group_freeze import save
from group_audit import cluster
from group_transfer import EVENTS
from phase_reader import NativeReader
from phase_cube import controls
from phase_freeze import verify, panels, ROOT, TEST, CASES
from phase_audit import score, get, answers


def freeze(w, d):
    verify(w)
    d.mkdir(exist_ok=True, parents=True)
    train = training(w)
    fits = {
        kind + str(depth): NativeReader(train, kind, depth)
        for depth in range(3)
        for kind in ("role", "local", "anchor")
    }
    fits["reverseAnchor"] = fits["anchor2"]
    result = {}
    for name, cases, x, b, texts, returned in panels(w):
        receipt = dict(zip(texts, returned, strict=True))
        bank = b.reshape(-1, 4, 1024)
        items = {}
        for key, r in fits.items():
            mode = key if key == "reverseAnchor" else r.kind
            logits = r.logits(x, bank, mode)
            ids, v, _ = decode(logits, mode)
            if (ids < 0).any():
                raise ValueError("unexpected tie")
            logits[np.arange(len(ids)), ids // 2] = -np.inf
            fallback = decode(logits, mode)[0]
            proposals = read(r, x, bank, cases, mode)
            rows = np.stack([receipt[p["text"]] for p in proposals])
            after = decode(r.logits(rows, bank, mode), mode)[0]
            items[key] = dict(
                ids=ids.tolist(),
                voice=v.tolist(),
                after=after.tolist(),
                fallback=fallback.tolist(),
            )
        result[name] = dict(
            cube=controls(train[0].reshape(-1, 1024), x, b, returned),
            methods=items,
            voice=np.sign(fits["anchor2"].voice(x)).astype(int).tolist(),
        )
    save(d / "native.json", result)


def audit(d):
    data = get(d, "native")
    out = {}
    for name, cases, events in [("short", TEST, TEST), ("full", CASES, EVENTS)]:
        y = answers(cases, events)
        methods = data[name]["methods"]
        previous = get(d, name)
        assert methods["local2"] == previous["native"]
        labels = np.tile([1, -1], len(y) // 2)
        measures = {k: score(cases, y, row) for k, row in methods.items()}

        def paired(a, b):
            values = cluster(
                (np.array(a["ids"]) == y).astype(int) - (np.array(b["ids"]) == y)
            )
            values.pop("pair95")
            return values

        comparisons = {
            k: paired(methods["anchor2"], row)
            for k, row in {
                **methods,
                "mean": previous["mean"],
                "nearest": previous["nearest"],
            }.items()
        }
        out[name] = dict(
            voice=int((labels == data[name]["voice"]).sum()),
            metrics=measures,
            cube={k: score(cases, y, v) for k, v in data[name]["cube"].items()},
            localMinusMean=paired(methods["local2"], previous["mean"]),
            localMinusNearest=paired(methods["local2"], previous["nearest"]),
            anchorMinus=comparisons,
            localMinusRole=paired(methods["local2"], methods["role2"]),
        )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--freeze", type=Path)
    mode.add_argument("--work", type=Path)
    p.add_argument("--dir", type=Path, default=ROOT)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    if not __debug__:
        raise RuntimeError("assertions required")
    if a.work:
        with tempfile.TemporaryDirectory() as tmp:
            freeze(a.work, Path(tmp))
            assert get(Path(tmp), "native") == get(a.dir, "native")
    if a.freeze:
        freeze(a.freeze, a.dir)
    elif a.write:
        save(a.dir / "native-results.json", audit(a.dir))
    else:
        assert audit(a.dir) == get(a.dir, "native-results")
        print("Verified native controls")
