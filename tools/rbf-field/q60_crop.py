"""Post-lock Q60 source intervention. Re-embed only the transfer sentence.

The cropper never reads the target fields. The menu comes from the original
two-sentence report. A second proposal pass measures reach separately.
"""

import re
from collections import Counter
from pathlib import Path

import numpy as np
from nexus_panel import PART
from q53_data import load, sha
from q55_data import batches
from q55_frames import PAST, PEOPLE
from q55_freeze import digest
from q60_panel import ROOT

VERBS = set(PAST) | set(PAST.values()) | set(PART.values())
SIZES = {"q56": 9, "joint60": 9, "q56x": 13, "joint60x": 13}


def crop(text):
    """Keep a unique, intact sentence in the two-period report grammar."""
    sentences = re.split(r"(?<=\.) +", text)
    if len(sentences) != 2 or any(
        not re.fullmatch(r"[^.?!]+\.", s) for s in sentences
    ):
        raise ValueError("expected two declarative sentences")
    found = []
    for sentence in sentences:
        words = re.findall(r"\w+", sentence)
        names = [w for w in words if w in PEOPLE]
        if len(names) == len(set(names)) == 2 and VERBS.intersection(words):
            found.append(sentence)
    if len(found) != 1:
        raise ValueError("no unique transfer sentence")
    return found[0]


def screen(keys):
    sources, candidates = set(), set()
    for name in ("turn", "turn/relative", "q59", "q59/full", "q60", "q60/replica"):
        root = ROOT.parent / name
        sources.update(r["text"] for r in load(root / "panel.json"))
        if name in ("turn", "turn/relative", "q59"):
            for picks in load(root / "selected.json").values():
                candidates.update(picks.values())
        else:
            for menu in load(root / "menu.json").values():
                candidates.update(menu)
    return {
        "known_sources": len(sources),
        "known_public_candidates": len(candidates),
        "overlap": {
            "sources": len(sources.intersection(keys)),
            "available_public_candidates": len(candidates.intersection(keys)),
        },
        "screen": "exact text, 4 development and 2 Q60 panels. Q59 full and Q60 menus, earlier selected captions.",
    }


def inventory(folder):
    path = Path(folder) / "panel.json"
    panel = sha(path)
    if panel != load(path.with_name("audit.json"))["sha256"]:
        raise ValueError("panel drift")
    texts = [row["text"] for row in load(path)]
    mapping = {t: crop(t) for t in texts}
    keys = sorted(set(mapping.values()), key=digest)
    if not keys or len(keys) != len(texts):
        raise ValueError("empty or duplicate crops")
    lock = {
        "panel": panel,
        "count": len(keys),
        "keys": digest("\n".join(keys)),
        "pairs": digest(
            "\n".join(
                digest(t) + digest(mapping[t]) for t in sorted(mapping, key=digest)
            )
        ),
        **screen(keys),
        "scope": "Two known people and a transfer lexeme in exactly one sentence. Source text required. Hold original menu fixed.",
    }
    root = ROOT if len(keys) == 512 else ROOT / "replica"
    if lock != load(root / "crop-lock.json") or any(lock["overlap"].values()):
        raise ValueError("crop inventory drift")
    return mapping, keys, lock


def prepare(folder):
    _, keys, lock = inventory(folder)
    batches(Path(folder), "crop", keys)
    return lock


def score(root, indices, baseline_indices=None):
    """Compare both views on one encoder pass. Track drift from sealed choices."""
    from q60_score import N_DRAWS, contrast, counts, frame, read

    rows, menus, original, _ = read(root)
    n = len(rows)

    def decode(table):
        if table.keys() != SIZES.keys() or any(len(ix) != n for ix in table.values()):
            raise ValueError("missing crop selections")
        for arm, size in SIZES.items():
            if any(type(j) is not int or not 0 <= j < size for j in table[arm]):
                raise ValueError("selection outside menu")
        return {
            a: [m[j] for m, j in zip(menus, ix, strict=True)]
            for a, ix in table.items()
        }

    sealed = {a: [old[a] for old in original] for a in SIZES}
    before = sealed if baseline_indices is None else decode(baseline_indices)
    after = decode(indices)
    flags, arms, drift = {}, {}, {}
    for arm in SIZES:
        aligned = list(zip(sealed[arm], before[arm], strict=True))
        drift[arm] = {
            "caption_changes": sum(a != b for a, b in aligned),
            "frame_changes": sum(frame(a) != frame(b) for a, b in aligned),
        }
        for name, captions in ((arm, before[arm]), ("crop_" + arm, after[arm])):
            pred = [frame(s) for s in captions]
            flags[name] = {}
            for field, keys in (
                ("direction", ("actor", "recipient")),
                ("fact", tuple(rows[0]["gold"])),
                ("verb", ("verb",)),
                ("polarity", ("negative",)),
            ):
                flags[name][field] = np.array(
                    [
                        f is not None and all(f[k] == r["gold"][k] for k in keys)
                        for f, r in zip(pred, rows, strict=True)
                    ]
                )
            arms[name] = {k: counts(v) for k, v in flags[name].items()}
    samples = np.random.default_rng(606000 + n).integers(
        0, 8, (N_DRAWS, n // 16)
    ) + 8 * (np.arange(n // 16) // 8)
    pairs = [("crop_" + name, name) for name in SIZES]
    pairs.extend([("crop_joint60", "crop_q56"), ("crop_joint60x", "crop_q56x")])
    return {
        "baseline_vs_sealed": drift,
        "arms": arms,
        "comparisons": {
            a + "__" + b: {
                key: contrast(hits, flags[b][key], samples)
                for key, hits in flags[a].items()
            }
            for a, b in pairs
        },
    }


def _select(x, menu, bank, base, state):
    """The selectors see the new vector with the two original menu sizes."""
    from q60_head import predict
    from q60_score import frame

    options = [{"text": s, "frame": frame(s)} for s in menu]
    if len(options) != 13 or not all(o["frame"] for o in options):
        raise ValueError("expected full event menu")
    result = {}
    for size, suffix in ((9, ""), (13, "x")):
        proposal = {"route": "event", "options": options[:size]}
        vectors = np.stack([bank[s] for s in menu[:size]])
        result["q56" + suffix] = int(base.select(x, proposal, vectors)["index"])
        result["joint60" + suffix] = predict(
            state, x, proposal, vectors, expanded=size == 13
        )
    return result


def _changed(expected, actual, reacquired):
    if expected.keys() != actual.keys() or any(
        expected[k][0] != actual[k][0] for k in expected
    ):
        raise ValueError("changed batch texts")
    changed = sorted(k for k in actual if expected[k][1] != actual[k][1])
    if changed and not reacquired:
        raise ValueError("changed input vectors")
    return changed


def miss(gold, frames):
    """Distinguish absent individual values from an absent combination."""
    frames = [f for f in frames if f is not None]
    if not frames:
        return "non_event"
    if gold in frames:
        return None
    missing = [k for k in sorted(gold) if all(f[k] != gold[k] for f in frames)]
    return "+".join(missing) or "combination"


def availability(rows, verbs):
    result = {
        "gained": sum(a is not None and b is None for _, a, b in rows),
        "lost": sum(a is None and b is not None for _, a, b in rows),
        "misses": {},
        "missing_verbs": {},
    }
    for name, reasons in zip(
        ("sealed", "full", "cropped"), zip(*rows, strict=True), strict=True
    ):
        result[name] = reasons.count(None)
        result["misses"][name] = dict(Counter(v for v in reasons if v is not None))
        result["missing_verbs"][name] = dict(
            Counter(
                verb
                for verb, reason in zip(verbs, reasons, strict=True)
                if reason and "verb" in reason.split("+")
            )
        )
    return result


def report(folder, weights, *, reacquired=False):
    """Keep exact public text menus and weights. Pair both views on one cache.

    With reacquired=True, allow new CLS arrays for the same text batches, log
    every digest and recompute the full-report baseline. Never compare new
    cropped vectors to old baseline decisions when measuring the crop effect.
    """
    import torch
    from q55b_generate import Generator
    from q56v_acquire import verify
    from q57_cache import stream
    from q60_acquire import expand
    from q60_head import validate
    from q60_score import frame, read

    torch.set_num_threads(1)
    folder, weights = Path(folder), Path(weights)
    mapping, keys, lock = inventory(folder)
    root = ROOT if len(keys) == 512 else ROOT / "replica"
    rows, menus, _, _ = read(root)
    model = load(ROOT / "model.json")
    if (
        sha(folder / "q60.npz") != model["model"]
        or sha(weights / "direction.npz") != model["q56"]
    ):
        raise ValueError("reader drift")
    with np.load(folder / "q60.npz", allow_pickle=False) as f:
        state = dict(f)
    validate(state)
    base = verify(weights)
    generator = Generator(weights)
    vectors, receipts = stream(folder, "crop")
    expected = {
        k: v
        for k, v in load(root / "return-lock.json")["batches"].items()
        if k.startswith(("feedback", "expand"))
    }
    expected.update(load(root / "lists.json")["source"])
    full, actual = stream(folder, "source")
    bank = {}
    for tag in ("feedback", "expand"):
        data, meta = stream(folder, tag)
        actual.update(meta)
        bank.update(data)
    changed = _changed(expected, actual, reacquired)
    if (
        list(vectors) != keys
        or full.keys() != mapping.keys()
        or set(bank) != {s for m in menus for s in m}
    ):
        raise ValueError("input inventory changed")
    indices = {arm: [] for arm in SIZES}
    baseline = {arm: [] for arm in SIZES}
    reach = {tag: [] for tag in ("frozen", "expanded")}
    for row, menu in zip(rows, menus, strict=True):
        raw = full[row["text"]]
        x = vectors[mapping[row["text"]]]
        for arm, j in _select(raw, menu, bank, base, state).items():
            baseline[arm].append(j)
        for arm, j in _select(x, menu, bank, base, state).items():
            indices[arm].append(j)
        # Regenerated candidates never enter the fixed-menu selectors.
        fresh = [expand(generator.propose(v))["options"] for v in (raw, x)]
        for tag, size in (("frozen", 9), ("expanded", 13)):
            gold = row["gold"]
            reach[tag].append(
                (
                    miss(gold, map(frame, menu[:size])),
                    *(miss(gold, [o["frame"] for o in opts[:size]]) for opts in fresh),
                )
            )
    fixed = score(root, indices, baseline)
    if not changed and any(
        v["caption_changes"] for v in fixed["baseline_vs_sealed"].values()
    ):
        raise ValueError("unexpected baseline drift")
    verbs = [r["gold"]["verb"] for r in rows]
    return {
        "lock": lock,
        "reacquired": reacquired,
        "different_vector_batches": changed,
        "batches": {**actual, **receipts},
        "baseline_indices": baseline,
        "indices": indices,
        "fixed": fixed,
        "reach": {tag: availability(items, verbs) for tag, items in reach.items()},
    }
