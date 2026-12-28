"""Read-only SSM diagnostic at PR 342 revision 95b29dc.

From the checkout, run with its CPU transfer environment:
PYTHONPATH=tools/rbf-field OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python -B tools/rbf-field/ssm_arch_history.py /path/to/unpacked/ssm-constraint-transfer-inputs
Reports aggregate counts only. No models are refit or deployed.
"""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from q53_data import load
from ssm_cross_fit import groups, load_bank
from ssm_cross_panel import ROOT, digest, keys, receipt
from ssm_cross_route import Y, unit
from ssm_pi_stages import reference_shift


def both(m):
    return (m[:, 0] >= 0) & (m[:, 1] < 0)


def ceiling(m):
    # Interval (lower, upper]. Any nonempty intersection admits the
    # smallest participating upper endpoint. Independently check by sweep.
    ok = m[:, 0] > m[:, 1]
    hi, lo = m[ok].T
    if not len(hi):
        return 0
    counts = ((lo[:, None] < hi) & (hi[:, None] >= hi)).sum(axis=0)
    # Just after each left endpoint, remove coincident right endpoints first.
    covered = best = 0
    for _, step in sorted([(v, 1) for v in lo] + [(v, -1) for v in hi]):
        covered += step
        best = max(best, covered)
    assert best == counts.max() and covered == 0
    return best


def kernel(t):
    # Tensor product of four two-state continuous-time flip kernels.
    rho = np.exp(-2 * t)
    bit = np.array([[1 + rho, 1 - rho], [1 - rho, 1 + rho]]) / 2
    op = np.kron(bit, bit)
    op = np.kron(op, op)
    np.testing.assert_allclose(op @ Y, rho * Y, atol=1e-14)
    return op


# Audit strata only. These features are not supplied to any reader.
def grammar(t, y, people):
    actor, receiver = people[y], people[1 - y]
    voice = "passive" if " by " in t else "active"
    order = "actor_first" if t.index(actor) < t.index(receiver) else "receiver_first"
    return voice + "_" + order


def original_text(reg, bank, first, refs, anchor):
    """Paired original reports with the same excluded receipt and no source mask.

    Keep one instance of each pair of texts. Use IDs and fact labels to
    align and score controlled counterfactuals only after making predictions.
    Authored lines have no matched reversals, so count them individually.
    """
    count = Counter()
    seen = set()
    paired = reg[0]["split"] != "prose"
    for start in range(0, len(reg), 2 if paired else 1):
        r = reg[start]
        for j, line in enumerate(r["lines"]):
            names = tuple(receipt(r, line, y) for y in (0, 1))
            if names == first:
                continue
            sample = [r]
            if paired:
                other = reg[start + 1]
                assert r["swap"] == 0 and other["swap"] == 1
                assert (
                    tuple(receipt(other, other["lines"][j], y) for y in (0, 1)) == names
                )
                sample.append(other)
            texts = tuple(row["lines"][j] for row in sample)
            if tuple(sorted(texts)) in seen:
                continue
            seen.add(tuple(sorted(texts)))
            assert not set(first).intersection(texts)
            x = unit(np.array([bank[t] for t in texts], float))
            d = refs.T @ Y / 8
            scores = {
                "zero": x @ d,
                "offset": x @ d - (anchor @ d).mean(),
                "chord": x @ (anchor[0] - anchor[1]),
            }
            truth = np.array([row["facts"][j][0] for row in sample])
            if paired:
                assert sorted(truth) == [0, 1]

                category = grammar(texts[0], truth[0], r["people"])
                assert category == grammar(texts[1], truth[1], r["people"])
                count[category] += 1
            count.update(units=1, decisions=len(texts))
            for k, v in scores.items():
                hit = (v < 0) == truth
                count[k + "_complete"] += int(hit.all())
                count[k + "_individual"] += int(hit.sum())
                if paired:
                    count[category + "_" + k] += int(hit.all())
                    count[category + "_" + k + "_both_wrong"] += int(not hit.any())
                    count[k + "_both_wrong"] += int(not hit.any())
                    count[k + "_ordered"] += int(v[truth == 0][0] > v[truth == 1][0])
    return count


def run(raw):
    rows, (bank, batches) = load_bank(Path(raw))
    assert len(bank) == 4840 and batches == load(ROOT / "capture.json")["batches"]
    norms = np.linalg.norm(np.array(list(bank.values()), float), axis=1)
    times = (0, 0.125, 0.5, 1, 2)
    heat_err = 0.0
    total, splits, moments, pooled = Counter(), {}, [], []
    originals = {}
    for split in ("primary", "replica", "prose"):
        out = Counter()
        originals[split] = Counter()
        for reg in groups([r for r in rows if r["split"] == split]):
            refs = unit(np.stack([bank[s] for s in keys(reg[0])]).astype(float))
            pairs = sorted(
                {
                    tuple(receipt(r, line, y) for y in (0, 1))
                    for r in reg
                    for line in r["lines"]
                },
                key=lambda p: digest("\n".join(p)),
            )
            assert len({s for p in pairs for s in p}) == 2 * len(pairs)
            q = unit(np.array([[bank[a], bank[b]] for a, b in pairs], float))
            sim = q @ refs.T
            m = sim @ Y / 8
            assert (m[:, 0] > m[:, 1]).all()
            pooled.append(m)
            shifted = reference_shift(m, pairs)
            fixed = m[1:] - m[0].mean()
            for t in times:
                mt = (sim @ kernel(t)) @ Y / 8
                heat_err = max(heat_err, np.max(abs(mt - np.exp(-2 * t) * m)))
                for a, b in [
                    (m, mt),
                    (shifted, reference_shift(mt, pairs)),
                    (fixed, mt[1:] - mt[0].mean()),
                ]:
                    assert np.array_equal(a < 0, b < 0)
            # Eight unpooled sender contrasts indexed by opening, voice, position.
            bias = (sim[:, :, Y > 0] - sim[:, :, Y < 0]).mean(axis=1)
            np.testing.assert_allclose(bias.mean(1), m.mean(1), atol=1e-14)
            moments.append(bias - bias.mean(axis=0))
            # Same one reference pair as fixed. Replace the signed direction too.
            # Comparing the two unit reference chords gives exactly the same sign.
            originals[split].update(original_text(reg, bank, pairs[0], refs, q[0]))
            a, b = q[0]
            anchored = q[1:] @ (a - b)
            u = np.linalg.norm(q[1:] - a, axis=-1)
            v = np.linalg.norm(q[1:] - b, axis=-1)
            np.testing.assert_allclose(anchored, (v - u) * (v + u) / 2, atol=1e-14)
            assert np.array_equal(anchored < 0, v < u)
            # Rotate which pair is the reference and average across every possibility.
            alt = q @ (q[:, 0] - q[:, 1]).T
            all_anchors = (alt[:, 0] >= 0) & (alt[:, 1] < 0)
            np.fill_diagonal(all_anchors, False)
            counts = all_anchors.sum(axis=0)
            theta = m.mean(axis=1)
            all_offsets = (m[:, 1, None] < theta) & (theta <= m[:, 0, None])
            np.fill_diagonal(all_offsets, False)
            assert all_offsets[:, 0].sum() == both(fixed).sum()
            assert counts[0] == both(anchored).sum()
            out.update(
                registries=1,
                pairs=len(q),
                zero=both(m).sum(),
                twofold=both(shifted).sum(),
                one_threshold_oracle=ceiling(m),
                after_exclusion=len(fixed),
                zero_reduced=both(m[1:]).sum(),
                offset=both(fixed).sum(),
                reduced_oracle=ceiling(m[1:]),
                chord=both(anchored).sum(),
                chord_decisions=(anchored[:, 0] >= 0).sum()
                + (anchored[:, 1] < 0).sum(),
                gained=(~both(fixed) & both(anchored)).sum(),
                lost=(both(fixed) & ~both(anchored)).sum(),
                chord_both_wrong=both(-anchored).sum(),
                chord_all_refs_mean=counts.mean(),
                offset_all_refs_mean=all_offsets.sum(axis=0).mean(),
                chord_worst_per_registry=counts.min(),
                chord_best_per_registry=counts.max(),
                groups_up=int(both(anchored).sum() > both(fixed).sum()),
                groups_down=int(both(anchored).sum() < both(fixed).sum()),
            )
        splits[split] = dict(out)
        total.update(out)
    assert [
        total[k]
        for k in (
            "pairs",
            "zero",
            "twofold",
            "after_exclusion",
            "zero_reduced",
            "offset",
        )
    ] == [413, 66, 324, 384, 59, 263]
    assert total["reduced_oracle"] == 332 and total["chord"] == 350
    assert total["chord"] == total["offset"] + total["gained"] - total["lost"]
    for split in ("primary", "replica"):
        check = originals[split]
        for k in ("chord", "offset", "zero"):
            assert (
                check[k + "_individual"]
                == check["units"] + check[k + "_complete"] - check[k + "_both_wrong"]
            )
    residual = np.vstack(moments)
    gram = residual.T @ residual
    assert heat_err < 1e-13
    return {
        "originals": originals,
        "splits": splits,
        "totals": dict(total),
        "global_threshold_oracle": ceiling(np.vstack(pooled)),
        "heat_times": list(times),
        "max_heat_error": heat_err,
        "changed_decisions": 0,
        "raw_norm_range": [norms.min(), norms.max()],
        "residual_variance_ratio": gram.sum() / np.trace(gram),
    }


if __name__ == "__main__":
    assert ceiling(np.array([[1, 0], [2, 1], [1, 0], [0, 1]])) == 2
    if not __debug__:
        raise RuntimeError("Replay requires assertions enabled")
    print(json.dumps(run(sys.argv[1]), indent=2, default=lambda x: x.item()))
