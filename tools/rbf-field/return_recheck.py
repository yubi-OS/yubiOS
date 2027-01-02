"""Verify a finite set of active renderings on the recorded Q66d return channel.

`recount` uses the public scalar and equality observations. `verify` also
rebuilds them from the sealed raw arrays and frozen Q55b receiver.
"""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from q53_data import load, save, sha
from q54_decoder import unit
from q55_frames import PAST
from q55b_generate import Generator, parse
from q66d_residual import (
    REFS,
    ROOT,
    ROWS,
    TRIAL,
    VERBS,
    add,
    bank,
    edit,
    pick,
    readback,
    setup,
)
from q66d_residual_receiver import receiver, selections
from q66d_residual_score import read_public, target

OUT = ROOT.parent / "recovery-audit/return"
SENDERS = ("q66c", "residual1")
ARMS = ("first", "forced", "one_exact", "native_exact", "expanded_exact")
NATIVE = [i for i, verb in enumerate(VERBS * 2) if verb in PAST]


def menu(first):
    """Fix all fields outside participant order and predicate before cache access."""
    f = parse(first)
    if not f:
        if first:
            raise ValueError("invalid first caption")
        return []
    rev = {**f, "actor": f["recipient"], "recipient": f["actor"]}
    return [{**row, "verb": v} for row in (f, rev) for v in VERBS]


def raw(row):
    if (
        row.shape != (1024,)
        or row.dtype != np.dtype("<f4")
        or not np.isfinite(row).all()
        or not row.any()
    ):
        raise ValueError("expected a finite nonzero 1,024-component float32 row")
    return row.tobytes()


def unique(indices, valid):
    hits = [i for i in indices if i in valid]
    return hits[0] if len(hits) == 1 else None


def choices(obs):
    """A near tie in cosine is never evidence for byte equality."""
    base = parse(obs["first"])
    frames = menu(obs["first"])
    deltas, exact, alt = obs["delta"], obs["exact"], obs["proposal"]
    if len(deltas) != len(frames) or any(
        v is not None and (type(v) not in (float, int) or not -2.000001 <= v <= 1e-12)
        for v in [*deltas, obs["first_delta"]]
    ):
        raise ValueError("invalid difference")
    if exact != sorted(set(exact)) or any(
        type(i) is not int
        or not 0 <= i < len(frames)
        or deltas[i] is None
        or abs(deltas[i]) > 1e-12
        for i in exact
    ):
        raise ValueError("impossible equality")
    if alt is not None and (
        type(alt) is not int
        or not 0 <= alt < len(VERBS)
        or not base
        or obs["first_delta"] is None
        or frames[alt]["verb"] == base["verb"]
    ):
        raise ValueError("invalid residual proposal")
    picks = {
        "first": None,
        "forced": alt,
        "one_exact": alt if alt in exact else None,
        "native_exact": unique(exact, NATIVE),
        "expanded_exact": unique(exact, range(len(frames))),
    }
    return {k: (frames[i] if i is not None else base) for k, i in picks.items()}


def observe(query, decoder, lookup, state):
    """Decoder and forward lookup only. No labels or sender frame enter here."""
    first = readback(decoder, query) if query is not None else ""
    frames = menu(first)
    obs = {
        "first": first,
        "proposal": None,
        "first_delta": None,
        "delta": [],
        "exact": [],
    }
    if not frames:
        return obs
    key = lookup(first)
    q, packet = unit(query)[0], raw(query)
    if key is not None:
        obs["first_delta"] = float(q @ unit(key)[0] - 1)
        rank = receiver(query, first, key, state)
        if rank is not None:
            old = VERBS.index(parse(first)["verb"])
            obs["proposal"] = pick(rank, {old}, 1)[0]
    obs["delta"], obs["exact"] = comparisons(frames, q, packet, lookup)
    return obs


def comparisons(frames, q, packet, lookup):
    delta, exact = [], []
    for i, frame in enumerate(frames):
        vec = lookup(edit(frame, frame["verb"]))
        delta.append(None if vec is None else float(q @ unit(vec)[0] - 1))
        if vec is not None and raw(vec) == packet:
            exact.append(i)
    return delta, exact


def controls(obs, query, shifted, lookup):
    """Hold menus fixed. Never provide a second query to the operational decoder."""
    if not obs["first"]:
        return {}
    altered = query.copy()
    altered[0] = np.nextafter(query[0], np.float32(1 if query[0] <= 0 else -1))
    original, changed, other = raw(query), raw(altered), raw(shifted)
    if changed == original:
        raise ValueError("ineffective perturbation")
    step, shift = [], []
    for j, f in enumerate(menu(obs["first"])):
        candidate = lookup(edit(f, f["verb"]))
        if candidate is None:
            continue
        key = raw(candidate)
        if key == changed:
            step.append(j)
        if key == other:
            shift.append(j)

    def without_matches(text):
        key = lookup(text)
        return None if key is None or raw(key) == original else key

    d, hits = comparisons(menu(obs["first"]), unit(query)[0], original, without_matches)
    redacted = dict(obs, exact=hits, delta=d)
    if choices(redacted)["expanded_exact"] != parse(obs["first"]):
        raise ValueError("deletion did not revert")
    return {"ulp_hits": step, "shift_hits": shift, "repeat": other == original}


def generate(base, weights):
    torch.set_num_threads(1)
    hashes = load(ROOT / "residual-inputs.json")
    for directory, tag in (
        (base, "vectors_and_order"),
        (weights, "models"),
        (TRIAL, "trial"),
    ):
        for name, digest in hashes[tag].items():
            if sha(directory / name) != digest:
                raise ValueError("input drift " + name)
    original = selections(base, ROOT)
    b = bank(base)
    for tag in ("refs", "edits"):
        add(b, base / "extension", tag)
    state = setup([b[t] for t in REFS])
    decoder = Generator(weights)
    records = {}
    for sender in SENDERS:
        queries = [b.get(r[sender][0][1]) for r in original]
        rows = [observe(x, decoder, b.get, state) for x in queries]
        for r, x, obs in zip(original, queries, rows, strict=True):
            _, caption, prior = r[sender][0]
            if bool(caption) != (x is not None) or obs["first"] != prior:
                raise ValueError("sender key or first receiver mismatch")
        routed = [x for x in queries if x is not None]
        shifted = iter(routed[1:] + routed[:1])
        for obs, x in zip(rows, queries, strict=True):
            obs["controls"] = (
                controls(obs, x, next(shifted), b.get) if x is not None else {}
            )
        records[sender] = rows
    return {"rows": ROWS, "verbs": list(VERBS), "observations": records}


def cost(obs, arm):
    if not obs["first"] or arm == "first":
        return 0, 0, 0
    if arm in ("forced", "one_exact"):
        alt = obs["proposal"]
        pos = [alt] if arm == "one_exact" and alt is not None else []
        extra, missing = 1, int(obs["first_delta"] is None)
    else:
        pos = NATIVE if arm == "native_exact" else range(len(obs["delta"]))
        extra, missing = 0, 0
    return (
        len(pos) + extra,
        missing + sum(obs["delta"][i] is None for i in pos),
        int(unique(obs["exact"], pos) is not None),
    )


def score(data):
    """Reconstruct outputs before joining the original target labels."""
    if (
        data["rows"] != ROWS
        or data["verbs"] != list(VERBS)
        or set(data["observations"]) != set(SENDERS)
    ):
        raise ValueError("unexpected panel")
    decisions = {s: [choices(o) for o in data["observations"][s]] for s in SENDERS}
    _, rows = read_public(ROOT)
    labels = load(TRIAL / "reports-gold.json") + load(TRIAL / "open-gold.json")
    result, original = {}, load(ROOT / "residual-receiver.json")["totals"]["all"]
    for sender, outputs in decisions.items():
        totals = {a: Counter() for a in ARMS}
        ctrl = Counter()
        for i, r, obs, out in zip(
            ROWS, rows, data["observations"][sender], outputs, strict=True
        ):
            gold = target(labels[i])
            sent = r[sender][0][0]
            repaired = sent == gold and r["q66c"][0][0] != gold
            first = out["first"] == gold
            if obs["first"]:
                tests = obs["controls"]
                ctrl.update(
                    menus=1,
                    single_step_hits=int(bool(tests["ulp_hits"])),
                    repeat=int(tests["repeat"]),
                    shift_hits=int(bool(tests["shift_hits"])),
                    shifted_repeat_hits=int(
                        tests["repeat"] and bool(tests["shift_hits"])
                    ),
                    deletion_trials=int(bool(obs["exact"])),
                    ambiguous=int(len(obs["exact"]) > 1),
                )
            for arm, guess in out.items():
                correct = guess == gold
                faithful = bool(sent and sent == guess)
                slots, missing, hits = cost(obs, arm)
                totals[arm].update(
                    n=1,
                    correct=int(correct),
                    no_output=int(not guess),
                    faithful=int(faithful),
                    faithful_wrong=int(faithful and not correct),
                    repairs=int(correct and not first),
                    losses=int(first and not correct),
                    changed=int(guess != out["first"]),
                    sender_repairs=int(repaired),
                    repairs_retained=int(repaired and correct),
                    positions=slots,
                    unavailable=missing,
                    verified=hits,
                )
        if (
            totals["first"]["correct"] != original[sender]["original"]
            or totals["forced"]["correct"] != original[sender]["forced"]
        ):
            raise ValueError("historical comparison drift")
        result[sender] = {"totals": totals, "controls": ctrl}
    a = result["residual1"]["totals"]
    b = a["expanded_exact"]
    result["bounded_repair"] = (
        b["correct"] > max(a["first"]["correct"], a["forced"]["correct"])
        and b["sender_repairs"] == b["repairs_retained"] == 18
        and not b["losses"]
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["recount", "verify", "build"])
    p.add_argument("--base", type=Path)
    p.add_argument("--weights", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.mode == "build" and not args.out:
        p.error("build requires --out")
    if args.mode == "recount":
        records = load(OUT / "differences.json")
    else:
        if not (args.base and args.weights):
            p.error("missing input or weight directory")
        records = generate(args.base, args.weights)
        if args.mode == "verify" and records != load(OUT / "differences.json"):
            raise ValueError("numerical receipt changed")
    scores = score(records)
    if args.mode == "build":
        save(args.out / "differences.json", records)
        save(args.out / "results.json", scores)
    elif scores != load(OUT / "results.json"):
        raise ValueError("score drift")
    print(scores)
