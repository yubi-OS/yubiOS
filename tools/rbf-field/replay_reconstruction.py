"""Offline independent receipt check for the optional run archive. No base LM or tokenizer."""

from pathlib import Path
import sys, json
import numpy as np
from ordered_reader import record, select
from ordered_score import get, compact, replay, values, field, cards_idx
from ordered_train import digest


def check(w):
    dest = w / "ordered"
    meta = get("reconstruction/training.json")
    for k, row in meta["training"].items():
        if "checkpoint" in row:
            assert digest((dest / k).with_suffix(".pt")) == row["checkpoint"]
    banks = dict(
        additional=w / "additional",
        challenge=w / "challenge",
        draft=dest / "draft",
        initial=dest / "34245/correct0",
    )
    for j in [1, 2, 3]:
        banks["feedback" + str(j)] = dest / "34245" / ("feedback" + str(j))
    for k, p in banks.items():
        assert record(p.with_suffix(".json"), True) == meta["banks"][k]
        if p.with_suffix(".beams").exists():
            lines = json.loads(p.with_suffix(".beams").read_text())
            assert list(dict.fromkeys(s for z in lines for s in z)) == json.loads(
                p.with_suffix(".json").read_text()
            )
    for name, src in [("numbers", "trials"), ("direct", "compare")]:
        assert (
            record(w / (name + ".json"), True)
            == get("reconstruction/" + src + ".json")["bank"]
        )
    raw = json.loads((dest / "34245/correct0.beams").read_text())
    assert [(z or [""])[0] for z in raw] == get("reconstruction/first.json")
    x = field(w)
    idx, z = compact(w)
    prev = select(banks["initial"], x)
    prev = [prev[i] for i in idx]
    metrics = get("reconstruction/metrics.json")
    for j in range(4):
        if j:
            row = replay(w, dest, j)
            assert all(
                before is None or after[2] >= before[2]
                for before, after in zip(prev, row, strict=True)
            )
            prev = row
        s, v = values(prev)
        if j:
            assert s == get(f"reconstruction/returned{j}.json")
        got = metrics["feedback" + str(j) if j else "initial"]["cards"]
        sim = v[:24] @ z[:24].T
        np.testing.assert_allclose(np.diag(sim).mean(), got["cosine"], atol=1e-7)
        assert (
            int((np.diag(sim) > (sim - 10 * np.eye(24)).max(1)).sum())
            == got["sourceFirst"]
        )
    print(
        "Checkpoints, candidate receipts, rowwise monotonicity and all three selections verified"
    )


if __name__ == "__main__":
    check(Path(sys.argv[1]))
