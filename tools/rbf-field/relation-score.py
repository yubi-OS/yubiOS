"""Q41 outcome join. This file is never imported by training or prediction."""

from collections import defaultdict
import importlib
import sys

import numpy as np

import relations as r
from relations import data

run = importlib.import_module("relation-run")
DATA = data.DATA
SEED = 34241


def interval(values):
    values = np.asarray(values, dtype=float)
    draws = np.random.default_rng(SEED).integers(
        0, len(values), size=(9999, len(values))
    )
    return [float(x) for x in np.quantile(values[draws].mean(1), [0.025, 0.975])]


def opening(panel, locked):
    if panel == "transfer":
        transfer = importlib.import_module("relation-transfer")
        cases = transfer.rows()
        texts, _, _, _ = transfer.inputs()
        assert (
            transfer.texts()["transfer"]
            == data.read(DATA / "transfer-receipt.json")["texts"]
        )
    else:
        cases = data.rows(panel)
        texts, x, names, anchors = r.inputs(panel)
    groups = defaultdict(list)
    blocks = defaultdict(list)
    verbs = np.array([r.VERBS.index(v) for _, _, v, _ in cases])
    first = []
    for i, ((text, a, v, b), row, t) in enumerate(
        zip(cases, locked, texts, strict=True)
    ):
        assert t == text and data.digest(text.encode()) == row["source_sha256"]
        assert (
            row["arms"]["adaptive"]
            == row["arms"]["combined" if row["ask"] else "pooled"]
        )
        pattern = r.probes(text, (a, b))[0]
        groups[pattern, tuple(sorted([a, b]))].append(i)
        blocks[pattern].append(i)
        first.append(pattern.index(data.MARKERS[0]) < pattern.index(data.MARKERS[1]))
    assert all(len(z) == 2 for z in groups.values())
    assert sum(first) == len(cases) // 2
    first = np.array(first)
    arms = {}
    wins = {}
    for key in locked[0]["arms"]:
        pred = [rec["arms"][key] for rec in locked]
        ab = sum(p is None for p in pred)
        ids = []
        actors = []
        actions = []
        exact = []
        signs = []
        for p, (_, a, v, b) in zip(pred, cases, strict=True):
            ids.append(p is not None and {p[0], p[2]} == {a, b})
            actors.append(p is not None and p[0] == a)
            actions.append(p is not None and p[1] == v)
            exact.append(p == [a, v, b])
            signs.append(0 if not ids[-1] else (1 if actors[-1] else -1))
        wins[key] = np.array(exact, dtype=int)
        right = [
            int(sum(x and f == side for x, f in zip(actors, first)))
            for side in (True, False)
        ]
        swaps = sum(exact[i] and exact[j] for i, j in groups.values())
        odd = sum(
            pred[i] is not None and pred[j] == pred[i][::-1] for i, j in groups.values()
        )
        consistent = sum(
            all(signs[i] != 0 for i in z)
            and len({(signs[i], pred[i][1]) for i in z}) == 1
            for z in blocks.values()
        )
        arms[key] = dict(
            correct=sum(exact),
            identities=sum(ids),
            actor=sum(actors),
            predicate=sum(actions),
            abstain=ab,
            actor_first_second=right,
            correct_both=swaps,
            reverses=odd,
            consistent_patterns=consistent,
            by_verb={
                v: int(wins[key][verbs == i].sum()) for i, v in enumerate(r.VERBS)
            },
        )
    assert len(verbs) == len(locked)
    diff = wins["combined"] - wins["cosine"]
    ci = interval([diff[verbs == i].mean() for i in range(r.N)])
    comp = arms["combined"]
    passed = (
        ci[0] > 0
        and min(comp["actor_first_second"]) > len(first) / 4
        and comp["correct_both"]
        > max(arms[k]["correct_both"] for k in ("first", "shuffle"))
    )
    ask = np.array([z["ask"] for z in locked], bool)
    lifts = wins["combined"] - wins["pooled"]
    # Uniform subset without replacement. Linearity gives its exact expected score.
    expected = wins["pooled"].sum() + ask.sum() * lifts.mean()
    policy = {}
    for k, m in [
        ("never", np.zeros_like(ask)),
        ("adaptive", ask),
        ("always", np.ones_like(ask)),
    ]:
        gained = int(sum(m & (lifts > 0)))
        lost = int(sum(m & (lifts < 0)))
        n = int(sum(m))
        correct = int(wins["pooled"].sum()) + gained - lost
        policy[k] = dict(
            correct=correct,
            requests=n,
            marker_encodings=2 * n,
            repairs=gained,
            harms=lost,
            utility=correct - n * r.COST,
        )
    assert policy["adaptive"]["correct"] == arms["adaptive"]["correct"]
    policy["random_same_count"] = dict(
        expected=float(expected), utility=float(expected - ask.sum() * r.COST)
    )
    result = dict(
        n=len(cases),
        pairs=len(groups),
        patterns=len(blocks),
        arms=arms,
        predicate_only=sum(
            rec["verb"] == v for rec, (_, _, v, _) in zip(locked, cases, strict=True)
        ),
        delta=float(diff.mean()),
        interval=ci,
        primary_pass=bool(passed) if panel == "test" else None,
        gains=int(sum(diff > 0)),
        losses=int(sum(diff < 0)),
        policy=policy,
    )
    agreed = np.array(
        [
            z["arms"]["marker"] is not None
            and z["arms"]["marker"] == z["arms"]["combined"]
            for z in locked
        ]
    )
    result["source_agreement"] = dict(
        retained=int(agreed.sum()),
        errors=int(sum(agreed & (wins["combined"] == 0))),
        defer=int((~agreed).sum()),
    )
    if panel == "q40":
        sim = x @ anchors.T
        pred = [
            r.best(row[2 * v : 2 * v + 2]) for row, v in zip(sim, verbs, strict=True)
        ]
        ok = [j == i % 2 for i, j in enumerate(pred)]
        result["known_verb_cosine"] = dict(
            correct=sum(ok), swaps=sum(i and j for i, j in zip(ok[::2], ok[1::2]))
        )
        assert (
            pred == data.read(data.HIST / "reversal-results.json")["bge"]["selection"]
        )
    return result


def compare(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for k in a:
            compare(a[k], b[k])
    elif isinstance(a, list):
        for u, v in zip(a, b, strict=True):
            compare(u, v)
    elif isinstance(a, float):
        assert np.isclose(a, b, atol=1e-7, rtol=1e-7), (a, b)
    else:
        assert a == b, (a, b)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode not in ("write", "check", "replay"):
        raise SystemExit("use write, check or replay")
    locked = data.read(DATA / "predictions.json")
    if mode == "replay":
        model = r.Reader()
        for panel, rows in locked.items():
            compare(run.freeze(model, panel), rows)
    locked["transfer"] = data.read(DATA / "transfer-predictions.json")
    if mode == "replay":
        compare(
            importlib.import_module("relation-transfer").predict(), locked["transfer"]
        )
    result = {panel: opening(panel, rows) for panel, rows in locked.items()}
    if mode == "write":
        data.save(DATA / "results.json", result)
    else:
        compare(result, data.read(DATA / "results.json"))
    print("Q41", mode, "OK")
