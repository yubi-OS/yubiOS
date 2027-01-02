"""Post-score observation only. No training, re-ranking or reader update."""

import argparse
from collections import Counter

import numpy as np
from isolation_panel import ROOT, read, write
from isolation_reader import render, unit
from isolation_run import canonical, committed, observations
from ssm_partitions import HELD_OUT, require

D = ROOT / "cloud"


def texts():
    trace = read(ROOT / "choices.json")
    result = []
    for q, t in zip(observations(), trace, strict=True):
        f = t["direct"]["choice"]
        require(t["caption"] == render(q["text"], f), "render drift")
        other = {**f, "actor": f["recipient"], "recipient": f["actor"]}
        require(
            other in [o["fact"] for o in t["direct"]["options"]], "unoffered reversal"
        )
        result.extend([t["caption"], render(q["text"], other)])
    return result


def bank(stem, n):
    x = np.fromfile(D / (stem + ".f32"), dtype="<f4").reshape(n, 1024)
    require(
        np.isfinite(x).all() and (np.linalg.norm(x, axis=1) > 0).all(),
        "bad archived vector",
    )
    return unit(x.astype(float))


def audit():
    m, g, _l = committed()
    trace = read(ROOT / "choices.json")
    rows = observations()
    require(texts() == read(D / "returns.json"), "paired caption order drift")
    x = bank("queries", len(rows))
    k = bank("returns", len(rows) * 2)
    reports = []
    by = {}
    for i, (q, t) in enumerate(zip(rows, trace, strict=True)):
        s = next(s for s in HELD_OUT if q["id"] in {r["id"] for r in m[s]})
        f = g[q["id"]]
        a = t["direct"]
        sender_first = a["options"][0]["fact"]["actor"] == f["actor"]
        cos = k[2 * i : 2 * i + 2] @ x[i]
        delivered = canonical(t["return"]["choice"])
        delta = float(cos[0] - cos[1])
        ridge = float(a["ridge"][0])
        mass = float(a["occupancy"][2] + a["occupancy"][3])
        signed = 2 * mass - 1
        require(abs(signed - a["margin"][0]) < 1e-10, "occupancy drift")
        # Count the signs already logged by the frozen fit. Never change a selection.
        record = {
            "id": q["id"],
            "ridge": ridge,
            "occupancy": signed,
            "first_sender_mass": mass,
            "cosines": cos.tolist(),
            "selected_minus_reverse": delta,
            "target_minus_reverse": delta
            if a["choice"]["actor"] == f["actor"]
            else -delta,
            "delivered_correct": delivered == f,
        }
        reports.append(record)
        c = by.setdefault(s, Counter())
        c.update(
            rows=1,
            ridge_sign=int((ridge > 0) == sender_first),
            occupancy_sign=int((signed > 0) == sender_first),
            sign_disagreement=int((ridge > 0) != (signed > 0)),
            cloud_target_preferred=int(record["target_minus_reverse"] > 0),
            cloud_ties=int(delta == 0),
        )
    return {
        "post_score": True,
        "used_for_decision": False,
        "by_split": by,
        "rows": reports,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["request", "record", "check"])
    action = p.parse_args().action
    if action == "request":
        require(not (D / "returns.json").exists(), "request exists")
        write(D / "returns.json", texts())
    else:
        result = audit()
        if action == "record":
            require(not (ROOT / "audit.json").exists(), "audit exists")
            write(ROOT / "audit.json", result)
        else:
            from isolation_run import compare

            compare(result, read(ROOT / "audit.json"))
        print(result["by_split"])
