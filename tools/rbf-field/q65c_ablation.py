"""Post-seal Q65c diagnostics. Never generate keys or replace official picks.

Reconstruct both indexes on every routed observation, including source spans.
Score whole reports only. Each contrast removes one term while retaining the
same inputs, competition gate, sign model, near-match guard and menu prefix.
"""

import json
from pathlib import Path

import numpy as np
from q53_data import save, sha
from q54_decoder import unit
from q55_freeze import digest
from q56_select import ANCHOR, WEIGHT
from q57_cache import stream
from q65_panel import FAMILIES
from q65_reader import FIELD_GAIN, VERBS
from q65_run import Q65C, frozen, inputs
from q65_score import record
from q65c_reader import Reader, _margins, combine, predicates, role_field

MODES = ("full", "no_midpoint", "no_cap", "q65_verbs")
WIDTHS = {9: "nine", 29: Q65C.target}


def _variants(reader, row, frames, vectors):
    """Rebuild scores with one pass through the shared fields per observation."""
    x, keys = unit(row)[0], unit(vectors)
    prior, fields = reader._read(x)
    low = fields[40:].sum() < 0.5
    roles = role_field(prior, fields, low)
    midpoint = np.mean(
        [role_field(*reader._read(keys[i]), low) for i in (0, 5)], axis=0
    )
    adjusted = roles - midpoint * (0.5 if low else 0.25)
    margins = _margins(adjusted, frames)
    original = _margins(roles, frames)
    specialist = (x - reader.center) @ reader.specialist
    old = fields[32:38]
    if low:
        old = (old + fields[40:]) / 2
    verbs = np.array([VERBS.index(f["verb"]) for f in frames])
    sign = (2 * float(x @ reader.axis + reader.bias) + fields[38]) / 3
    signed = (
        FIELD_GAIN[2] * sign * np.array([1 if f["negative"] else -1 for f in frames])
    )
    stock_role = WEIGHT / 2 * _margins(prior, frames)
    out = {}
    for width in WIDTHS:
        cos = keys[:width] @ x
        if cos.max() >= ANCHOR:
            out[width] = dict.fromkeys(MODES, int(cos.argmax()))
            continue
        stock = int(np.argmax(cos + stock_role[:width]))
        new = predicates(fields, specialist, low, width)
        current = margins[:width]
        other = cos + FIELD_GAIN[1] * new[verbs[:width]] + signed[:width]
        old_other = cos + FIELD_GAIN[1] * old[verbs[:width]] + signed[:width]
        scores = {
            "full": combine(other, current, stock, low)[0],
            "no_midpoint": combine(other, original[:width], stock, low)[0],
            "no_cap": other + FIELD_GAIN[0] * current,
            "q65_verbs": combine(old_other, current, stock, low)[0],
        }
        out[width] = {name: int(score.argmax()) for name, score in scores.items()}
    return out


def _count(group, variants, frames, gold):
    """Changes count menu indexes, even when two captions encode one fact."""
    for mode in MODES:
        counts = group.setdefault(
            mode,
            {"n": 0, "changes": 0, "complete": 0, "sign": 0, "verb": 0, "direction": 0},
        )
        counts["n"] += 1
        if variants is None:
            continue
        f = frames[variants[mode]]
        counts["changes"] += int(variants[mode] != variants["full"])
        counts["complete"] += int(f == gold)
        counts["sign"] += int(f["negative"] == gold["negative"])
        counts["verb"] += int(f["verb"] == gold["verb"])
        counts["direction"] += int(all(f[k] == gold[k] for k in ("actor", "recipient")))


def run(folder, weights):
    """Reject any mismatch with the sealed run before publishing aggregates."""
    folder, weights = Path(folder), Path(weights)
    choices = frozen(folder, "choices", trial=Q65C)
    rows, bank = record(folder, trial=Q65C)
    meta = frozen(folder, "lists", trial=Q65C)
    data, receipts = inputs(folder, weights, trial=Q65C)
    keys, hashes = stream(folder, "keys")
    menus = frozen(folder, "menu", trial=Q65C)
    captions = frozen(folder, "captions", trial=Q65C)
    picks = frozen(folder, "picks", trial=Q65C)
    model = folder / "q65.npz"
    if (
        digest(json.dumps(receipts, sort_keys=True)) != meta["source"]
        or hashes != choices["keys"]
        or list(keys) != captions
        or {digest(t) for t in data} != bank.keys()
        or sha(model) != choices["model"]
        or sha(weights / "q64b-sign.json") != meta["q64b"]
    ):
        raise ValueError("Q65c diagnostic input drift")
    reader = Reader(weights, model)
    decisions = {}
    for text, row in data.items():
        key = digest(text)
        if not menus[key]:
            continue
        vectors = np.stack([keys[captions[i]] for i in menus[key]])
        result = _variants(reader, row, bank[key]["offered"], vectors)
        for width, arm in WIDTHS.items():
            if result[width]["full"] != picks[key][Q65C.arms.index(arm)]:
                raise ValueError(f"Q65c sealed index drift at width {width}")
        decisions[key] = result
    # Join the sealed decisions to labels only after all indexes match.
    summary = {str(width): {} for width in WIDTHS}
    for r in rows:
        group = r["type"]
        if group in FAMILIES:
            if r["view"] == "clean":
                group = "clean"
        elif group != "single":
            continue
        key = digest(r["text"])
        (gold,) = r["facts"]
        for width in WIDTHS:
            _count(
                summary[str(width)].setdefault(group, {}),
                decisions.get(key, {}).get(width),
                bank[key]["offered"],
                gold,
            )
    save(folder / "ablation.json", summary)
    return summary
