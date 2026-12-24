"""Offline arithmetic and provenance checks for the reconstruction study."""

import json, hashlib, sys
from pathlib import Path
import numpy as np
from fact_checks import controls, score
from integration_data import get, c
from ordered_score import cards_idx
from bridge_panel import f1
from ordered_reader import output


def audit():
    path = c.ROOT / "reconstruction"
    metrics = get("reconstruction/metrics.json")
    assert metrics["controls"] == controls()
    rows, _, ref, te = c.bank()
    cards = get("grounded/cards.json")

    def verify(lines, arm):
        assert len(lines) == len(te)
        assert metrics[arm]["cards"]["support"] == score(
            cards, [lines[j] for j in cards_idx()]
        )
        a = [f1(rows[i]["text"], v) for i, v in zip(te, lines, strict=True)]
        np.testing.assert_allclose(np.mean(a), metrics[arm]["field"]["f1"])
        return np.array(a)

    original = verify(get("conditioning/E.json")["direct"]["field"], "Q39E")
    assert len(original) == 254
    meta = get("reconstruction/training.json")
    if "external.json" in meta["training"]:
        ext = meta["training"]["external.json"]
        assert ext["n"] == ext["examples"] == 50000 and ext["tokens"] > 50000
    for name, v in meta["training"].items():
        if name.endswith("correct.json") or name.endswith("adapt.json"):
            assert v["examples"] == 1252 and v["maxLength"] > 40
    if "34245/correct0" in metrics:
        new = verify(get("reconstruction/first.json")[:254], "34245/correct0")
        for k in [1, 2, 3]:
            if "feedback" + str(k) in metrics:
                lines = get(f"reconstruction/returned{k}.json")
                assert len(lines) == 84
                assert (
                    score(cards, lines[:24])
                    == metrics["feedback" + str(k)]["cards"]["support"]
                )
        diff = new - original
        interval = np.quantile(
            np.random.default_rng(342).choice(diff, (10000, len(te))).mean(1),
            [0.025, 0.975],
        )
        print("field F1 delta", diff.mean(), "interval", interval)
    for panel in get("reconstruction/penalty.json").values():
        for item in panel.values():
            assert (
                item["correct"]
                == panel["baseline"]["correct"] + item["repaired"] - item["lost"]
            )
    ctr = get("reconstruction/window.json")
    assert len(ctr["decoder"]["rows"]) == 16
    for v in ctr["tokenModel"]["spectra"].values():
        assert len(v) == 6 and all(0 <= s["leak"] <= 1 for s in v)
    print("Reconstruction control and classification checks passed")


if __name__ == "__main__":
    audit()
