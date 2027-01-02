"""Post-join controls: fixed passive wording and claim priority without survival."""

import argparse
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
from q46_audit import interval, report
from q46_model import MODES, OUT, load, restore, acquire
from q46_data import manifests
from q45_freeze import answer


def run(out):
    plans = load(out / "predictions.json")
    logs = load(out / "paid.json")
    table = load(out / "back.json")
    counts = defaultdict(Counter)
    masks = defaultdict(list)
    request = {}
    for ix, data in plans.items():
        p = restore(data)
        ids = p["ids"]
        text, b, g, s = manifests(int(ix))
        truth = np.array([r["target"] for r in g])
        single = np.array([r["state"] == "single" for r in g])
        positions = {k: i for i, k in enumerate(ids)}
        prob = p["forecast"]
        factor = np.array(
            [[prob[positions[t], :, 3].max() for t in row] for row in p["choices"]]
        )
        assert (factor > 0).all()

        def ask(i, t):
            return answer(s[i], b["events"][t])

        unscaled = acquire(p["choices"], p["scaled"] / factor, ask, 48)
        request[ix] = unscaled
        for method, steps in [
            ("fixed", logs[ix]["logs"]["fixed"][:48]),
            ("claim", unscaled),
            ("scaled", logs[ix]["logs"]["scaled"][:48]),
        ]:
            assert len(steps) == 48
            ok = [(i, t) for i, t, r in steps if r == "yes"]
            assert all(single[i] and t == truth[i] for i, t in ok)
            for reader, values in table[ix]["readers"].items():
                for mode in (*MODES, "passive"):
                    name = f"{method}-{reader}-{mode}"
                    hit = np.zeros(len(g), bool)
                    length = 0
                    for i, t in ok:
                        f = (
                            1
                            if mode == "passive"
                            else int(prob[positions[t], :, MODES.index(mode)].argmax())
                        )
                        hit[i] = values[2 * t + f] == t
                        length += len(text["returns"][2 * t + f].encode())
                    masks[name].append(hit)
                    counts[name].update(
                        verified=len(ok), delivered=int(hit.sum()), textBytes=length
                    )
    masks = {k: np.stack(v) for k, v in masks.items()}
    ref = load(out / "results.json")
    for order in ("fixed", "scaled"):
        for reader in ("cal", "mean"):
            for mode, voice in [("constant", "active"), ("full", "selected")]:
                assert (
                    counts[f"{order}-{reader}-{mode}"]["delivered"]
                    == ref["arms"][f"{order}-48-{reader}-{voice}"]["delivered"]
                )
    return dict(
        counts=counts,
        claimSteps=request,
        selectedMinusPassive=interval(
            masks["fixed-cal-full"], masks["fixed-cal-passive"]
        ),
        survivalMinusClaim=interval(masks["scaled-cal-full"], masks["claim-cal-full"]),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    report(a.out, "controls", run(a.out), a.write)
