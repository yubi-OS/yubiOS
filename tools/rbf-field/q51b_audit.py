"""Only run after the entire two-panel prediction ledger has been sealed."""

import sys
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q48_model import load
from q51_audit import aggregate, paired, report
from q51_cross import decomposition
from q51_paid import evaluate
from q51_recount import count
from q51_return import check, prepare
from q51b_data import SPLIT, N, block
from q51b_model import OLD, D


def details(i, out, logs):
    _, _, _, ids, y, _, qs = block(i)
    p, _ = paired(i, block=block)
    j = p.ravel()
    target = np.array([ids.index(y[k]) for k in j])
    valid = np.asarray(out["events"])[j] == target // 2
    ok = valid.reshape(-1, 2).all(1)
    a = np.array(out["m"]["direct"])[p]
    b = np.array(out["m"]["factor"])[p]
    order, voice, subject, bias = np.array(out["axes"])[j].T
    sign = 1 - 2 * (target % 2)
    v = np.array([1 - 2 * qs[k][3] for k in j])
    actor = np.array([1 - 2 * qs[k][4] for k in j])
    pattern = (
        (order != sign * actor) * 4
        + (v * voice <= 0) * 2
        + ((subject - bias) * actor * v <= 0).astype(int)
    )
    data = {
        "byErrorBits": np.bincount(pattern[valid], minlength=8).tolist(),
        "eligible": len(j),
        "correctEvent": int(valid.sum()),
        "joint": decomposition(a, b, ok),
    }
    for name, mask in [("active", v[::2] > 0), ("passive", v[::2] < 0)]:
        data[name] = decomposition(a[mask], b[mask], ok[mask])

    def delivered(label, key):
        return {
            u
            for _, u, status, _ in logs["primary_" + label]
            if status == "yes" and out["read"][key][u] == u
        }

    base = delivered("base", "base")
    new = delivered("new", "shrink")
    data["net"] = {
        "added": len(new - base),
        "lost": len(base - new),
        "kept": len(base & new),
        "win": int(len(new) > len(base)),
        "loss": int(len(new) < len(base)),
    }
    for label in ["base", "new", "direct", "new_otherOrder"]:
        data[label] = [
            len(delivered(label, key))
            for key in ["base", "uncorrected", "sentence", "shrink"]
        ]
    return data


def run(root):
    assert digest(root / "blind.json") == digest(D / "blind.json")
    seal = load(root / "blind.json")
    model = load(D / "model.json")
    assert model["receiverFit"] == digest(OLD / "model.json")
    for name, h in seal["hashes"].items():
        assert digest(D / name) == h
    reports = []
    logs = []
    details_all = []
    for i in range(N):
        f = root / f"{i}.f32"
        path = root / f"{i}.blind"
        assert seal["blocks"][str(i)] == [digest(f), digest(path)]
        assert block(i)[0] == load(root / f"{i}.json")
        raw = np.fromfile(f, "<f4").reshape(266, -1)
        out = load(path)
        rec, receipts = evaluate(
            np.vstack([raw[100:242], raw[262:]]), out, i, model, block
        )
        reports.append(rec)
        logs.append(receipts)
        details_all.append(details(i, out, receipts))
    save(root / "reports.json", reports)
    save(root / "receipts.json", logs)
    save(root / "details.json", details_all)
    for tag, start, stop in [("primary", 0, SPLIT), ("replication", SPLIT, N)]:
        result = report(root, stop - start, D, block, start, load(OLD / "model.json"))
        save(root / "results.json", result)
        result["recount"] = count(root, stop - start, D, block, start)
        result["decomposition"] = aggregate(details_all[start:stop])
        result["firstBlock"] = start
        result["digests"]["details"] = digest(root / "details.json")
        (root / "contrasts.json").replace(root / (tag + "-contrasts.json"))
        save(root / (tag + ".json"), result)
    (root / "results.json").unlink()
    print("distinct re-embeddings", prepare(root, block))


def repeat(root):
    check(root, SPLIT)
    a = load(root / "retry.json")
    groups = load(root / "rendered.json")
    expected = np.stack(
        [
            np.array(
                load(root / (panel + ".json"))["recount"][
                    "deliveredByOrderClaimReceiver"
                ]
            )[[0, 1], [0, 1]]
            for panel in ["primary", "replication"]
        ]
    )
    assert len(groups) == a["vectors"]
    for i, u, arm, old, new, bought_old, bought_new in a["flips"]:
        for row, buy in enumerate([bought_old, bought_new]):
            if buy:
                expected[int(i >= SPLIT), row, int(arm == "shrink")] += int(
                    new == u
                ) - int(old == u)
    np.testing.assert_array_equal(expected, a["panelCorrect"])
    np.testing.assert_array_equal(expected.sum(0), a["correct"])


if __name__ == "__main__":
    (repeat if "repeat" in sys.argv else run)(Path(sys.argv[1]))
