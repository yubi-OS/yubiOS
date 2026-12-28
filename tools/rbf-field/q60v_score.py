"""Paired evaluation of locked Q60 outputs, with no fitting or selection."""

from collections import Counter
from functools import lru_cache

import numpy as np
from q53_data import load, sha
from q55_freeze import digest
from q55b_generate import parse
from q60_score import randomization
from q60v_panel import KINDS, SEED, generate
from q60v_run import ARMS

FAMILIES = {
    "solo": ("solo",),
    "proposal": ("plan_yes", "plan_no"),
    "dual": ("morning_first", "evening_first"),
}
frame = lru_cache(maxsize=16384)(parse)


def contrast(first, second, samples):
    """Arrays are dyad by paired observations. No rows resampled individually."""
    if first.shape != second.shape or first.ndim != 2 or first.shape[0] != 8:
        raise ValueError("expected eight dyads")
    diff = first.astype(int) - second.astype(int)
    totals = diff.sum(1)
    resamples = 100 * totals[samples].sum(1) / diff.size
    bounds = np.quantile(resamples, [0.025, 0.975]).tolist()
    tail = randomization(totals)
    return {
        "rows": diff.size,
        "mix": int(first.sum()),
        "adapted_q56": int(second.sum()),
        "repairs": int((diff > 0).sum()),
        "harms": int((diff < 0).sum()),
        "difference_pp": 100 * int(totals.sum()) / diff.size,
        "dyad_deltas": totals.tolist(),
        "interval_pp": bounds,
        "sign_flip_two_sided": tail,
        "passes": bounds[0] > 0 and tail < 0.05,
    }


def locked(folder):
    def read(name):
        return load(folder / (name + ".json"))

    for filename, lock, key in (
        ("panel", "audit", "sha256"),
        ("audit", "lists", "audit"),
        ("menu", "lists", "menu"),
        ("fit", "lists", "fit"),
        ("lists", "choices", "lists"),
        ("selected", "choices", "selected"),
    ):
        if sha(folder / (filename + ".json")) != read(lock)[key]:
            raise ValueError("changed " + filename)
    rows, menus, picks = read("panel"), read("menu"), read("selected")
    ids = [digest(r["text"]) for r in rows]
    if rows != generate() or set(ids) != menus.keys() or menus.keys() != picks.keys():
        raise ValueError("panel coverage drift")
    return rows, [menus[k] for k in ids], [picks[k] for k in ids]


def roles(f):
    return (f["actor"], f["recipient"]) if f else None


def payload(f):
    return (f["count"], f["item"]) if f else None


def binding(morning, evening, f):
    """Post hoc classification of a dual-report error, independent of field order."""
    if f is None:
        return "deferred"
    if f in (morning, evening):
        return "exact"
    new = sorted(k for k in morning if f[k] not in (morning[k], evening[k]))
    return "new_" + "_".join(new) if new else "recombined"


def diagnostic(rows, preds):
    groups = [preds[i : i + len(KINDS)] for i in range(0, len(preds), len(KINDS))]
    change = Counter()
    for solo, _, yes, no, early, late in groups:
        change["proposal_frame_changes"] += yes != no
        change["proposal_polarity_changes"] += bool(
            yes and no and yes["negative"] != no["negative"]
        )
        change["order_frame_changes"] += early != late
        change["order_role_changes"] += roles(early) != roles(late)
        change["order_payload_changes"] += payload(early) != payload(late)
        change["same_on_both_proposals_and_solo"] += (
            solo == yes == no and solo is not None
        )
    return dict(change)


def by_view(rows, pred, options):
    stats = Counter()
    for r, f, menu in zip(rows, pred, options, strict=True):
        target = r["morning"] or r["evening"]
        offered = target in menu
        stats["offered"] += offered
        stats["missed_available"] += offered and f != target
        # Post hoc bound on a selector constrained to the chosen direction.
        stats["offered_at_chosen_role"] += offered and roles(f) == roles(target)
        stats["role"] += roles(f) == roles(target)
        stats["payload"] += payload(f) == payload(target)
        stats["polarity"] += bool(f and f["negative"] == target["negative"])
        stats["verb"] += bool(f and f["verb"] == target["verb"])
        stats["fact"] += f == target
        stats["non_event"] += f is None
        if r["plan"]:
            stats["proposed_verb"] += bool(f and f["verb"] == r["plan"])
        if r["kind"] in FAMILIES["dual"]:
            other = r["evening"]
            sign = "opposite" if target["negative"] != other["negative"] else "same"
            stats[sign + "_sign_rows"] += 1
            stats[sign + "_sign_polarity"] += bool(
                f and f["negative"] == target["negative"]
            )
            stats[sign + "_sign_fact"] += f == target
            stats["either_at_chosen_role"] += any(
                a in menu and roles(a) == roles(f) for a in (target, other)
            )
            if len({payload(o) for o in menu}) > 1:
                raise ValueError("menu no longer fixes the payload")
            stats["binding_" + binding(target, other, f)] += 1
            stats["crossed_count_item"] += bool(
                f
                and payload(f)
                in ((target["count"], other["item"]), (other["count"], target["item"]))
            )
            stats["evening"] += f == other
            stats["either"] += f in (target, other)
            stats["evening_payload"] += payload(f) == payload(other)
            stats["other_payload"] += payload(f) not in (
                None,
                payload(target),
                payload(other),
            )
            stats["morning_offered_and_evening_offered"] += offered and other in menu
            stats["neither_offered"] += not offered and other not in menu
    return dict(stats)


def evaluate(folder, audit):
    rows, menus, selected = locked(folder)
    expected = [r["morning"] or r["evening"] for r in rows]
    parsed = [[frame(s) for s in m] for m in menus]
    hits, arms, outputs = {}, {}, {}
    for arm in ARMS:
        n = int(arm.split("_")[1])
        predictions = []
        for opts, choice in zip(parsed, selected, strict=True):
            j = choice[arm]
            if not opts and j is None:
                predictions.append(None)
            elif len(opts) == 13 and type(j) is int and 0 <= j < n and None not in opts:
                predictions.append(opts[j])
            else:
                raise ValueError("selection outside menu")
        outputs[arm] = predictions
        ok = np.array([f == t for f, t in zip(predictions, expected, strict=True)])
        hits[arm] = ok.reshape(8, 48, len(KINDS))
        stats = {}
        for i, kind in enumerate(KINDS):
            part = slice(i, None, len(KINDS))
            info = by_view(rows[part], predictions[part], [x[:n] for x in parsed[part]])
            ref = audit["kinds"][kind]
            check = ref["arms"][arm]
            if info["offered"] != ref["offered"][str(n)] or any(
                info[k] != check["direction" if k == "role" else k]
                for k in ("role", "verb", "fact", "payload", "polarity")
            ):
                raise ValueError("independent audit mismatch")
            # Each polarity pair is adjacent, each role reversal four rows apart.
            block = hits[arm][:, :, i].reshape(-1, 2, 2, 2)
            info["both_polarities"] = int(block.all(axis=3).sum())
            info["both_roles"] = int(block.all(axis=1).sum())
            stats[kind] = info
        arms[arm] = {"views": stats, "interventions": diagnostic(rows, predictions)}
    for n in (9, 13):
        if list(map(roles, outputs[f"mix_{n}"])) != list(
            map(roles, outputs[f"q56_{n}"])
        ):
            raise ValueError("direction changed")
    samples = np.random.default_rng(SEED).integers(8, size=(20000, 8))
    tests = {}
    for name, kinds in FAMILIES.items():
        idx = [KINDS.index(k) for k in kinds]
        a, b = [hits[x][:, :, idx].reshape(8, -1) for x in ("mix_13", "q56_13")]
        comparison = contrast(a, b, samples)
        for k, v in audit["families"][name].items():
            if comparison[k] != v:
                raise ValueError("sign or repair recount mismatch " + k)
        tests[name] = comparison
    return {
        "samples": len(samples),
        "seed": SEED,
        "arms": arms,
        "primary": tests,
        "passes": all(v["passes"] for v in tests.values()),
    }
