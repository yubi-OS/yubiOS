"""S15 post-lock audit on newly generated lists, without the first list as a bank.

Run after q57_cache.rank. The prepare command accepts an optional JSON list of
[source, index] choices and only stages unseen strings. With no choices it uses
the two best orientation readings of every evaluation report. Supplemental
vectors never enter the original competition. A partial list cannot establish
the actual argmax even if one available cosine is near one.
"""

import sys
from pathlib import Path

import numpy as np
import torch
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, parse
from q56_select import ANCHOR
from q56v_acquire import verify
from q57_cache import stream


def _locked(weights, root):
    torch.set_num_threads(1)
    selector = verify(weights)
    rank = load(root / "rank.json")
    lock = load(root / "lists.json")
    if (
        rank["lists"] != sha(root / "lists.json")
        or rank["picks"] != sha(root / "picks.json")
        or lock["proposals"] != sha(root / "proposals.json")
        or lock["weights"] != sha(weights / "direction.npz")
    ):
        raise ValueError("changed first-pass lock")
    cache, meta = stream(root, "feedback")
    if meta != rank["feedback"]:
        raise ValueError("changed first-pass returns")
    return selector, cache, load(root / "proposals.json")


def _possible(root, groups):
    """Use only test source strings and the frozen rankings, never gold fields."""
    design = load(root / "design.json")
    if design["worlds"] != sha(root / "worlds.json"):
        raise ValueError("changed source inventory")
    worlds = load(root / "worlds.json")
    texts = {
        row["text"]
        for wave in ("test", "replica")
        for pool in worlds[wave]
        for row in pool
    }
    picks = load(root / "picks.json")
    for text in sorted(texts, key=digest):
        k = digest(text)
        g = groups[k]
        p = picks[k]
        yield text, p["q56"]
        if g["route"] == "event":
            opts = g["options"]
            actor = opts[p["q56"]]["frame"]["actor"]
            opposite = [
                i for i, opt in enumerate(opts) if opt["frame"]["recipient"] == actor
            ]
            if opposite:
                yield text, max(opposite, key=lambda i: p["score"][i])


def _captions(groups, selected):
    out = []
    for text, index in selected:
        opts = groups[digest(text)]["options"]
        if not isinstance(index, (int, np.integer)) or not 0 <= index < len(opts):
            raise ValueError("index outside frozen proposal list")
        out.append(opts[index]["text"])
    return out


def _regenerate(weights, cache, captions):
    model = Generator(weights)
    return {s: model.propose(cache[s]) for s in sorted(set(captions), key=digest)}


def _missing(fresh, cache):
    return sorted(
        {o["text"] for g in fresh.values() for o in g["options"]} - set(cache),
        key=digest,
    )


def prepare(weights, root, selected=None):
    """Stage the supplemental union before obtaining any further embeddings."""
    _, cache, groups = _locked(weights, root)
    captions = _captions(
        groups, _possible(root, groups) if selected is None else selected
    )
    fresh = _regenerate(weights, cache, captions)
    missing = _missing(fresh, cache)
    if list(root.glob("reread[0-9]*.json")) and _manifest(root) != missing:
        raise ValueError("existing supplemental text inventory differs")
    batches(root, "reread", missing)
    summary = {
        "rank": sha(root / "rank.json"),
        "unique_captions": len(fresh),
        "lists_complete_before_purchase": sum(
            all(o["text"] in cache for o in g["options"]) for g in fresh.values()
        ),
        "missing": len(missing),
        "inventory": digest("\n".join(missing)),
    }
    save(root / "reread-plan.json", summary)
    return summary


def _manifest(root):
    files = sorted(root.glob("reread[0-9]*.json"), key=lambda f: int(f.stem[6:]))
    return [s for f in files for s in load(f)]


def _supplement(root, cache):
    if not (root / "reread0.json").exists():
        return {}
    plan = load(root / "reread-plan.json")
    strings = _manifest(root)
    if (
        plan["rank"] != sha(root / "rank.json")
        or plan["inventory"] != digest("\n".join(strings))
        or len(strings) != plan["missing"]
        or set(cache).intersection(strings)
    ):
        raise ValueError("supplemental inventory mismatch")
    if not any(root.glob("reread[0-9]*.f32")):
        return {}
    added, meta = stream(root, "reread")
    cache.update(added)
    return meta


def _compare(selector, cache, before, group):
    options = [o["text"] for o in group["options"]]
    complete = all(s in cache for s in options)
    result = None
    if complete:
        vectors = np.stack([cache[s] for s in options])
        result = selector.select(cache[before], group, vectors)
    after = result["caption"] if result else None
    f = parse(before)
    g = parse(after)
    same_roles = (
        f is not None
        and g is not None
        and all(f[k] == g[k] for k in ("actor", "recipient"))
    )
    bypass = bool(result and result["reason"] == "near-match")
    if bypass and result["cosine"] < ANCHOR:
        raise ValueError("invalid near-match bypass")
    return {
        "before": before,
        "after": after,
        "frame": g,
        "present": before in options,
        "fact_present": f is not None
        and any(o["frame"] == f for o in group["options"]),
        "complete": complete,
        "reason": result["reason"] if result else "incomplete",
        "bypass": bypass,
        "same_text": before == after,
        "same_roles": same_roles,
        "same_fact": f is not None and f == g,
    }


def audit(weights, root, selected, *, rows=False):
    """Compare outputs to the chosen captions, preserving input multiplicity.

    These are retention counts. A caller must independently join original gold
    facts to assess correctness. Incomplete lookups receive no retention credit.
    """
    selector, cache, groups = _locked(weights, root)
    captions = _captions(groups, selected)
    fresh = _regenerate(weights, cache, captions)
    initial = len(_missing(fresh, cache))
    meta = _supplement(root, cache)
    choices = {s: _compare(selector, cache, s, g) for s, g in fresh.items()}
    records = [choices[s] for s in captions]
    summary = {
        "mentions": len(records),
        "unique_captions": len(fresh),
        "extra_keys_needed": initial,
        "missing_keys": len(_missing(fresh, cache)),
        "supplement": meta,
        "present_but_incomplete": sum(
            r["present"] and not r["complete"] for r in records
        ),
        "present_but_changed": sum(
            r["present"] and r["complete"] and not r["same_text"] for r in records
        ),
        "failures": [
            i for i, r in enumerate(records) if not r["same_text"] and r["complete"]
        ],
        "unresolved": [i for i, r in enumerate(records) if not r["complete"]],
    }
    for field in (
        "present",
        "fact_present",
        "complete",
        "bypass",
        "same_text",
        "same_roles",
        "same_fact",
    ):
        summary[field] = sum(r[field] for r in records)
    if rows:
        summary["rows"] = records
    return summary


if __name__ == "__main__":
    if sys.argv[1] != "prepare":
        raise SystemExit("prepare WEIGHTS ROOT [SELECTIONS.json]")
    print(
        prepare(
            Path(sys.argv[2]),
            Path(sys.argv[3]),
            load(Path(sys.argv[4])) if len(sys.argv) > 4 else None,
        )
    )
