"""Post-study sender ablation. Hold out a study and omit every training copy
of the proposed participant pair. Results cannot change a registered outcome.
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import ssm_weights
from q53_data import load, save
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q56_select import ANCHOR, WEIGHT
from q65_reader import FIELD_GAIN, VERBS
from q65_recount import _paired
from q65_run import D_TRIALS, DEFAULT, Q65D
from q65c_reader import _margins, predicates, role_field
from q65d_dual_reader import Reader
from q65d_guard_audit import inputs

GROUPS = ("request", "agenda", "request_clean", "agenda_clean", "single")
METHODS = ("dual", "stock_sender", "learned")


def contrasts(model, x, frames, keys):
    """Features are odd under changing the reference sender. No source or labels."""
    x, keys = unit(x)[0], unit(keys)
    z = x - model.center
    cos = keys @ x
    prior, fields = model._read(x)
    low = fields[40:].sum() < 0.5
    center = np.mean([role_field(*model._read(keys[j]), low) for j in (0, 5)], axis=0)
    m = _margins(
        role_field(prior, fields, low) - center * (0.5 if low else 0.25), frames
    )
    residual = z @ model.pair["delta"] + model.pair["bias"]
    order = np.clip(fields[39] + residual[6], -1, 1)
    direct, mention = [_margins(z @ w, frames)[0] for w in model.pair["roles"]]
    f = 0.25 if low else 0.5
    v = (1 - f) * predicates(fields, z @ model.specialist, low, len(frames)) + f * (
        fields[32:38] + residual[:6]
    )
    sign = (2 * float(x @ model.axis + model.bias) + fields[38]) / 3
    logits = (
        cos
        + FIELD_GAIN[0] * m
        + FIELD_GAIN[1] * np.array([v[VERBS.index(a["verb"])] for a in frames])
        + FIELD_GAIN[2] * sign * np.array([1 if a["negative"] else -1 for a in frames])
    )
    same = np.array([a["actor"] == frames[0]["actor"] for a in frames])

    def diff(y):
        return y[same].max() - y[~same].max()

    phi = [m[0], direct, mention * order, diff(cos), diff(logits)]
    for reader in (model, model.refit):
        _, main, cross = reader.evidence(x)
        roles = _margins(main + cross, frames)
        phi.extend(
            [
                _margins(main, frames)[0],
                _margins(cross, frames)[0],
                diff(cos + WEIGHT / 2 * roles),
            ]
        )
    return (
        np.array(phi + list(np.array(phi) * float(low))),
        logits,
        same,
        cos.max() >= ANCHOR,
    )


def restrict(logits, same, positive):
    return int(np.argmax(np.where(same == positive, logits, -np.inf)))


def prepare(kit, trial, model):
    rows, src, menus, captions, keys, picks = inputs(kit, trial)
    for r in rows:
        g = r["type"]
        if g not in ("request", "agenda", "single"):
            continue
        if r.get("view") == "clean":
            g += "_clean"
        key = digest(r["text"])
        gold = r["facts"][0]
        for n in (9, 29):
            ids = menus[key][:n]
            if not ids:
                yield g, r.get("block"), gold, n, None
                continue
            frames = [parse(captions[j]) for j in ids]
            x = src[r["text"]]
            data = keys[ids]
            policy = model.select(
                x,
                {
                    "route": "event",
                    "options": [
                        {"frame": item, "text": captions[j]}
                        for item, j in zip(frames, ids, strict=True)
                    ],
                },
                data,
            )
            sealed = dict(zip(trial.arms, picks[key], strict=True))
            if (
                trial == D_TRIALS[-1]
                and policy["index"] != sealed["nine" if n == 9 else "q65d"]
            ):
                raise ValueError("dual prediction mismatch")
            dyad = lambda a: tuple(sorted([a["actor"], a["recipient"]]))
            pair = dyad(frames[0])
            if any(dyad(a) != pair for a in frames):
                raise ValueError("multiple dyads on one menu")
            phi, logits, same, anchor = contrasts(model, x, frames, data)
            target = (
                (1 if frames[0]["actor"] == gold["actor"] else -1)
                if pair == dyad(gold)
                else 0
            )
            baselines = {
                k: frames[sealed[k]]
                for k in (("stock",) if n == 9 else ("stock", "q56", "refit"))
            }
            yield (
                g,
                r.get("block"),
                gold,
                n,
                (
                    pair,
                    phi,
                    target,
                    logits,
                    same,
                    frames,
                    anchor,
                    policy["frame"],
                    baselines,
                ),
            )


def train(data):
    """No intercept. Normalize within the training fold. Fixed unit L2 penalty."""
    x, y = zip(*data, strict=True)
    x = np.stack(x)
    scale = np.maximum(np.sqrt(np.mean(x**2, axis=0)), 1.0e-8)
    x = x / scale
    return np.linalg.solve(x.T @ x + np.eye(x.shape[1]), x.T @ np.array(y)) / scale


def holdout(datasets, held, n):
    train_rows = [
        d[:3]
        for i, all_rows in enumerate(datasets)
        if i != held
        for g, _, _, width, d in all_rows
        if width == n and g != "single" and d and d[2]
    ]
    models = {}
    results = {g: [] for g in GROUPS}
    for g, b, gold, width, d in datasets[held]:
        if width != n:
            continue
        if not d:
            results[g].append((b, gold, {}))
            continue
        pair, phi, _, scores, same, frames, anchor, base, refs = d
        if pair not in models:
            models[pair] = train([(x, y) for p, x, y in train_rows if p != pair])

        def choose(
            positive, base=base, anchor=anchor, frames=frames, scores=scores, same=same
        ):
            return base if anchor else frames[restrict(scores, same, positive)]

        out = {
            **refs,
            "dual": base,
            "stock_sender": choose(refs["stock"]["actor"] == frames[0]["actor"]),
            "learned": choose(phi @ models[pair] >= 0),
        }
        results[g].append((b, gold, out))
    return {g: summarize(g, rs, n) for g, rs in results.items()}


def summarize(group, rs, n):
    def hit(a, gold, k):
        f = a.get(k)
        if group.endswith("_clean"):
            return int(f == gold)
        return int(
            f is not None and all(f[s] == gold[s] for s in ("actor", "recipient"))
        )

    if len(rs) != (
        96 if group == "single" else 256 if group.endswith("_clean") else 512
    ):
        raise ValueError("wrong group size")
    output = {}
    for k in METHODS:
        result = {"exact": sum(o.get(k) == g for b, g, o in rs)}
        if group != "single":
            result["metric_hits"] = sum(hit(o, g, k) for b, g, o in rs)
            result["lower"] = {
                c: _paired(
                    [(b, hit(o, g, c), hit(o, g, k)) for b, g, o in rs], len(rs) // 16
                )["interval"][0]
                for c in (("stock",) if n == 9 else ("stock", "q56", "refit"))
            }
        output[k] = result
    return output


def run(kits):
    with TemporaryDirectory() as tmp:
        w = Path(tmp) / "weights"
        ssm_weights.install(w, replay=True)
        model = Reader(w, DEFAULT.root / "q65.npz")
        panels = [
            list(prepare(p, t, model)) for p, t in zip(kits, D_TRIALS, strict=True)
        ]
    out = {
        ("primary" if t == Q65D else t.root.name): {
            str(n): holdout(panels, i, n) for n in (9, 29)
        }
        for i, t in enumerate(D_TRIALS)
    }
    for m in METHODS:
        lower = [
            v
            for tab in out.values()
            for groups in tab.values()
            for row in groups.values()
            for v in row[m].get("lower", {}).values()
        ]
        print(m, len(lower), sum(v < -0.02 for v in lower), min(lower))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run(args.private)
    if args.output:
        save(args.output, result)
    elif result != load(Q65D.root / "role-probe.json"):
        raise ValueError("probe drift")
