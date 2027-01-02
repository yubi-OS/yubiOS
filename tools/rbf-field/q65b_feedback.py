"""Frozen Q65b zero-feedback and historical-cache controls.

No relationship labels or source prose in the selector. No imputation. Keep
these decisions separate from the primary trial and never derive a gate here.
"""

import argparse
import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import q65b_panel
import ssm_codec
import ssm_weights
import torch
from q53_data import load, save, sha
from q54_decoder import unit
from q55_frames import PEOPLE
from q55_freeze import digest
from q55b_generate import Generator, parse
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_run import menu
from q64b_panel import accepted
from q65_reader import Reader, rank
from q65_run import DEFAULT, Q65B, panel_stream
from q65_score import groups, guard_regression
from q65b_reader import Reader as Specialist
from q65b_reader import adapt

ROOT = Q65B.root
ARMS = ("stock", "q65_nine", "nine", "q56", "q65", "q65b")
CACHE = "68bfe15a576bf965c02c77aa40c84cc936dc445eb95f856c0b18659d6a8fb044"


def read(name):
    return load(ROOT / f"feedback-{name}.json")


def archive(folder):
    receipt = read("lists")
    for key in ("menu", "captions", "available"):
        if (
            sha((folder if key == "captions" else ROOT) / f"feedback-{key}.json")
            != receipt[key]
        ):
            raise ValueError("Q65b supplemental list drift")
    return load(folder / "feedback-captions.json"), read("menu"), read("available")


def without_feedback(reader, row, frames):
    """Maximize each original field score with no anchor or key similarities."""
    x = unit(row)[0]
    _, main, cross = reader.evidence(row)
    prior = main + cross
    z = x - reader.center
    fields = z @ reader.fields + reader.intercept
    sign = float(x @ reader.axis + reader.bias)
    delta = np.array(
        [
            prior[PEOPLE.index(f["actor"])] - prior[PEOPLE.index(f["recipient"])]
            for f in frames
        ]
    )
    picks = []
    for width in (9, 29):
        fs = frames[:width]
        first = int(delta[:width].argmax())
        base = rank(fields, prior, sign, fs, np.zeros(width))[0]
        values, roles, low = adapt(fields, prior, z @ reader.specialist, width)
        valid = [
            j
            for j, f in enumerate(fs)
            if width == 29 or f["actor"] == fs[first]["actor"]
        ]
        chosen = rank(
            values, roles, sign, [fs[j] for j in valid], np.zeros(len(valid))
        )[0]
        picks.extend([first, base, valid[chosen]])
    return picks, bool(low)


def choose(folder, weights, cache):
    """Recreate offers, then seal indices before reading any scored facts."""
    texts, menus, available = archive(folder)
    if sha(cache) != CACHE:
        raise ValueError("wrong feedback cache")
    raw = np.fromfile(cache, "<f4").reshape(-1, 1024)
    bank = dict(zip(available, raw, strict=True))
    src, receipt = panel_stream(folder)
    for stem, (h, v) in read("lists")["source"].items():
        if not stem.startswith("span"):
            continue
        a, b = folder / (stem + ".json"), folder / (stem + ".f32")
        if sha(a) != h or sha(b) != v:
            raise ValueError("changed span inputs")
        src.update(zip(load(a), np.fromfile(b, "<f4").reshape(-1, 1024), strict=True))
        receipt[stem] = [h, v]
    if receipt != read("lists")["source"] or set(map(digest, src)) != set(menus):
        raise ValueError("wrong source inventory")
    g = Generator(weights)
    gen = AllVerbs(g)
    original = Reader(weights, DEFAULT.root / "q65.npz")
    candidate = Specialist(weights, DEFAULT.root / "q65.npz")
    from q56_select import Selector

    readers = (Selector(weights), original, candidate)
    result = {}
    for t, x in src.items():
        key = digest(t)
        back, row = ssm_codec.unpack(ssm_codec.pack(t, x))
        if t != back or x.tobytes() != row.tobytes():
            raise ValueError("codec drift")
        indices = menus[key]
        caps = [texts[i] for i in indices]
        if menu(gen, x) != caps or menu(g, x) != caps[:9]:
            raise ValueError("menu drift")
        if not indices:
            result[key] = [[], [], None]
            continue
        frames = [parse(s) for s in caps]
        zero, low = without_feedback(candidate, x, frames)
        cached = []
        for width in (9, 29):
            ids = indices[:width]
            if not all(j in bank for j in ids):
                cached.extend([None] * 3)
                continue
            vectors = np.stack([bank[j] for j in ids])
            opts = [
                {"text": s, "frame": f}
                for s, f in zip(caps[:width], frames[:width], strict=True)
            ]
            proposal = {"route": "event", "options": opts}
            cached.extend(r.select(x, proposal, vectors)["index"] for r in readers)
        result[key] = [zero, cached, low]
    save(folder / "feedback-picks.json", result)


def report(folder):
    captions, menus, available = archive(folder)
    bank = set(available)
    picks = read("picks")
    if picks.keys() != menus.keys() or len(picks) != read("lists")["codec"]:
        raise ValueError("missing observation")
    frames = [parse(t) for t in captions]
    cuts = load(folder / "cuts.json")
    if (
        sha(folder / "cuts.json") != load(ROOT / "design.json")["cuts"]
        or sha(folder / "panel.json") != load(ROOT / "inventory.json")["panel"]
    ):
        raise ValueError("changed source")
    counts = {}
    for name, rows in groups(load(folder / "panel.json"), trial=Q65B):
        scope = Counter()
        totals = {k: Counter() for k in ("all", "cached", "same_rows_zero")}
        for r in rows:
            key = digest(r["text"])
            gold = r["facts"]
            mentions = accepted(cuts[key]["trace"])
            direct = [m["frame"] for m in mentions]
            bound = []
            for m in mentions:
                k = digest(carrier(r["text"], *m["span"]))
                if k not in menus:
                    break
                f = m["frame"]
                bound.append(f if any(frames[j] == f for j in menus[k]) else None)
            else:
                scope.update(
                    available=1,
                    bound=int(bound == gold),
                    false_bound=int(not gold and any(bound)),
                )
            scope.update(
                n=1,
                direct=int(direct == gold),
                false_direct=int(not gold and bool(direct)),
            )
            if len(gold) != 1:
                continue
            zero, cached, low = picks[key]
            ids = menus[key]
            if not ids:
                if zero or cached or low is not None:
                    raise ValueError("spurious fallback")
                for c in totals.values():
                    c.update(n=1, route_failure=1)
                continue
            if (
                len(ids) != 29
                or len(zero) != 6
                or len(cached) != 6
                or type(low) is not bool
            ):
                raise ValueError("invalid widths")
            covered = bank.issuperset(ids)
            if covered != bank.issuperset(ids[:9]):
                raise ValueError("cache cohort mismatch")
            for tag, indices in (
                ("all", zero),
                ("same_rows_zero", zero),
                ("cached", cached),
            ):
                if tag != "all" and not covered:
                    if tag == "cached" and any(i is not None for i in indices):
                        raise ValueError("unexpected feedback")
                    continue
                c = totals[tag]
                c.update(
                    n=1,
                    low=int(low),
                    offered9=int(any(frames[j] == gold[0] for j in ids[:9])),
                    offered29=int(any(frames[j] == gold[0] for j in ids)),
                )
                for i, (arm, j) in enumerate(zip(ARMS, indices, strict=True)):
                    if type(j) is not int or not 0 <= j < (9 if i < 3 else 29):
                        raise ValueError("bad candidate index")
                    f = frames[ids[j]]
                    c[arm] += int(f == gold[0])
                    c[arm + "_direction"] += int(
                        all(f[k] == gold[0][k] for k in ("actor", "recipient"))
                    )
                    if arm == "nine" and f["actor"] != frames[ids[indices[0]]]["actor"]:
                        raise ValueError("sender drift")
        counts[name] = {"source": scope, **totals}
    save(
        folder / "feedback-results.json",
        {
            "counts": counts,
            "archived": guard_regression(trial=Q65B),
            "cache": CACHE,
            "picks": sha(ROOT / "feedback-picks.json"),
        },
    )


def replay(kit, numerical=True):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        q65b_panel.inventory(folder)
        q65b_panel.prepare(folder)
        shutil.copyfile(
            kit / "feedback-captions.json", folder / "feedback-captions.json"
        )
        if numerical:
            for stem in read("lists")["source"]:
                shutil.copyfile(
                    kit / "vectors" / (stem + ".f32"), folder / (stem + ".f32")
                )
            weights = folder / "weights"
            ssm_weights.install(weights, replay=True)
            choose(folder, weights, kit / "historical.f32")
            if sha(folder / "feedback-picks.json") != sha(ROOT / "feedback-picks.json"):
                raise ValueError("feedback selection drift")
        report(folder)
        if sha(folder / "feedback-results.json") != sha(ROOT / "feedback-results.json"):
            raise ValueError("feedback score drift")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--recount-only", action="store_true")
    torch.set_num_threads(1)
    args = parser.parse_args()
    replay(args.private, not args.recount_only)
    print("Q65b feedback diagnostic reproduced")
