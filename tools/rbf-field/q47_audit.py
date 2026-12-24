"""Outcome join after the three freezes. Public counts can be replayed without vectors."""

from collections import Counter
import argparse
import numpy as np
from q45_freeze import answer, load
from q46_audit import report
from q47_data import block, N, TOTAL, OPEN
from q47_model import D, RULES, HEADS, TARGETS, outcomes
from q47_freeze import parse


def panel(i, p, paid, back, fixed):
    texts, b, source, state = block(i)
    ids = np.array(p["ids"])
    assert ids.tolist() == [2 * j + d for j in b["visible"] for d in (0, 1)]
    mask = np.array(state)[ids[::2] // 2] == "single"
    assert mask.sum() == 8
    target = ids.reshape(-1, 2)[mask]
    readers = (*HEADS, "nearest", "mean", "probe")

    def pred(name):
        return np.stack(
            [
                np.array(back[op][name])[2 * target + voice]
                for op in ("returns", "alternate")
                for voice in (1, 0)
            ],
            -1,
        )

    allpred = np.stack([pred(r) for r in readers])
    gold = target[None, :, :, None]
    hits = allpred == gold
    joint = hits[:2].all(0)
    pair = joint.all(1)
    err = ~hits[:2]
    same = (allpred[0] == allpred[1]) & err[0]
    other = allpred // 2 != gold // 2
    collapsed = allpred[:, :, 0] == allpred[:, :, 1]
    swapped = (allpred == (gold ^ 1)).all(2)
    label = np.stack(
        [
            pair,
            pair & ~pair[:, :1],
            ~pair & pair[:, :1],
            same.any(1),
            collapsed[:2].any(0),
            swapped[:2].any(0),
            other[:2].any((0, 2)),
        ],
        2,
    )
    probs = np.array(p["probs"])[mask]
    gains = np.array(p["gain"])[mask]
    np.testing.assert_allclose(gains, probs[:, :, 1] - probs[:, :, 2], atol=1.1e-7)
    rule = {r: np.full((8, 2), j) for j, r in enumerate(RULES)}
    rule["bestFixed"] = np.full((8, 2), fixed)
    rule.update(
        {
            r: np.repeat(np.array(v)[mask, None], 2, axis=1)
            for r, v in p["rules"].items()
        }
    )
    rule["q46"] = np.array(p["q46"]).reshape(-1, 2)[mask]
    ok = {
        r: np.take_along_axis(joint, j[:, :, None], axis=2)[:, :, 0]
        for r, j in rule.items()
    }
    ok.update(
        oracle=np.repeat(pair.any(1)[:, None], 2, 1), directionOracle=joint.any(2)
    )
    arms = {}
    first = np.array(p["first"])
    assert (
        sorted(p["uniform"]) == sorted(p["fixed"]) == list(range(96))
        and p["inclusion"] == 0.5
    )
    for name, a in paid.items():
        assert len(a["log"]) == 48 and [j for j, t, r in a["log"]] == p[name][:48]
        count = np.zeros((8, 2), int)
        sizes = []
        for j, t, r in a["log"]:
            assert t == first[j] and r == answer(source[j], b["events"][t])
            if r != "yes":
                assert str(j) not in a["sent"]
                continue
            event, direction = np.argwhere(target == t)[0]
            count[event, direction] += 1
            u, g, n, text = a["sent"][str(j)]
            assert t == u == j % 48 // 2 and g == rule["selected"][event, direction]
            assert parse(text, OPEN[i >= N][g // 2], g % 2 == 0) == list(b["events"][t])
            assert text == texts["returns" if g < 2 else "alternate"][2 * t + 1 - g % 2]
            assert n <= 8192
            sizes.append(
                [n, len(text.encode()), len(texts["returns"][2 * t + 1].encode())]
            )
        assert len(a["sent"]) == count.sum()
        arms[name] = dict(
            count=count, sizes=sizes, replies=Counter(row[2] for row in a["log"])
        )
    extra = {}
    if i >= N:
        for j, name in enumerate(("dash", "longer")):
            extra[name] = np.stack(
                [
                    np.array(back["extra"][r])[48 * j + 2 * target + 1] == target
                    for r in HEADS
                ]
            ).all((0, 2))
    return dict(
        arms=arms,
        ok=ok,
        ids=target,
        rule=rule,
        probs=probs,
        labels=label,
        err=err,
        other=other,
        swapped=swapped,
        collapsed=collapsed,
        hits=hits,
        same=same,
        extra=extra,
        readers=readers,
        first=np.array(
            [first == np.arange(96) % 48 // 2, first // 2 == np.arange(96) % 48 // 4]
        ).sum(1),
        examples=[b["events"][t] for t in target[:, 0]],
        ablation={m: np.array(v)[mask] for m, v in p["ablation"].items()},
    )


def summarize(rows):
    rng = np.random.default_rng(47047)
    n = len(rows)
    draws = rng.integers(0, n, (50000, n))

    def arr(k):
        return np.array([r[k] for r in rows])

    def ratio(x, y, w, denominator=None):
        # Whole-block sufficient counts. Never average unequal block ratios.
        a = ((x.astype(int) - y) * w).reshape(n, -1).sum(1)
        b = w.reshape(n, -1).sum(1) if denominator is None else np.full(n, denominator)
        den = b[draws].sum(1)
        keep = den > 0
        ci = (
            np.quantile(a[draws].sum(1)[keep] / den[keep], [0.025, 0.975])
            if keep.any()
            else None
        )
        return dict(
            gain=a.sum() / b.sum() if b.sum() else None, ci=ci, undefined=(~keep).sum()
        )

    ok = {k: np.stack([r["ok"][k] for r in rows]) for k in rows[0]["ok"]}
    pair = {k: v.all(2) for k, v in ok.items()}
    base = pair["passive"]
    sel = pair["selected"]
    choices = np.array([r["rule"]["selected"][:, 0] for r in rows])
    counts = {}
    for name, b in pair.items():
        counts[name] = dict(
            correct=b.sum(),
            repair=(b & ~base).sum(),
            harm=(~b & base).sum(),
            **ratio(b, base, np.ones_like(base, int))
        )
    gap = pair["oracle"].sum() - base.sum()
    arms = {}
    for mode in ("fixed", "uniform"):
        blocks = [r["arms"][mode] for r in rows]
        c = np.stack([b["count"] for b in blocks])
        sz = np.vstack([b["sizes"] for b in blocks])
        strata = {}
        for k, w in dict(
            paid=c, distinct=c > 0, skipped=c == 0, eligible=np.ones_like(c)
        ).items():
            strata[k] = dict(
                total=w.sum(),
                sameWrong=(arr("same")[..., 0] * w).sum(),
                joint={m: (x * w).sum() for m, x in ok.items() if m != "oracle"},
                **ratio(ok["selected"], ok["passive"], w)
            )
        delivery = ratio(ok["selected"], ok["passive"], c, 96)
        paidJoint = strata["paid"]["joint"]
        assert np.isclose(
            delivery["gain"], (paidJoint["selected"] - paidJoint["passive"]) / (96 * n)
        )
        coverage = (c > 0).sum(2)
        arms[mode] = dict(
            strata=strata,
            delivery=delivery,
            checks=48 * n,
            retries=0,
            replies=dict(sum([b["replies"] for b in blocks], Counter())),
            inputRows=96 * n,
            bytesSum=sz.sum(0),
            bytesMax=sz.max(0),
            returnBytes=4096 * c.sum(),
            silent=96 * n - c.sum(),
            unsupported=0,
            coverage={
                d: [
                    (coverage == d).sum(),
                    base[coverage == d].sum(),
                    sel[coverage == d].sum(),
                    pair["oracle"][coverage == d].sum(),
                ]
                for d in range(3)
            },
        )
    err = arr("err")
    same = arr("same")
    joint = arr("hits")[:, :2].all(1)
    wrong = same[..., 0]
    fixedWeights = np.stack([r["arms"]["fixed"]["count"] for r in rows])
    readers = {}
    for j, name in enumerate(rows[0]["readers"]):
        hit = arr("hits")[:, j]
        readers[name] = dict(
            exact=hit.sum((0, 1, 2)),
            other=arr("other")[:, j].sum((0, 1, 2)),
            collapse=arr("collapsed")[:, j].sum((0, 1)),
            swap=arr("swapped")[:, j].sum((0, 1)),
            passivePair=hit[..., 0].all(2).sum(),
            passivePaid=(hit[..., 0] * fixedWeights).sum(),
            passiveSkipped=(hit[..., 0] & (fixedWeights == 0)).sum(),
            vsNative=ratio(
                hit[..., 0], arr("hits")[:, 0, ..., 0], np.ones_like(fixedWeights)
            ),
            vsPhase=ratio(
                hit[..., 0], arr("hits")[:, 1, ..., 0], np.ones_like(fixedWeights)
            ),
            repairsShared=(hit[..., 0] & wrong).sum(),
            breaksJoint=(~hit[..., 0] & joint[..., 0]).sum(),
        )
    # Preserve block, reader error totals and the fixed distinct/skip stratum.
    both = err.all(1)[..., 0]
    known = np.stack([r["arms"]["fixed"]["count"] > 0 for r in rows])
    overlap = np.zeros(50000, int)
    for z, m in zip(err[..., 0], known):
        for subset in (m, ~m):
            a, b = z[:, subset].sum(1)
            if a and b:
                overlap += rng.hypergeometric(a, subset.sum() - a, b, len(overlap))
    # Random event-level label flips applied identically to both readers.
    swap = arr("swapped")[:, :2, :, 0].all(1)
    roleNull = rng.binomial((base | swap).sum(), 0.5, 50000)
    # Shuffle the selected labels within each eligible block.
    shuffle = np.zeros(50000, int)
    for a, b in zip(arr("labels")[..., 0], choices):
        shuffled = b[rng.random((50000, 8)).argsort(1)]
        shuffle += a[np.arange(8), shuffled].sum(1)

    def null(v, x):
        return dict(
            observed=x,
            mean=v.mean(),
            ci=np.quantile(v, [0.025, 0.975]),
            tail=(1 + (v >= x).sum()) / (len(v) + 1),
        )

    probs = arr("probs")
    labels = arr("labels")

    def cal(p, y):
        return dict(
            brier=((p - y) ** 2).mean(),
            mean=p.mean(),
            rate=y.mean(),
            bins=[
                [s.sum(), p[s].mean(), y[s].mean()]
                for s in [
                    (p >= a / 5) & (p < (a + 1) / 5 if a < 4 else p <= 1)
                    for a in range(5)
                ]
                if s.any()
            ],
        )

    calibration = {
        k: cal(probs[..., j], labels[..., j]) for j, k in enumerate(TARGETS[:7])
    }
    for m in ("geometry", "margin"):
        calibration[m] = cal(np.stack([r["ablation"][m] for r in rows]), labels[..., 0])
    failures = []
    for i, j in np.argwhere(~base):
        failures.append(
            [
                i,
                j,
                rows[i]["examples"][j],
                known[i, j],
                choices[i, j],
                labels[i, j, :, 0],
            ]
        )
    controls = {}
    for m in rows[0]["extra"]:
        b = np.stack([r["extra"][m] for r in rows])
        controls[m] = dict(
            success=b.sum(), repair=(b & ~base).sum(), harm=(~b & base).sum()
        )
    return dict(
        blocks=n,
        events=n * 8,
        firstExactEvent=arr("first").sum(0),
        counts=counts,
        gapClosed=(sel.sum() - base.sum()) / gap if gap else None,
        ruleCounts=np.bincount(choices.ravel(), minlength=4),
        arms=arms,
        readers=readers,
        shared=same.sum((0, 1, 2)),
        sharedRecoverable=(wrong & joint.any(3)).sum(),
        sharedByRule=(wrong[:, :, :, None] & joint).sum((0, 1, 2)),
        nulls=dict(
            overlap=null(overlap, both.sum()),
            role=null(roleNull, base.sum()),
            shuffle=null(shuffle, sel.sum()),
        ),
        calibration=calibration,
        controls=controls,
        baselineFailures=failures,
        accept=counts["selected"]["ci"][0] > 0
        and arms["fixed"]["delivery"]["gain"] >= 0
        and arms["fixed"]["strata"]["skipped"]["gain"] is not None
        and arms["fixed"]["strata"]["skipped"]["gain"] >= 0,
    )


def audit():
    inputs = [load(D / (k + ".json")) for k in ("predict", "paid", "back")]
    assert all(len(v) == TOTAL for v in inputs)
    fixed = np.argmax(load(D / "lock.json")["fixed"])
    panels = [panel(i, *args, fixed) for i, args in enumerate(zip(*inputs))]
    return dict(primary=summarize(panels[:N]), transfer=summarize(panels[N:]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    report(D, "results", audit(), ap.parse_args().write)
