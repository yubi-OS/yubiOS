"""Exploratory Q60 supervision controls. No parameter search or new keys.

Keep Q56's mean, original inference-time voice readout, weight and menus
fixed. Refit its role axes on the four Q60 reference panels with sum loss
+ twice the matched half-difference loss + 0.05 times squared distance to
either zero or the original axes. Both fits use training voice labels only.
Also apply the original Q60 rule to successively longer historical prefixes.
The prefixes vary template mix as well as sample size. They do not isolate
the marginal causal value of an extra training example.
"""

from copy import copy

import numpy as np
from q53_data import load, sha
from q55_frames import PEOPLE
from q55_freeze import digest
from q55b_generate import parse
from q56v_acquire import verify
from q60_acquire import read
from q60_head import _fit, _training, predict

PREFIXES = (512, 768, 1024, 1536)
SEED = 606031


def refits(rows, x, base):
    """Q56 matched role regression on the same historical rows as Q60."""
    if len(rows) != len(x) or not len(rows) or len(rows) % 8:
        raise ValueError("expected complete historical cubes")
    signs = np.array([r["voice"] for r in rows])
    if not np.isin(signs, (-1, 1)).all():
        raise ValueError("invalid voice")
    for i, r in enumerate(rows):
        g = r["gold"]
        other = rows[i ^ 4]
        if (
            r["voice"] != other["voice"]
            or r["position"] != other["position"]
            or other["gold"] != dict(g, actor=g["recipient"], recipient=g["actor"])
        ):
            raise ValueError("unmatched role pair")
    y = np.array(
        [
            [
                int(r["gold"]["actor"] == p) - int(r["gold"]["recipient"] == p)
                for p in PEOPLE
            ]
            for r in rows
        ],
        dtype=float,
    )
    if not (np.abs(y).sum(1) == 2).all():
        raise ValueError("invalid participant pair")
    z = x - base.mean
    # Historical +1 means active. Q56's h is +0.5 for passive.
    phi = np.hstack((z, -0.5 * signs[:, None] * z))
    left = np.flatnonzero((np.arange(len(rows)) & 4) == 0)
    delta = (phi[left] - phi[left + 4]) / 2
    normal = phi.T @ phi + 2 * delta.T @ delta + 0.05 * np.eye(phi.shape[1])
    rhs = phi.T @ y + 2 * delta.T @ y[left]
    prior = base.axes.reshape(phi.shape[1], len(PEOPLE))
    pair = np.linalg.solve(normal, np.hstack((rhs, rhs + 0.05 * prior)))
    result = {}
    for tag, axes in zip(("refit", "adapted"), np.hsplit(pair, 2), strict=True):
        model = copy(base)
        model.axes = axes.reshape(base.axes.shape)
        result[tag] = model
    return result


def _blind(folders, weights, folder):
    """Return generated captions, with no access to the evaluation panel."""
    lock = load(folder / "return-lock.json")
    for tag in ("selected", "model", "lists", "menu"):
        if sha(folder / (tag + ".json")) != lock[tag]:
            raise ValueError("unsealed " + tag)
    base = verify(weights)
    rows, x = _training(folders)
    variants = {"q56": base, **refits(rows, x, base)}
    joint = {f"joint_{n}": _fit(rows[:n], x[:n], base) for n in PREFIXES}
    src, groups, bank, meta = read(folder)
    if meta != lock["batches"]:
        raise ValueError("feedback drift")
    choices = load(folder / "selected.json")
    if choices.keys() != groups.keys():
        raise ValueError("missing selection")
    table = {}
    for text, row in src.items():
        k = digest(text)
        p = groups[k]
        opts = p["options"]
        vectors = np.stack([bank[o["text"]] for o in opts])
        ids = {
            tag: model.select(row, p, vectors)["index"]
            for tag, model in variants.items()
        }
        for tag, state in joint.items():
            ids[tag] = predict(state, row, p, vectors)
        ids["role_only"] = predict(joint["joint_1536"], row, p, vectors, mode="role")
        table[k] = {tag: opts[j]["text"] for tag, j in ids.items()}
        for tag, original in (
            ("q56", "q56"),
            ("joint_1536", "joint60"),
            ("role_only", "role"),
        ):
            if table[k][tag] != choices[k][original]:
                raise ValueError("inconsistent " + tag + " control")
    return table


def _draws(n):
    if n not in (256, 512):
        raise ValueError("expected the primary or replication design")
    # Eight blocks of sixteen rows per construction/background stratum.
    strata = n // 128
    raw = np.random.default_rng(SEED).integers(8, size=(20000, strata, 8))
    return (raw + 8 * np.arange(strata)[None, :, None]).reshape(20000, -1)


def _paired(a, b, draws):
    delta = a.astype(int) - b.astype(int)
    effect = delta.reshape(-1, 16).mean(1) * 100
    interval = np.quantile(effect[draws].mean(1), [0.025, 0.975])
    return {
        "change_pp": float(effect.mean()),
        "interval_pp": interval.tolist(),
        "repairs": int((delta > 0).sum()),
        "harms": int((delta < 0).sum()),
    }


def _score(rows, table):
    draws = _draws(len(rows))
    keys = [digest(r["text"]) for r in rows]
    if len(set(keys)) != len(rows) or set(keys) != table.keys():
        raise ValueError("panel coverage")
    truth = [r["gold"] for r in rows]
    values = {}
    for name in table[keys[0]]:
        obs = [parse(table[k][name]) for k in keys]

        def matches(f, g, fields):
            return f is not None and all(f[key] == g[key] for key in fields)

        values[name] = np.array(
            [
                [
                    matches(f, g, ("actor", "recipient")),
                    f == g,
                    matches(f, g, ("verb",)),
                    matches(f, g, ("negative",)),
                ]
                for f, g in zip(obs, truth, strict=True)
            ]
        )
    counts = {
        name: {
            "hits": t.sum(0).tolist(),
            "by_stratum": t.reshape(-1, 128, 4).sum(1).tolist(),
        }
        for name, t in values.items()
    }
    tests = {}
    for a, b in (
        ("refit", "q56"),
        ("adapted", "q56"),
        ("role_only", "refit"),
        ("role_only", "adapted"),
        ("joint_1536", "refit"),
        ("joint_1536", "adapted"),
        ("joint_1536", "joint_1024"),
    ):
        tests[a + "__" + b] = {
            label: _paired(values[a][:, i], values[b][:, i], draws)
            for i, label in enumerate(("direction", "fact"))
        }
    return {
        "columns": ["direction", "fact", "verb", "polarity"],
        "arms": counts,
        "paired": tests,
        "seed": SEED,
        "draws": len(draws),
        "rows": len(rows),
        "choice_sha256": {
            a: digest("\n".join(table[k][a] for k in sorted(keys))) for a in values
        },
    }


def report(folders, weights, folder):
    table = _blind(folders, weights, folder)
    if sha(folder / "panel.json") != load(folder / "audit.json")["sha256"]:
        raise ValueError("panel drift")
    return _score(load(folder / "panel.json"), table)
