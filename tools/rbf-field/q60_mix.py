"""Exploratory Q60 composition on the matched background-balanced folds.

Use adapted Q56 for direction. Rank only that direction by Q60 field
scores. Keep each width's full reader controls on the same candidate keys.
Dyad bootstrap intervals are descriptive because training folds overlap.
"""

from pathlib import Path

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q55_freeze import digest
from q56v_acquire import verify
from q57_cache import stream
from q60_ablate import SEED, _draws, _paired
from q60_acquire import expand, read
from q60_adapt import _background_loss, _targets, splits
from q60_context import inventory
from q60_head import _training, predict
from q60_matched import balanced
from q60_panel import ROOT
from q60_score import counts, frame
from q60_score import read as public

WIDTHS = (9, 13)
ARMS = {f"{a}_{w}": w for w in WIDTHS for a in ("q56", "q60", "mix")}


def select(x, proposal, keys, role, joint):
    """Q60 fields mode uses the Q56 rank. Replace only its fitted role axes."""
    width = len(keys)
    if width not in WIDTHS or proposal["route"] != "event":
        raise ValueError("expected event menu")
    expanded = width == 13
    mixed = dict(joint, axes=role.axes)
    return {
        f"q56_{width}": int(role.select(x, proposal, keys)["index"]),
        f"q60_{width}": predict(joint, x, proposal, keys, expanded=expanded),
        f"mix_{width}": predict(
            mixed, x, proposal, keys, expanded=expanded, mode="fields"
        ),
    }


def score(root, indices, matched=None):
    """Replay both controls, verify direction row by row and score complete facts."""
    rows, menus, _, _ = public(root)
    if indices.keys() != ARMS.keys() or any(
        len(ix) != len(rows)
        or any(type(j) is not int or not 0 <= j < ARMS[a] for j in ix)
        for a, ix in indices.items()
    ):
        raise ValueError("invalid fold coverage or menu index")
    if matched is None:
        matched = load(root / "matched.json")["indices"]
    if (
        indices["q56_9"] != matched["q56_balanced_background"]
        or indices["q60_9"] != matched["balanced_background"]
    ):
        raise ValueError("changed nine-caption controls")
    flags, roles = {}, {}
    for a, ix in indices.items():
        pred = [frame(m[j]) for m, j in zip(menus, ix, strict=True)]
        roles[a] = [(p["actor"], p["recipient"]) for p in pred]
        flags[a] = {}
        for name, fields in (
            ("direction", ("actor", "recipient")),
            ("fact", tuple(rows[0]["gold"])),
            ("verb", ("verb",)),
            ("polarity", ("negative",)),
        ):
            flags[a][name] = np.array(
                [
                    all(p[k] == r["gold"][k] for k in fields)
                    for p, r in zip(pred, rows, strict=True)
                ]
            )
    for w in WIDTHS:
        if roles[f"mix_{w}"] != roles[f"q56_{w}"]:
            raise ValueError("mixed reader changed direction")
    draws = _draws(len(rows))
    pairs = [(f"mix_{w}", f"{a}_{w}") for w in WIDTHS for a in ("q56", "q60")]
    pairs.extend((a + "_13", a + "_9") for a in ("q56", "q60", "mix"))
    return {
        "arms": {
            a: {key: counts(v) for key, v in metrics.items()}
            for a, metrics in flags.items()
        },
        "paired": {
            a + "__" + b: {
                key: _paired(v, flags[b][key], draws) for key, v in flags[a].items()
            }
            for a, b in pairs
        },
        "seed": SEED,
        "draws": len(draws),
    }


def report(refs, weights, folder):
    folder = Path(folder)
    rows = load(folder / "panel.json")
    n = len(rows)
    root = ROOT if n == 512 else ROOT / "replica"
    matched = folder / "matched.json"
    if not matched.exists():
        matched = root / "matched.json"
    link = load(matched)
    mapping, texts, metadata = inventory(folder)
    src, groups, bank, receipts = read(folder)
    toggles, background = stream(folder, "background")
    if (
        sha(folder / "panel.json") != sha(root / "panel.json")
        or sha(folder / "menu.json") != sha(root / "menu.json")
        or link["menu_sha256"] != sha(folder / "menu.json")
        or link["adapt_sha256"] != sha(folder / "adapt.json")
        or metadata != load(root / "background-lock.json")
        or texts != list(toggles)
        or set(mapping) != set(src)
        or bank.keys() & toggles.keys()
        or receipts != load(folder / "return-lock.json")["batches"]
        or background != load(folder / "adapt.json")["background_batches"]
    ):
        raise ValueError("input drift")
    base = verify(Path(weights))
    reference = _training(refs)
    history, x0 = reference
    if {r["group"] for r in history} & {r["group"] for r in rows}:
        raise ValueError("historical dyad seen")
    inputs = [r["text"] for r in rows]
    x = unit(np.stack([src[t] for t in inputs]))
    indices = {arm: [None] * n for arm in ARMS}
    for train, test in splits(rows):
        labels = [rows[i] for i in train]
        alt = unit(np.stack([toggles[mapping[inputs[i]]] for i in train]))
        role = balanced(reference, base, labels, x[train], alt)
        state = {k: getattr(base, k) for k in ("mean", "voice", "offset", "axes")}
        joint = _background_loss(state, x0, x[train], alt, _targets(history + labels))
        for i in test:
            t = inputs[i]
            g = groups[digest(t)]
            for menu in (g, expand(g)):
                keys = np.stack([bank[o["text"]] for o in menu["options"]])
                for arm, j in select(src[t], menu, keys, role, joint).items():
                    if indices[arm][i] is not None:
                        raise ValueError("duplicate fold selection")
                    indices[arm][i] = j
    return {
        "rows": n,
        "folds": 8,
        "matched_sha256": sha(matched),
        "indices": indices,
        **score(root, indices, link["indices"]),
    }
