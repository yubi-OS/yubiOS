"""Prospective controlled inference with exact packet readback and full denominator."""

import sys
from pathlib import Path

import numpy as np
from q53_data import HERE, load, save, sha
from q53_model import LABELS, unit
from q54_audit import compare, scorecard
from q54_data import audit, triplet
from q54_freeze import models
from ssm_pair import infer, texts, write_pair


def data():
    rs = load(HERE / "q54_transfer.json")
    assert len(rs) == 45 and [r["id"] for r in rs] == [
        f"b{i:02d}" for i in range(1, 46)
    ]
    assert (
        sha(HERE / "q54_constraints.py")
        == "24c547d57251b759e0c255c7b470fe9b083716cc575cdda95d8fc8d6b1990732"
    )
    strings = sorted({s for r in rs for p, h in triplet(r) for s in texts(p, h)})
    return rs, strings


def prepare(root):
    _, strings = data()
    for j in range(0, len(strings), 128):
        save(root / f"bound{j}.json", strings[j : j + 128])
        print(f"bound{j}")


def run(old, root):
    rs, strings = data()
    original = {
        t.casefold()
        for rows in audit().values()
        for r in rows
        for pair in triplet(r)
        for t in pair
    }
    new = {t.casefold() for r in rs for pair in triplet(r) for t in pair}
    assert len(new) == 180
    hybrid, fits = models(old, root)
    inputs = {}
    bank = {}
    for j in range(0, len(strings), 128):
        f = root / f"bound{j}.f32"
        texts_in = load(f.with_suffix(".json"))
        assert texts_in == strings[j : j + 128]
        x = np.fromfile(f, "<f4").reshape(-1, 1024)
        unit(x)
        bank.update(zip(texts_in, x, strict=True))
        inputs[f.stem] = [sha(f.with_suffix(".json")), sha(f)]
    results = []
    for r in rs:
        for i, (p, h) in enumerate(triplet(r)):
            frame = write_pair(p, h, bank)
            out = infer(frame, hybrid, fits["contrast"], True)
            assert out["passage"] == p and out["claim"] == h
            results.append(
                {
                    "id": r["id"],
                    "skill": r["skill"],
                    "y": i,
                    "base": LABELS.index(out["learned"]["prediction"]),
                    "decision": LABELS.index(out["decision"]),
                    "reason": out["constraints"],
                }
            )

    def report(rows):
        def indicator(k):
            return np.eye(3)[np.array([r[k] for r in rows])].reshape(-1, 3, 3)

        z = [r for r in rows if r["reason"]]
        pred, base = indicator("decision"), indicator("base")
        return {
            "answered_by_parser": len(z),
            "parser_right": sum(r["decision"] == r["y"] for r in z),
            "base": scorecard(base),
            "combined": scorecard(pred),
            "change": compare(pred, base, [r["skill"] for r in rows[::3]]),
        }

    summary = {"overlap": len(new & original), "inputs": inputs, "all": report(results)}
    for skill in sorted({r["skill"] for r in results}):
        summary[skill] = report([r for r in results if r["skill"] == skill])
    save(root / "transfer.json", summary)
    save(root / "traces.json", results)
    print(summary["overlap"], summary["all"])


if __name__ == "__main__":
    if len(sys.argv) == 2:
        prepare(Path(sys.argv[1]))
    else:
        run(*map(Path, sys.argv[1:]))
