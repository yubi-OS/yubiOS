"""Post-lock Q60 comparison at equal panel supervision.

Hold out the same 16-report dyads as q60_adapt. Both readers get the same
historical and fold rows. Q56 refits its role axes around the original prior
and retains its inference-time voice head. Q60 fits roles, verb and polarity.
For augmentation only, split the additional training weight evenly between
the two backgrounds, including the Q56 within-view role-pair loss.
Intervals summarize overlapping fits and are exploratory.
"""

from copy import copy
from pathlib import Path

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q55_frames import PEOPLE
from q55_freeze import digest
from q56v_acquire import verify
from q57_cache import stream
from q60_ablate import SEED, _draws, _paired, refits
from q60_acquire import read
from q60_adapt import _targets, models, splits
from q60_context import inventory
from q60_head import _training, predict
from q60_panel import ROOT
from q60_score import counts, frame
from q60_score import read as public

JOINT = ("added", "balanced_background")
ARMS = (*JOINT, "q56_added", "q56_balanced_background")


def balanced(reference, base, train_rows, train_x, alternate):
    """Q56 prior-centered weighted least squares. Pair only within a view."""
    history, x = reference
    if (
        not train_rows
        or len(train_rows) % 16
        or len(history) % 8
        or len(x) != len(history)
        or len(train_rows) != len(train_x)
        or train_x.shape != alternate.shape
    ):
        raise ValueError("unmatched training views")
    rows = history + train_rows + train_rows
    z = np.vstack((x, train_x, alternate)) - base.mean
    signs = np.array([r["voice"] for r in rows])
    phi = np.hstack((z, -0.5 * signs[:, None] * z))
    y = _targets(rows)[:, : len(PEOPLE)]
    weight = np.repeat((1.0, 0.5), (len(history), 2 * len(train_rows)))
    i = np.flatnonzero((np.arange(len(rows)) & 4) == 0)
    if not np.array_equal(y[i], -y[i + 4]) or not np.array_equal(
        signs[i], signs[i + 4]
    ):
        raise ValueError("unmatched role pair")
    delta = (phi[i] - phi[i + 4]) / 2
    ordinary = phi.T * weight
    paired = delta.T * (2 * weight[i])
    prior = base.axes.reshape(phi.shape[1], -1)
    lhs = ordinary @ phi + paired @ delta + 0.05 * np.eye(phi.shape[1])
    rhs = ordinary @ y + paired @ y[i] + 0.05 * prior
    model = copy(base)
    model.axes = np.linalg.solve(lhs, rhs).reshape(base.axes.shape)
    return model


def score(root, indices):
    """Public replay from four sequences of zero-based nine-caption indices."""
    rows, menus, _, _ = public(root)
    if indices.keys() != set(ARMS) or any(
        len(ix) != len(rows) or any(type(j) is not int or not 0 <= j < 9 for j in ix)
        for ix in indices.values()
    ):
        raise ValueError("invalid fold coverage or menu index")
    flags, hashes = {}, {}
    for name, ix in indices.items():
        captions = [m[j] for m, j in zip(menus, ix, strict=True)]
        hashes[name] = digest("\n".join(captions))
        chosen = [frame(t) for t in captions]
        flags[name] = {}
        for key, fields in (
            ("direction", ("actor", "recipient")),
            ("fact", tuple(rows[0]["gold"])),
            ("verb", ("verb",)),
            ("polarity", ("negative",)),
        ):
            flags[name][key] = np.array(
                [
                    f is not None and all(f[k] == r["gold"][k] for k in fields)
                    for r, f in zip(rows, chosen, strict=True)
                ]
            )
    draws = _draws(len(rows))
    pairs = (
        ("added", "q56_added"),
        ("balanced_background", "q56_balanced_background"),
        ("balanced_background", "added"),
        ("q56_balanced_background", "q56_added"),
    )
    return {
        "arms": {
            name: {field: counts(v) for field, v in hits.items()}
            for name, hits in flags.items()
        },
        "paired": {
            a + "__" + b: {
                field: _paired(v, flags[b][field], draws)
                for field, v in flags[a].items()
            }
            for a, b in pairs
        },
        "seed": SEED,
        "draws": len(draws),
        "choice_sha256": hashes,
    }


def report(refs, weights, folder):
    """Run after q60_adapt on the same private cache, checking Q60 parity."""
    folder = Path(folder)
    rows = load(folder / "panel.json")
    n = len(rows)
    root = ROOT if n == 512 else ROOT / "replica"
    for name in ("panel.json", "menu.json"):
        if sha(folder / name) != sha(root / name):
            raise ValueError("changed public " + name)
    mapping, texts, metadata = inventory(folder)
    src, groups, bank, receipts = read(folder)
    toggles, background = stream(folder, "background")
    adapt = load(folder / "adapt.json")
    if (
        metadata != load(root / "background-lock.json")
        or texts != list(toggles)
        or set(mapping) != set(src)
        or bank.keys() & toggles.keys()
        or receipts != load(folder / "return-lock.json")["batches"]
        or background != adapt["background_batches"]
    ):
        raise ValueError("input drift")
    base = verify(Path(weights))
    reference = _training(refs)
    history, x0 = reference
    if {r["group"] for r in history} & {r["group"] for r in rows}:
        raise ValueError("historical dyad seen")
    inputs = [r["text"] for r in rows]
    x = unit(np.stack([src[t] for t in inputs]))
    indices = {name: [None] * n for name in ARMS}
    for train, test in splits(rows):
        labels = [rows[i] for i in train]
        tx = x[train]
        alt = unit(np.stack([toggles[mapping[inputs[i]]] for i in train]))
        prior = refits(history + labels, np.vstack((x0, tx)), base)["adapted"]
        augmented = balanced(reference, base, labels, tx, alt)
        joint = models(reference, base, labels, tx, alt)
        for i in test:
            t = inputs[i]
            proposal = groups[digest(t)]
            options = proposal["options"]
            if len(options) != 9 or indices["added"][i] is not None:
                raise ValueError("menu or fold drift")
            keys = np.stack([bank[o["text"]] for o in options])
            for name, model in zip(JOINT, (prior, augmented), strict=True):
                j = model.select(src[t], proposal, keys)["index"]
                indices["q56_" + name][i] = int(j)
                indices[name][i] = predict(joint[name], src[t], proposal, keys)
    out = score(root, indices)
    for name in JOINT:
        for field in ("arms", "choice_sha256"):
            if out[field][name] != adapt[field][name]:
                raise ValueError("Q60 adaptation drift " + name)
    return {
        "rows": n,
        "history": len(history),
        "folds": 8,
        "added_per_training_fold": 7 * n // 8,
        "adapt_sha256": sha(folder / "adapt.json"),
        "menu_sha256": sha(folder / "menu.json"),
        "indices": indices,
        **out,
    }
