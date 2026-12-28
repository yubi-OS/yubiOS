"""Post-hoc G5 crossover of the two original wording families.

Freeze the registry, direction, quantity, station, voice and participant order.
The only new vectors are queries. Anchors, reader and candidate keys are reused.
"""

import numpy as np
import ssm_arch_panel as panel
import ssm_arch_replica as replica
from q53_data import save
from q55_data import batches
from ssm_arch_reader import paired, read_batch
from ssm_cross_panel import digest, read_fields, receipt
from ssm_cross_route import unit


def generate():
    """Keep the registry split label and replace only the source wording."""
    out = []
    for old in panel.generate():
        reg = old["registry"]
        names = reg["people"]
        render = replica.templates if old["split"] == "primary" else panel.templates
        contexts = []
        for context in old["originals"]:
            count, (site,) = read_fields(reg, context[0][0])
            forms = [
                render(
                    names[y], names[1 - y], reg["verb"], count, reg["stations"][site]
                )
                for y in range(2)
            ]
            changed = [list(pair) for pair in zip(*forms, strict=True)]
            for j, (previous, pair) in enumerate(zip(context, changed, strict=True)):
                for y, (x, z) in enumerate(zip(previous, pair, strict=True)):
                    if (
                        receipt(reg, x, y) != receipt(reg, z, y)
                        or (z.index(names[y]) < z.index(names[1 - y])) != (j % 2 == 0)
                        or (" by " + names[y] in z) != (j % 4 >= 2)
                    ):
                        raise ValueError("changed controlled fields")
            contexts.append(changed)
        out.append({**old, "originals": contexts})
    return out


def inventory(records):
    strings = [
        s for row in records for ctx in row["originals"] for pair in ctx for s in pair
    ]
    if len(strings) != 1536 or len(set(strings)) != len(strings):
        raise ValueError("expected 1536 unique crossover queries")
    if set(strings).intersection(panel.inventory(list(panel.generate()))):
        raise ValueError("crossover text already in main panel")
    return sorted(strings, key=digest)


def design(records):
    strings = inventory(records)
    return {
        "model": "@cf/baai/bge-m3",
        "pooling": "cls",
        "width": 1024,
        "rows": len(strings),
        "blocks": len(records),
        "ordered_hash": digest("\n".join(strings)),
    }


def prepare(folder):
    records = generate()
    save(folder / "design.json", design(records))
    batches(folder, "arch", inventory(records))


METHODS = ("offset", "chord", "p4_nearest", "mix4_nearest")
FAMILIES = ("primary", "replica")


def _scores(row, bank):
    ref = np.stack([bank[s] for s in row["keys"]])
    a = np.array([[bank[t] for t in pair] for pair in row["anchors"]])
    x = np.stack([bank[t] for ctx in row["originals"] for pair in ctx for t in pair])
    raw = read_batch(x, ref, a)
    # Separately diagnose routing for active recipient-first clauses. Match
    # that anchor by construction only for evaluation, never to alter read_batch.
    x, a = unit(x.astype(float)), unit(a[:4].astype(float))
    choices = np.linalg.norm(x[:, None] - a.mean(axis=1), axis=-1).argmin(1)
    forced = x @ (a[2, 0] - a[2, 1])
    values = [raw[m] for m in METHODS] + [choices, forced]
    return np.stack(values, axis=-1).reshape(8, 4, 2, len(values))


def _changes(left, right):
    """Complete and reversed transitions from primary to replica wording."""
    success = (left < 0) == [False, True]
    after = (right < 0) == [False, True]
    a, b = success.all(-1), after.all(-1)
    r, s = (~success).all(-1), (~after).all(-1)
    delta = b.sum(1) - a.sum(1)
    return {
        "gained": int((~a & b).sum()),
        "lost": int((a & ~b).sum()),
        "new_reversals": int((~r & s).sum()),
        "removed_reversals": int((r & ~s).sum()),
        "decision_changes": int((success != after).sum()),
        "registries_up": int((delta > 0).sum()),
        "registries_down": int((delta < 0).sum()),
    }


def _summary(scores):
    stats = {}
    for i, grammar in enumerate(panel.ORDER):
        data = scores[:, :, i]
        stats[grammar] = {name: paired(data[..., k]) for k, name in enumerate(METHODS)}
        if grammar == "active_recipient":
            selected = data[..., len(METHODS)].ravel().astype(int)
            stats[grammar]["anchor_selection_queries"] = dict(
                zip(
                    (
                        "passive_recipient",
                        "active_actor",
                        "active_recipient",
                        "passive_actor",
                    ),
                    np.bincount(selected, minlength=4).tolist(),
                    strict=True,
                )
            )
            stats[grammar]["force_active_recipient"] = paired(data[..., -1])
    return stats


def run(bank):
    """Group by registry set first. Wording changes always go primary to replica."""
    original = list(panel.generate())
    crossed = generate()
    results = {}
    for split in FAMILIES:
        combined = []
        for base, alt in zip(original, crossed, strict=True):
            if base["split"] != split:
                continue
            ordered = (base, alt) if split == "primary" else (alt, base)
            combined.append([_scores(r, bank) for r in ordered])
        left, right = np.stack(combined).swapaxes(0, 1)
        results[split] = {
            "primary": _summary(left),
            "replica": _summary(right),
            "switch": {
                grammar: {
                    name: _changes(left[:, :, i, :, k], right[:, :, i, :, k])
                    for k, name in enumerate(METHODS)
                }
                for i, grammar in enumerate(panel.ORDER)
            },
        }
    return results
