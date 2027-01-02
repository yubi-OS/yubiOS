"""Post-hoc clock collisions and alternate acquisition, frozen Q57 settings.

Counts score the six fields on selected first-pass captions. No new label,
counterpart metadata or unpurchased context is used to choose a window.
"""

from collections import Counter, defaultdict
from pathlib import Path

from q53_data import HERE, load, sha
from q55_freeze import digest
from q55b_generate import parse
from q57_compare import _counts, _truth
from q57_decide import WAVES, options, purchase, read, vectors
from q57_gain import edge_scores, infer


def uncertain(n, edges, budget):
    """Buy disjoint complete pairs by descending native link variance."""
    if not 0 <= budget <= n:
        raise ValueError("invalid window budget")

    def priority(pair):
        p = edges[pair]["link"]
        return (-p * (1 - p), pair)

    order = sorted(edges, key=priority)
    bought = set()
    for pair in order:
        if len(bought) + 2 > budget:
            break
        if bought.isdisjoint(pair):
            bought.update(pair)
    if len(bought) != budget:
        raise ValueError("shortlist cannot fill budget with complete pairs")
    return sorted(bought)


def coarsen(notes):
    """Reuse the first observed stamp. Preserve missing context and copy evidence."""
    stamp = next((item[0] for item in notes if item is not None), None)
    return [None if item is None else (stamp, item[1]) for item in notes]


def _arms(pool, windows, anchors, index, model):
    choices = {}
    for name, rate in (("vector", 0), ("gain", 25), ("full", 100), ("shuffle", 25)):
        bought, notes = options(
            pool, windows, anchors, index, rate, shuffle=name == "shuffle"
        )
        choices[name] = bought, notes
        if name in ("full", "gain"):
            choices[name + "_shared"] = bought, coarsen(notes)
    edges = edge_scores(pool, choices["vector"][1], model)
    bought = uncertain(len(pool), edges, len(choices["gain"][0]))
    choices["uncertain"] = bought, purchase(pool, windows, anchors, bought)
    return choices


def run(root):
    root = Path(root)
    seal = load(root / "seal.json")
    for folder, hashes in ((HERE, seal["code"]), (root, seal["files"])):
        for name, digest_ in hashes.items():
            if sha(folder / name) != digest_:
                raise ValueError("changed " + name)
    sealed = load(root / "blind.json")
    fitted = load(root / "fit.json")
    model, settings = fitted["model"], fitted["settings"]
    data, src, anchors, groups, picks = read(root)
    results = {}
    for wave in WAVES:
        totals = defaultdict(Counter)
        for idx, rows in enumerate(data[wave]):
            pool, windows = vectors(rows, src, anchors, groups, picks)
            prior = sealed[wave][idx]
            for name, (bought, notes) in _arms(
                pool, windows, anchors, idx, model
            ).items():
                edges = edge_scores(pool, notes, model)
                selected, labels, _, _ = infer(
                    pool,
                    notes,
                    model,
                    edges,
                    shrink=settings["shrink"],
                    cut=settings["cut"],
                )
                if name in ("gain", "full", "shuffle", "vector"):
                    locked = prior["info"][name]
                    if (
                        labels != locked["labels"]
                        or bought != locked["bought"]
                        or selected != prior["arms"][name]
                    ):
                        raise ValueError("sealed comparison changed")
                hits = _counts(_truth(rows), labels)
                c = totals[name]
                c["true_links"] += hits["true"]
                c["false_links"] += hits["false"]
                c["actual_links"] += hits["true"] + hits["missed"]
                c["bought"] += len(bought)
                c["received"] += sum(note is not None for note in notes)
                for r, i in zip(rows, selected, strict=True):
                    caption = groups[digest(r["text"])]["options"][i]["text"]
                    c["facts"] += int(parse(caption) == r["gold"])
                    c["reports"] += 1
        results[wave] = {k: dict(v) for k, v in totals.items()}
    return results
