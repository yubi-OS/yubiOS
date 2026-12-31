"""Diagnostic only. Test an unconditional dated count substitution on Q65e.

Regenerate both widths. With no new key purchases, hold the original selector
fixed on unchanged menus and bound complete facts on changed menus. Do not
infer direction, delivery, or the 16 Q65e preservation tests from these bounds.
"""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import Generator
from q63_predicate import AllVerbs
from q65_run import Q65E
from q65c_calibrate import _batches
from q66b_panel import ROOT
from q66b_quantity import Dated


def bounds(previous, seen, removed, added, actual=None):
    """The old winner survives on every unchanged row. Rank is unknown on additions."""
    if not 0 <= previous <= seen or not 0 <= removed <= seen or added < 0:
        raise ValueError("inconsistent menu totals")
    low = max(0, previous - (seen - removed))
    high = min(previous, removed)
    if actual is not None:
        if not low <= actual <= high:
            raise ValueError("impossible loss")
        high = low = actual
    return {
        "previous": previous,
        "lost": [low, high],
        "possible_exact": [previous - high, previous - low + added],
    }


def totals(tag, family, arm):
    if tag == "primary":
        return load(Q65E.root / "results.json")["counts"][family]["whole"][arm]["exact"]
    u = load(Q65E.root / "undated.json")
    if family == "single":
        return u["authored"][arm]
    if family.endswith("_clean"):
        return u["clean"][family.removesuffix("_clean")][arm]
    return u["competitive"][family][arm]["exact"]


def run(primary, undated, weights):
    import torch

    torch.set_num_threads(1)
    head = Dated()
    gen = AllVerbs(Generator(weights))
    picks = load(primary / "picks.json")
    menus = load(primary / "menu.json")
    captions = load(primary / "captions.json")
    result = {
        "scope": "Diagnostic single-event generation. No new keys, reranking, directional bounds or delivery.",
        "inputs": {
            "quantity.npz": sha(ROOT / "quantity.npz"),
            "panel.json": sha(primary / "panel.json"),
        },
    }
    for tag, folder in (("primary", primary), ("undated", undated)):
        rows = load(primary / "panel.json")
        if tag == "undated":
            for r in rows:
                if r["type"] in ("request", "agenda"):
                    r["text"] = (
                        r["text"]
                        .replace(" on Monday afternoon.", ".")
                        .replace(" on Saturday.", ".")
                    )
        texts = sorted((r["text"] for r in rows), key=digest)
        manifest = {}
        vectors = _batches(folder / "vectors", "source", texts, manifest)
        hashes = {
            s.split()[1]: s.split()[0]
            for s in (folder / "SHA256SUMS").read_text().splitlines()
            if s
        }
        if any(hashes["vectors/" + k + ".f32"] != v[1] for k, v in manifest.items()):
            raise ValueError("input drift")
        result["inputs"][tag] = manifest
        source = dict(zip(texts, vectors, strict=True))
        stats = defaultdict(Counter)
        for r in rows:
            family = r["type"]
            if family not in ("request", "agenda", "single"):
                continue
            if r.get("view") == "clean":
                family += "_clean"
            text = r["text"]
            row = source[text]
            proposal = gen.propose(row)
            options = proposal["options"] if proposal["route"] == "event" else []
            count = head.read(row)["count"][0]
            key = digest(text)
            if tag == "primary" and [o["text"] for o in options] != [
                captions[j] for j in menus[key]
            ]:
                raise ValueError("not the archived menu")
            frames = [o["frame"] for o in options]
            if frames and (len(frames) != 29 or len({f["count"] for f in frames}) != 1):
                raise ValueError("expected one shared quantity")
            (gold,) = r["facts"]
            for width, arm in ((9, "nine"), (29, "q65e")):
                c = stats[(family, arm)]
                old = gold in frames[:width]
                new = any(dict(f, count=count) == gold for f in frames[:width])
                c.update(
                    n=1,
                    routed=int(bool(frames)),
                    before_count=int(
                        bool(frames) and frames[0]["count"] == gold["count"]
                    ),
                    after_count=int(bool(frames) and count == gold["count"]),
                    old_menu=int(old),
                    new_menu=int(new),
                    removed=int(old and not new),
                    added=int(new and not old),
                )
                if tag == "primary":
                    correct = (
                        bool(frames)
                        and frames[picks[key][Q65E.arms.index(arm)]] == gold
                    )
                    c.update(correct=int(correct), broken=int(correct and not new))
        groups = defaultdict(dict)
        for (family, arm), c in stats.items():
            previous = totals(tag, family, arm)
            if tag == "primary" and previous != c.pop("correct"):
                raise ValueError("selector recount")
            broken = c.pop("broken", None)
            groups[family][arm] = {
                **c,
                **bounds(previous, c["old_menu"], c["removed"], c["added"], broken),
            }
        result[tag] = dict(groups)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("primary", "undated", "weights"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run(args.primary, args.undated, args.weights)
    if args.output:
        if args.output.exists():
            raise FileExistsError(args.output)
        save(args.output, report)
    elif report != load(ROOT / "preservation.json"):
        raise ValueError("preservation drift")
