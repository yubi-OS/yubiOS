"""Retrospective whole-report Q65d ablations. No fitting or changes to sealed picks.

Run with one BLAS thread and --private PATH (working directory or extracted kit).
Default output verifies the published counts. Use --output PATH to write aggregates.
"""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import ssm_weights
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import SIZE
from q55_freeze import digest
from q55b_generate import parse
from q56_select import ANCHOR, WEIGHT
from q61_sources import carrier
from q64b_panel import accepted
from q65_reader import FIELD_GAIN, VERBS
from q65_run import DEFAULT, Q65D, frozen
from q65c_calibrate import _batches
from q65c_mechanism import _compare, _values
from q65c_reader import _margins, predicates, role_field
from q65d_reader import Reader, constrained
from q65d_replay import ROOT, checkpoints

WIDTHS = {9: ("stock", "nine"), 29: ("q56", "q65d")}
CONTROLS = ("q56", "unlocked", "old_verbs")


def inputs(kit, trial=Q65D):
    """Recreate the batch receipts in memory, including spans solely for hashing."""
    checkpoints(trial=trial)
    lock = load(trial.root / "fingerprints.json")
    if trial.root.name == "q65e":
        lock = load(kit / "private-receipts.json")
    for name in ("panel", "cuts", "captions", "menu", "lists"):
        file = kit / (name + ".json")
        if sha(file) != lock["inputs"][file.name]:
            raise ValueError("Q65d input drift " + name)
    choices = frozen(kit, "choices", trial=trial)
    picks = frozen(kit, "picks", trial=trial)
    rows, cuts = load(kit / "panel.json"), load(kit / "cuts.json")
    texts = sorted((r["text"] for r in rows), key=digest)
    captions = load(kit / "captions.json")
    spans = set()
    for text in texts:
        cut = cuts[digest(text)]
        bounds = cut["old"] + [
            m["span"] for m in accepted(cut["prior"]) + accepted(cut["trace"])
        ]
        spans.update(carrier(text, *b) for b in bounds)
    folder = kit / "vectors" if (kit / "vectors").is_dir() else kit
    src, keys = {}, {}
    x = _batches(folder, "source", texts, src)
    _batches(folder, "span", sorted(spans.difference(texts), key=digest), src)
    _batches(folder, "keys", captions, keys)
    if (
        digest(json.dumps(src, sort_keys=True)) != lock["source_batches"]
        or keys != choices["keys"]
        or choices["arms"] != list(trial.arms)
        or choices["lists"] != sha(kit / "lists.json")
    ):
        raise ValueError("Q65d batches or menu drift")
    vectors = np.vstack(
        [
            np.fromfile(folder / f"keys{i}.f32", dtype="<f4").reshape(-1, 1024)
            for i in range(0, len(captions), SIZE)
        ]
    )
    return (
        rows,
        dict(zip(texts, x, strict=True)),
        load(kit / "menu.json"),
        captions,
        vectors,
        picks,
    )


def variants(reader, row, frames, vectors):
    """Rebuild both baselines. Remove only the lock or only the verb blend."""
    x, keys = unit(row)[0], unit(vectors)
    z = x - reader.center
    prior, fields = reader._read(x)
    low = fields[40:].sum() < 0.5
    mid = np.mean([role_field(*reader._read(keys[i]), low) for i in (0, 5)], axis=0)
    margins = _margins(
        role_field(prior, fields, low) - mid * (0.5 if low else 0.25), frames
    )
    residual = z @ reader.pair["delta"] + reader.pair["bias"]
    order = np.clip(fields[39] + residual[6], -1, 1)
    role_axes = [
        _margins(scale * (z @ axis), frames)
        for axis, scale in zip(reader.pair["roles"], (1, order), strict=True)
    ]
    stock_role = WEIGHT / 2 * _margins(prior, frames)
    sign = (2 * float(x @ reader.axis + reader.bias) + fields[38]) / 3
    polarity = (
        FIELD_GAIN[2] * sign * np.array([1 if f["negative"] else -1 for f in frames])
    )
    verbs = [VERBS.index(f["verb"]) for f in frames]
    target = fields[32:38] + residual[:6]
    fraction = 0.25 if low else 0.5
    for n in WIDTHS:
        cos = keys[:n] @ x
        if cos.max() >= ANCHOR:
            yield n, dict.fromkeys((*CONTROLS, "q65d"), int(cos.argmax())), False
            continue
        stock = int(np.argmax(cos + stock_role[:n]))
        signed = [a[stock] for a in (margins, *role_axes)]
        actors = [f["actor"] for f in frames[:n]]
        previous = predicates(fields, z @ reader.specialist, low, n)
        blended = (1 - fraction) * previous + fraction * target
        base = cos + FIELD_GAIN[0] * margins[:n]
        scores = base + FIELD_GAIN[1] * blended[verbs[:n]] + polarity[:n]
        old = base + FIELD_GAIN[1] * previous[verbs[:n]] + polarity[:n]
        full, locked = constrained(scores, actors, stock, signed, low)
        before, _ = constrained(old, actors, stock, signed, low)
        yield (
            n,
            {
                "q56": stock,
                "q65d": full,
                "unlocked": int(scores.argmax()),
                "old_verbs": before,
            },
            locked,
        )


def checked(n, indices, sealed):
    stock, full = WIDTHS[n]
    if (indices["q56"], indices["q65d"]) != (sealed[stock], sealed[full]):
        raise ValueError("Q56 or Q65d index drift")


def summarize(records):
    """Repairs and breaks go from the named control to Q65d. Locks can be inert."""
    pairs = []
    locked = wrong = wrong_actor = binding = binding_wrong = 0
    for gold, frames, lock in records:
        if lock:
            locked += 1
            ref = frames["q56"]
            if frames["q65d"]["actor"] != ref["actor"]:
                raise ValueError("sender lock violated")
            bad = any(ref[k] != gold[k] for k in ("actor", "recipient"))
            wrong += bad
            wrong_actor += ref["actor"] != gold["actor"]
            changed = frames["unlocked"]["actor"] != ref["actor"]
            binding += changed
            binding_wrong += changed and bad
        elif frames["unlocked"] != frames["q65d"]:
            raise ValueError("unconstrained score mismatch")
        pairs.append((_values(gold), frames))
    out = {
        "n": len(pairs),
        "locked": locked,
        "locked_wrong_direction": wrong,
        "locked_wrong_sender": wrong_actor,
        "binding": binding,
        "binding_wrong_direction": binding_wrong,
    }
    for control in CONTROLS:
        counts = _compare(pairs, control, "q65d")
        out[control] = {
            k: {
                "before": v["same_correct"] + v["losses"],
                "q65d": v["same_correct"] + v["repairs"],
                "repairs": v["repairs"],
                "breaks": v["losses"],
            }
            for k, v in counts.items()
            if k != "actor"
        }
    return out


def run(kit):
    rows, source, menus, captions, keys, picks = inputs(kit)
    with TemporaryDirectory() as tmp:
        weights = Path(tmp) / "weights"
        ssm_weights.install(weights, replay=True)
        reader = Reader(weights, DEFAULT.root / "q65.npz")
    groups = {
        g: {n: [] for n in WIDTHS} for g in ("request", "agenda", "clean", "single")
    }
    for row in rows:
        group = row["type"]
        if group not in ("request", "agenda", "single"):
            continue
        if row.get("view") == "clean":
            group = "clean"
        key = digest(row["text"])
        menu = menus[key]
        if len(menu) != 29:
            raise ValueError("missing full menu")
        frames = [parse(captions[j]) for j in menu]
        sealed = dict(zip(Q65D.arms, picks[key], strict=True))
        for n, indices, lock in variants(
            reader, source[row["text"]], frames, keys[menu]
        ):
            checked(n, indices, sealed)
            selected = {k: frames[j] for k, j in indices.items()}
            groups[group][n].append((row["facts"][0], selected, lock))
    return {
        g: {str(n): summarize(rs) for n, rs in by_width.items()}
        for g, by_width in groups.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run(args.private)
    if args.output:
        save(args.output, report)
    elif report != load(ROOT / "guard-audit.json"):
        raise ValueError("guard audit drift")
    print(json.dumps({k: v["9"]["n"] for k, v in report.items()}))
