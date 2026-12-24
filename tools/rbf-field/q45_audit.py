"""Public outcome join. Recompute from committed ledgers without encoder access."""

import argparse, tempfile
from pathlib import Path
import numpy as np
from q45_data import create, save, receipt
from q45_freeze import ROOT, REPLIES, load, answer, READERS, CUTS, ORDERS, PAIRS


def count(mask):
    return int(np.sum(mask))


def paired(x, y):
    delta = x.astype(int) - y.astype(int)
    groups = delta.reshape(2, 60, 4).sum((0, 2))
    rng = np.random.default_rng(4560)
    diffs = groups[rng.integers(60, size=(20000, 60))].sum(1) / 480
    return dict(
        gained=count(delta == 1),
        lost=count(delta == -1),
        difference=float(delta.mean()),
        interval=np.quantile(diffs, [0.025, 0.975]).tolist(),
    )


def audit(d, w):
    create(w)
    gold = load(w / "test.gold")
    bank = load(w / "test.bank")
    source = load(w / "test.source")
    offers = load(d / "offers.json")
    logs = load(d / "queue.json")
    lock = load(d / "lock.json")
    y = np.array([g["target"] for g in gold])
    state = np.array([g["state"] for g in gold])
    visible = np.isin(y // 2, bank["visible"])
    assert len(y) == 480 and np.array_equal(visible, state != "missing")
    single = state == "single"
    assert count(single) == 288
    slots = np.arange(len(y))
    plans = {k: np.array(v) for k, v in offers["plans"].items()}

    def first(k):
        return plans[k + ".top.both"][:, 0]

    agreement = first("nearest") == first("native")
    strata = {
        "active": slots % 2 == 0,
        "passive": slots % 2 == 1,
        "forward": y % 2 == 0,
        "reverse": y % 2 == 1,
        "agree": agreement,
        "disagree": ~agreement,
        **{s: state == s for s in np.unique(state)},
    }
    expected = {
        ".".join((k, p, c, o))
        for k in READERS
        for p in PAIRS
        for c in CUTS
        for o in ORDERS
        if c == "both" or (p == "learn" and o == "yield")
    }
    assert set(logs) == expected == set(lock["calibration"])
    assert all(
        a.shape == (480, 2)
        and np.isin(a // 2, bank["visible"]).all()
        and (a[:, 0] != a[:, 1]).all()
        for a in plans.values()
    )
    reach = {}
    for k in READERS:
        f = np.array(offers["complete"][k])
        a = first(k)
        prob = np.asarray(offers["prob"][k])
        assert ((prob >= 0) & (prob <= 1)).all() and (
            prob[:, 1:].sum(1) <= prob[:, 0] + 1e-6
        ).all()
        reach[k] = dict(
            complete=count(f[:, 0] == y),
            completeTop=count((f == y[:, None]).any(1)),
            completeReverse=count(f[:, 0] // 2 == y // 2),
            first=count(a == y),
            reversals=count(a == (y ^ 1)),
            people=count(a // 8 == y // 8),
            verb=count((a // 2) % 4 == (y // 2) % 4),
            presenceBrier=float(np.mean((prob[:, 0] - visible) ** 2)),
            firstBrier=float(np.mean((prob[:, 1] - (a == y)) ** 2)),
        )
        for p in PAIRS:
            choices = plans[k + "." + p + ".both"]
            assert (choices[:, 0] == a).all()
            if p == "reverse":
                assert (choices[:, 1] == (a ^ 1)).all()
            reach[k][p] = count((choices == y[:, None]).any(1))
        reach[k]["learnDifferent"] = count(plans[k + ".learn.both"][:, 1] != (a ^ 1))
    emitted = offers["sent"]
    back = offers["back"]
    assert set(back) == set(map(receipt, bank["events"]))
    assert all(k == -1 or k // 2 in bank["visible"] for k in back.values())
    canReturn = np.array([back[receipt(bank["events"][k])] == k for k in y])
    used = set()

    def score(name, budget, detail=False):
        choices = plans[name.rsplit(".", 1)[0]]
        log = logs[name][:budget]
        reply = np.full(len(y), -1)
        tries = np.zeros(len(y), int)
        text = np.full(len(y), -1)
        read = np.full(len(y), -1)
        costs = 0
        words = set()
        for entry in log:
            i, r = divmod(entry, 4)
            assert 0 <= i < len(y) and tries[i] < 2 and reply[i] in (-1, 0)
            k = choices[i, tries[i]]
            assert REPLIES[r] == answer(source[i], bank["events"][k])
            tries[i] += 1
            reply[i] = r
            if r == 1:
                used.add(str(i))
                j, s, b = emitted[str(i)]
                assert j == k and s == receipt(bank["events"][j])
                # Decode the actual affirmative surface string independently of its ID.
                assert s.startswith("Report — ") and s.endswith(".")
                text[i] = bank["events"].index(s[len("Report — ") : -1].split())
                read[i] = back[s]
                costs += b
                words.add(s)
        if budget >= len(logs[name]):
            assert np.all((tries == 2) | (reply > 0))
        sent = text >= 0
        valid = (text == y) & single
        false = sent & ~valid
        joint = valid & (read == y)
        a = choices[:, 0]
        res = dict(
            paid=len(log),
            checked=count(tries > 0),
            second=count(tries == 2),
            sent=count(sent),
            correctText=count(valid),
            joint=count(joint),
            false=count(false),
            missingClaims=count(sent & ~visible),
            abstain=count(~sent),
            reversedReturn=count(valid & (read == (y ^ 1))),
            otherReturn=count(valid & ~joint & (read != (y ^ 1))),
            recovered=count(joint & (tries == 2)),
            words=len(words),
            packetBytes=costs,
        )
        if detail:
            res.update(
                replies={
                    r: sum(v % 4 == j for v in log) for j, r in enumerate(REPLIES)
                },
                first=count(a == y),
                attainable=count((choices == y[:, None]).any(1) & single & canReturn),
                slices={
                    s: dict(
                        n=count(mask),
                        first=count(mask & (a == y)),
                        reversed=count(mask & (a == (y ^ 1))),
                        checked=count(mask & (tries > 0)),
                        paid=count(tries[mask]),
                        sent=count(mask & sent),
                        joint=count(mask & joint),
                        false=count(mask & false),
                    )
                    for s, mask in strata.items()
                },
            )
        return res, joint, valid

    result = dict(
        reach=reach,
        available=count(visible),
        eligible=count(single),
        receiverCeiling=count(single & canReturn),
        commonReversals=count(agreement & (first("native") == (y ^ 1))),
        allArms={},
        primary={},
    )
    for name in sorted(logs):
        result["allArms"][name] = {
            str(b): score(name, b)[0] for b in (0, 240, 480, 960)
        }
    simple, learned = lock["simple"], lock["learned"]
    for b in (0, 240, 480, 960):
        s, x, u = score(simple, b, True)
        l, z, v = score(learned, b, True)
        result["primary"][str(b)] = dict(
            simple=s, learned=l, joint=paired(z, x), text=paired(v, u)
        )
    assert used == set(emitted)
    primary = result["primary"]["240"]
    s, l = primary["simple"], primary["learned"]
    result["gate"] = dict(
        superior=primary["joint"]["interval"][0] > 0,
        matched=l["paid"] == s["paid"] == 240,
        noMoreFalse=all(
            l["slices"][k]["false"] <= s["slices"][k]["false"]
            for k in ("forward", "reverse")
        ),
        missingClear=all(
            r["missingClaims"] == 0
            for arm in result["allArms"].values()
            for r in arm.values()
        ),
    )
    result["pass"] = all(result["gate"].values())
    return result


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--out", type=Path, default=ROOT)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        results = audit(args.out, Path(tmp))
    path = args.out / "results.json"
    if args.write:
        save(path, results)
    else:
        assert results == load(path)
    print("Replayed", len(results["allArms"]), "arms.", results["gate"])
