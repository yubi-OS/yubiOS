"""Independent public join. Recreate prompts and records, never rerank the test."""

from collections import Counter
from pathlib import Path
import argparse
import tempfile
import numpy as np
from passive_data import N, write, block
from passive_freeze import OUT, READERS, WRAPPERS
from q45_data import digest
from q45_freeze import load, answer
from q46_audit import report

TARGET = 401 / 402
TOL = 0.01


def parse(text, wrapper):
    prefix = {"returns": "Report — ", "alternate": "The record confirms that "}[wrapper]
    if not text.startswith(prefix) or not text.endswith("."):
        raise ValueError("receipt framing")
    words = text[len(prefix) : -1].split()
    if len(words) == 3:
        return tuple(words), 0
    if len(words) == 5 and words[1] == "was" and words[3] == "by":
        return (words[4], words[2], words[0]), 1
    raise ValueError("unexpected voice")


def summarize(counts, draws):
    # Each row is one vocabulary block, not one message.
    c = np.asarray(counts, dtype=int)
    trials, a, p, g, l = c.T
    if (trials <= 0).any() or not np.array_equal(p - a, g - l):
        raise ValueError("invalid paired counts")
    total = c.sum(0)
    samples = c[draws].sum(1)

    def ci(x):
        return np.quantile(x / samples[:, 0], [0.025, 0.975])

    n, active, passive, repair, harm = total
    lo, hi = ci(samples[:, 2])
    failures = int(np.sum(trials > p))
    return dict(
        n=n,
        active=active,
        passive=passive,
        activeRate=active / n,
        passiveRate=passive / n,
        activeInterval=ci(samples[:, 1]),
        passiveInterval=[lo, hi],
        repairs=repair,
        harms=harm,
        gain=(passive - active) / n,
        gainInterval=ci(samples[:, 2] - samples[:, 1]),
        errorBlocks=failures,
        gapToOriginal=passive / n - TARGET,
        atOriginal=passive * 402 >= n * 401,
        uncertaintyCheck=(
            "sparse"
            if failures < 3
            else (
                "pass"
                if lo >= TARGET - TOL
                else "inconclusive" if hi >= TARGET - TOL else "below"
            )
        ),
    )


def compare(ids, values):
    active, passive = values[ids].T == ids[None, :]
    return [
        len(ids),
        active.sum(),
        passive.sum(),
        (passive & ~active).sum(),
        (active & ~passive).sum(),
    ]


def outcomes(ids, values):
    a = values[ids]
    return dict(
        exact=int((a == ids).sum()),
        reverse=int((a == (ids ^ 1)).sum()),
        other=int((a // 2 != ids // 2).sum()),
    )


def classify(ids, values):
    z = values[ids].reshape(-1, 2)
    t = ids.reshape(-1, 2)
    same = (z[:, 0] == z[:, 1]) & (z[:, 0] // 2 == t[:, 0] // 2)
    both = (z == t).all(1)
    swap = (z == t[:, ::-1]).all(1)
    return dict(
        both=int(both.sum()),
        swap=int(swap.sum()),
        collapse=int(same.sum()),
        other=int((~(same | both | swap)).sum()),
    )


def validate(w, ix, paid, back):
    text, bank, source, state = block(ix)
    for file in w.iterdir():
        assert digest(file) == paid["inputs"][f"{ix}/{file.name}"]
    record = paid["blocks"][str(ix)]
    visible = set(bank["visible"])
    order = np.argsort(-np.asarray(record["gap"]), kind="stable")[:48]
    log = record["paid"]
    assert [r[0] for r in log] == order.tolist()
    assert set(record["packetBytes"]) == {str(i) for i, _, r in log if r == "yes"}
    positives = []
    for i, t, r in log:
        assert t == record["first"][i] and t // 2 in visible
        assert answer(source[i], bank["events"][t]) == r
        if r == "yes":
            assert state[t // 2] == "single" and i % 48 // 2 == t
            assert 0 < record["packetBytes"][str(i)] <= 8192
            positives.append(t)
    for wrapper in WRAPPERS:
        for j, s in enumerate(text[wrapper]):
            assert parse(s, wrapper) == (tuple(bank["events"][j // 2]), j % 2)
            assert len(s.encode()) <= 128
        for name in READERS:
            arr = back["blocks"][str(ix)][wrapper][name]
            assert len(arr) == 48 and all(t // 2 in visible for t in arr)
    eligible = [t for t in range(24) if state[t // 2] == "single"]
    assert len(eligible) == 16
    return dict(
        paid=np.array(positives, int),
        unique=np.unique(positives),
        balanced=np.array(eligible),
    )


def score(out):
    paid = load(out / "paid.json")
    back = load(out / "back.json")
    assert set(paid["blocks"]) == set(back["blocks"]) == set(map(str, range(N)))
    draws = np.random.default_rng(401402).integers(N, size=(50000, N))
    groups = []
    with tempfile.TemporaryDirectory() as td:
        write(Path(td))
        for i in range(N):
            groups.append(validate(Path(td) / str(i), i, paid, back))
    replies = Counter(r for row in paid["blocks"].values() for _, _, r in row["paid"])
    results = {}
    failures = []
    for wrapper in WRAPPERS:
        results[wrapper] = {}
        for name in READERS:
            matrices = [
                np.array(back["blocks"][str(i)][wrapper][name]).reshape(24, 2)
                for i in range(N)
            ]
            summary = {}
            for population in groups[0]:
                counts = [
                    compare(g[population], z)
                    for g, z in zip(groups, matrices, strict=True)
                ]
                summary[population] = summarize(counts, draws)
                if population == "paid":
                    summary["byBlock"] = counts
            for form, voice in enumerate(["active", "passive"]):
                pairs = Counter()
                errors = Counter()
                for i, (g, z) in enumerate(zip(groups, matrices, strict=True)):
                    pairs.update(classify(g["balanced"], z[:, form]))
                    errors.update(outcomes(g["paid"], z[:, form]))
                    if wrapper == "returns" and form == 1:
                        for t in g["balanced"]:
                            if z[t, 1] != t:
                                failures.append(
                                    dict(
                                        reader=name,
                                        block=i,
                                        directed=t,
                                        repetitions=int((g["paid"] == t).sum()),
                                        observed=z[t, 1],
                                    )
                                )
                summary[voice] = dict(pairs=pairs, paid=errors)
            results[wrapper][name] = summary
    primary = results["returns"]
    original = load(OUT.parent / "survival/controls.json")
    for name in READERS:
        c = original["counts"]["fixed-" + name + "-passive"]
        assert (c["delivered"], c["verified"]) == (401, 402)
    return dict(
        inputs=N * 96,
        checks=N * 48,
        replies=replies,
        abstained=N * 96 - replies["yes"],
        unsupported=0,
        original=TARGET,
        floor=TARGET - TOL,
        bothAtOriginal=all(v["paid"]["atOriginal"] for v in primary.values()),
        bothPass=all(v["paid"]["uncertaintyCheck"] == "pass" for v in primary.values()),
        results=results,
        balancedPassiveErrors=failures,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Verification needs Python assertions enabled")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    report(args.out, "results", score(args.out), args.write)
