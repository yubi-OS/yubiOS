"""Q66c risk-weighted count choice. Fit on Q65e/Q66b only. No date or group at use."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_frames import VALUES
from q55_freeze import digest
from q55b_generate import Generator
from q65c_calibrate import _batches
from q66_switch import matrix
from q66_switch_run import head, probabilities
from q66b_quantity import Dated
from q66c_keys import replace, sealed
from q66c_panel import ROOT, B

FEATURES = (
    "old_top",
    "old_margin",
    "old_advantage",
    "plain_top",
    "plain_margin",
    "plain_advantage",
    "paired_advantage",
    "paired_agrees",
    "day_peak",
    "day_old",
    "day_candidate",
    "old_day_difference",
)
COST = 2.0


def features(raw, gen, dated):
    x = unit(raw)
    start = sum(map(len, VALUES[:3]))
    w = gen.revised
    old = ((x - w["mean"]) @ w["weights"] + w["offset"])[:, start : start + 10]
    h = dated.heads

    def field(k):
        return (x - h["center"]) @ h[k] + h[k.split("_")[0] + "_bias"]

    plain, paired, day = map(field, ("count_plain", "count", "day_plain"))
    a, b = old.argmax(1), plain.argmax(1)
    ix = np.arange(len(x))

    def gap(z):
        return z.max(1) - np.partition(z, -2, axis=1)[:, -2]

    z = np.column_stack(
        (
            old.max(1),
            gap(old),
            old[ix, a] - old[ix, b],
            plain.max(1),
            gap(plain),
            plain[ix, b] - plain[ix, a],
            paired[ix, b] - paired[ix, a],
            paired.argmax(1) == b,
            day.max(1),
            day[ix, a + 1],
            day[ix, b + 1],
            day[ix, a + 1] - day[ix, b + 1],
        )
    )
    return a + 2, b + 2, paired.argmax(1) + 2, z


def decide(fitted, old, alternative, z):
    p = probabilities(fitted, z)
    change = (old != alternative) & (p[:, 1] > COST * p[:, 2])
    return np.where(change, alternative, old), p


class Switch:
    """Opt-in replacement on an ordinary event menu. Generation precedes key retrieval."""

    def __init__(self, weights, path=ROOT / "gate.json"):
        from q63_predicate import AllVerbs

        meta = load(path)
        if (
            meta["features"] != list(FEATURES)
            or meta["cost"] != COST
            or meta["roles"] != sha(weights / "roles.npz")
            or meta["dated"] != sha(B / "quantity.npz")
        ):
            raise ValueError("wrong model")
        self.fitted = meta["model"]
        self.base = Generator(weights)
        self.wide = AllVerbs(self.base)
        self.dated = Dated()

    def read(self, row):
        a, b, _p, z = features(row, self.base, self.dated)
        if len(a) != 1:
            raise ValueError("one observation")
        result, prob = decide(self.fitted, a, b, z)
        return int(result[0]), prob[0].tolist() if a[0] != b[0] else None

    def propose(self, row):
        from q55b_generate import parse

        p = self.wide.propose(row)
        if p["route"] != "event":
            return p
        chosen, _ = self.read(row)
        opts = p["options"]
        changed = replace([o["text"] for o in opts], chosen)
        return {
            **p,
            "options": [
                {**o, "text": s, "frame": parse(s)}
                for o, s in zip(opts, changed, strict=True)
            ],
        }


def previous_rows(primary, undated=False):
    folder = primary
    rows = load(primary / "panel.json")
    if undated:
        folder = undated
        for r in rows:
            if r["type"] in ("request", "agenda"):
                r["text"] = (
                    r["text"]
                    .replace(" on Monday afternoon.", ".")
                    .replace(" on Saturday.", ".")
                )
    texts = sorted((r["text"] for r in rows), key=digest)
    manifest = {}
    x = _batches(folder / "vectors", "source", texts, manifest)
    if (
        manifest
        != load(B / "preservation.json")["inputs"]["undated" if undated else "primary"]
    ):
        raise ValueError("archived vectors changed")
    bank = dict(zip(texts, x, strict=True))
    keep = [r for r in rows if r["type"] in ("request", "agenda", "single")]
    return np.stack([bank[r["text"]] for r in keep]), [r["facts"][0] for r in keep]


def fit(work, weights, primary, undated, b):
    sealed(b, "trial")
    x, y = previous_rows(primary)
    xu, yu = previous_rows(primary, undated)
    if y != yu or len(y) != 1632:
        raise ValueError("preservation pairs differ")
    base = Generator(weights)
    dated = Dated()
    xb = matrix(b / "trial.f32", 3072)
    facts = [*y, *[r["fact"] for r in load(B / "trial-labels.json")]]
    folds = np.array(
        [
            int(digest(" ".join(sorted([f["actor"], f["recipient"]])))[:8], 16) % 5
            for f in facts
        ]
    )
    target = np.array([f["count"] for f in facts])
    old, alt, penalty, z = features(np.concatenate((x, xb)), base, dated)
    a, b2, c, zu = features(xu, base, dated)

    # The router can withhold a transfer even if the latent quantity was right.
    def absent(rows):
        w = base.router
        return ((unit(rows) - w["mean"]) @ w["weights"] + w["offset"]).argmax(1) != 0

    for rows, heads in (
        (np.concatenate((x, xb)), (old, alt, penalty)),
        (xu, (a, b2, c)),
    ):
        missing = absent(rows)
        for values in heads:
            values[missing] = -1
    mask = old != alt
    truth = (alt == target).astype(int) + 2 * (old == target).astype(int)

    def train(eligible):
        ix = mask & eligible
        return head(z[ix], truth[ix])

    chosen = np.zeros_like(old)
    choice_u = np.zeros_like(a)
    for j in range(5):
        params = train(folds != j)
        ii = folds == j
        jj = ii[: len(a)]
        chosen[ii] = decide(params, old[ii], alt[ii], z[ii])[0]
        choice_u[jj] = decide(params, a[jj], b2[jj], zu[jj])[0]

    def counts(t, start, proposed, other, picked):
        return {
            "rows": len(t),
            "missing_routes": int(sum(start < 0)),
            "original": int(sum(t == start)),
            "ordinary": int(sum(t == proposed)),
            "paired": int(sum(t == other)),
            "gate": int(sum(t == picked)),
            "changes": int(sum(start != picked)),
            "repairs": int(sum((t != start) & (t == picked))),
            "losses": int(sum((t == start) & (t != picked))),
        }

    changes = {}
    for tag, sl in (("primary", slice(0, len(y))), ("dated", slice(len(y), None))):
        changes[tag] = counts(*[u[sl] for u in (target, old, alt, penalty, chosen)])
    changes["undated"] = counts(target[: len(y)], a, b2, c, choice_u)
    save(
        work / "gate.json",
        {
            "cost": COST,
            "features": FEATURES,
            "roles": sha(weights / "roles.npz"),
            "dated": sha(B / "quantity.npz"),
            "trial": sha(B / "trial-labels.json"),
            "primary": sha(primary / "panel.json"),
            "counts": Counter(map(int, truth[mask])),
            "model": train(np.ones(len(folds), bool)),
            "crossfit": changes,
        },
    )
    print(changes)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "weights", "primary", "undated", "b"):
        p.add_argument(name, type=Path)
    fit(**vars(p.parse_args()))
