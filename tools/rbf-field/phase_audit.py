"""Public scoring of the frozen ledger. --work additionally refits from pinned inputs."""

import argparse
import json
from pathlib import Path
import tempfile
import numpy as np
from scipy.special import softmax
from fact_checks import triple_status
from group_audit import cluster
from group_bank import TEST, prompts
from group_transfer import CASES, EVENTS
from group_attention import decode
from group_replay import compare
from phase_freeze import BASE, MODES, ROOT, OLD, run


def get(d, key):
    return json.loads((d / (key + ".json")).read_text())


def answers(cases, events):
    lookup = {s: i // 2 for i, s in enumerate(prompts(cases, ["{}."]))}
    return np.tile([lookup[s] for s in prompts(events, ["{}."])], 2)


def directed(cases, i):
    return cases[i // 2][:: 1 - 2 * (i % 2)] if i >= 0 else ("", "", "")


def score(cases, y, row):
    ids, v, after, fallback = (
        np.array(row[k]) for k in ("ids", "voice", "after", "fallback")
    )
    for a in (ids, after, fallback):
        assert a.shape == y.shape and a.dtype.kind == "i"
        assert ((a >= -1) & (a < 2 * len(cases))).all()
    assert v.shape == y.shape and np.isin(v, [0, 1]).all()
    assert np.all((fallback < 0) | (fallback // 2 != ids // 2))
    assert np.all((ids >= 0) | (after < 0))
    ok = ids == y
    back = after == y
    given = [directed(cases, i) for i in y]
    offered = [directed(cases, i) for i in ids]
    pair = sum(
        {a, b} == {x, z} for (a, _, b), (x, _, z) in zip(given, offered, strict=True)
    )
    verb = sum(a[1] == b[1] for a, b in zip(given, offered, strict=True))
    # No bank-dependent score normalization before softmax. Removing an
    # unselected event cannot change the argmax of a unique winner.
    absent = np.where(ids // 2 == y // 2, fallback, ids)
    assert np.all(absent // 2 != y // 2)
    tied_offers = sum(
        y[int(i)] // 2 in choices for i, choices in row.get("tieOffers", {}).items()
    )
    cube = ok.reshape(2, 12, 2, 2)
    return dict(
        correct=int(ok.sum()),
        covered=int((ids >= 0).sum()),
        pair=pair,
        verb=verb,
        reverse=int(((y ^ 1) == ids).sum()),
        bothOrders=int(cube.all(2).sum()),
        bothVoices=int(cube.all(3).sum()),
        byVoice=cube.sum((0, 1, 2)).tolist(),
        agree=int(((ids[::2] == ids[1::2]) & (ids[::2] >= 0)).sum()),
        frames=cube.sum((1, 2, 3)).tolist(),
        allEight=int(cube.all((0, 2, 3)).sum()),
        after=int(back.sum()),
        lost=int((ok & ~back).sum()),
        fixed=int((~ok & back).sum()),
        changed=int((after != ids).sum()),
        missingOffered=int((absent >= 0).sum() + tied_offers),
    )


def audit(d):
    report = {}
    for name, cases, events in [("short", TEST, TEST), ("full", CASES, EVENTS)]:
        y = answers(cases, events)
        ledger = get(d, name)
        assert set(ledger) == set((*BASE, *MODES))
        scores = np.array(get(d, name + "-scores"))
        assert scores.shape == (len(y), 2 * len(cases)) and np.isfinite(scores).all()
        ids, voice, mass = decode(
            np.repeat(scores, 2, axis=1).reshape(len(y), -1, 4), "phase"
        )
        row = ledger["phase"]
        np.testing.assert_array_equal(ids, row["ids"])
        np.testing.assert_array_equal(voice, row["voice"])
        np.testing.assert_allclose(mass, row["mass"], atol=2e-9)
        masked = scores.reshape(len(y), -1, 2).copy()
        masked[np.arange(len(y)), np.maximum(ids, 0) // 2] = -np.inf
        alt = decode(np.repeat(masked, 2, axis=-1), "phase")[0]
        np.testing.assert_array_equal(alt, row["fallback"])
        texts = prompts(cases, ["The record states that {}."])
        assert row["texts"] == [texts[2 * i] if i >= 0 else None for i in ids]
        metrics = {k: score(cases, y, u) for k, u in ledger.items()}
        assert metrics["power"]["covered"] == 0
        # Only the score step uses the prior outcomes.
        previous = get(OLD, "ledger" if name == "short" else "transfer")
        for k in BASE:
            ref = (
                previous[k]["eventRole"]
                if name == "short"
                else previous["methods"][k]["ids"]
            )
            assert ref == ledger[k]["ids"]
        comparisons = {}
        for k, u in ledger.items():
            delta = (ids == y).astype(int) - (np.array(u["ids"]) == y)
            comparisons[k] = {
                key: val for key, val in cluster(delta).items() if key != "pair95"
            }
        # Unconditional normalization across roles, conditional evaluation of direction.
        role = scores.reshape(len(y), -1, 2)[np.arange(len(y)), y // 2]
        role_ok = role[np.arange(len(y)), y % 2] > role[np.arange(len(y)), 1 - y % 2]
        report[name] = dict(
            metrics=metrics,
            phaseMinus=comparisons,
            roleGivenEvent=int(role_ok.sum()),
            negativeLogLikelihood=float(
                -np.log(softmax(scores, axis=1)[np.arange(len(y)), y]).mean()
            ),
        )
        if name == "short":
            lines = {**get(OLD, "generation"), **get(OLD, "cross-attention")}
            dense = {}
            for k, idx in get(d, "dense").items():
                supported = sum(
                    triple_status(s, *directed(cases, i)) == "supported"
                    for s, i in zip(lines[k], y, strict=True)
                )
                dense[k] = dict(
                    text=supported,
                    reread=int((np.array(idx) == y).sum()),
                    coverage=int((np.array(idx) >= 0).sum()),
                )
            report["dense"] = dense
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=Path)
    p.add_argument("--dir", type=Path, default=ROOT)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("audit needs Python assertions")
    d = args.dir
    if args.work:
        with tempfile.TemporaryDirectory() as tmp:
            run(args.work, Path(tmp))
            for path in Path(tmp).glob("*.json"):
                compare(get(d, path.stem), get(Path(tmp), path.stem), path.stem)
    out = audit(d)
    if args.write:
        (d / "results.json").write_text(
            json.dumps(out, indent=2, allow_nan=False) + "\n"
        )
    else:
        compare(get(d, "results"), out, "scores")
    print("Verified both panels and four dense-output paths")
