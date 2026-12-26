"""Q54 feedback on both endpoints. Prepare, freeze returns, then join the labels."""

import hashlib
import sys
from pathlib import Path

import numpy as np
import torch
from q53_adapt import spans
from q53_data import load, rows, save, sha, vectors
from q53_model import LABELS, judge
from q54_data import TEST, D, panel, read, triplet
from q54_decoder import decode, metrics, tokens, unit
from q54_feedback import Beam, choose
from q54_freeze import key, models
from q54_model import classify

ARMS = ("source", "greedy", "beam", "feedback")
BATCH = 180


def validate(root):
    for f, h in load(D / "decoder-results.json")["files"].items():
        if sha(root / f) != h:
            raise ValueError(f)
    if sha(root / "beam.json") != load(D / "judgment-plan.json")["beam_sha256"]:
        raise ValueError("wrong frozen proposals")


def inputs(old, root):
    validate(root)
    test = {r["source"] for r in load(root / "decoder-rows.json")}
    sick = [
        (p, h, y) for _, p, h, y, *_ in rows(old)["sick"] if p in test and h in test
    ]
    authored = [
        (p, h, i)
        for name in TEST
        for r in panel(name)
        for i, (p, h) in enumerate(triplet(r))
    ]
    bank = vectors(old, "s")
    for name in TEST:
        bank.update(read(root, name))
    assert len(sick) == 74 and len(authored) == 324
    return {"sick": sick, "authored": authored}, bank


def unique(pairs):
    return sorted(
        {s for p, h, _ in pairs for s in [p, h]},
        key=lambda s: hashlib.sha256(s.encode()).digest(),
    )


def planned(groups, root):
    existing = {s for _, ss in load(root / "beam.json") for s in ss}
    required = {t for _, ss in groups for s in ss for t in [s, *spans(s)]}
    return sorted(required - existing)


def prepare(old, root):
    torch.set_num_threads(1)
    panels, bank = inputs(old, root)
    texts = [s for pairs in panels.values() for s in unique(pairs)]
    assert len(set(texts)) == len(texts) == 540
    x = np.stack([bank[t] for t in texts])
    model = Beam(root / "decoder.npz")
    groups = []
    for a, b in zip(x, decode(root / "decoder.npz", x), strict=True):
        current = model(a)
        groups.append([current[0], list(dict.fromkeys([b, *current]))])
    known = {r["source"]: r["decoded"] for r in load(root / "decoder-rows.json")}
    known.update(load(root / "caption-map.json"))
    assert all(known[t] == g[0] for t, (_, g) in zip(texts, groups, strict=True))
    assert groups[108:172] == load(root / "beam.json")[128:]
    save(root / "pair-beam.json", groups)
    new = planned(groups, root)
    for j in range(0, len(new), BATCH):
        save(root / f"return{j}.json", new[j : j + BATCH])
    print(len(texts), len(new), sha(root / "pair-beam.json"))


def cache(root, groups):
    data = {}
    digests = {}

    def read_batch(tag, required):
        path = root / (tag + ".json")
        if load(path) != required:
            raise ValueError("bad embedding inventory")
        f = path.with_suffix(".f32")
        digest = [sha(path), sha(f)]
        arr = np.fromfile(f, "<f4").reshape(len(required), 1024)
        unit(arr)
        data.update(zip(required, arr, strict=True))
        return digest

    frozen = load(root / "feedback.json")
    if frozen["proposal_sha"] != sha(root / "beam.json"):
        raise ValueError("beam")
    existing = sorted({s for _, ss in load(root / "beam.json") for s in ss})
    for j in range(0, len(existing), 160):
        tag = f"loop{j}"
        if read_batch(tag, existing[j : j + 160]) != frozen["batches"][tag]:
            raise ValueError("changed feedback cache")
    new = planned(groups, root)
    for j in range(0, len(new), BATCH):
        tag = f"return{j}"
        digests[tag] = read_batch(tag, new[j : j + BATCH])
    return data, digests


def freeze(old, root):
    panels, bank = inputs(old, root)
    groups = load(root / "pair-beam.json")
    data, digests = cache(root, groups)
    selected = []
    for s, (top, options) in zip(
        [s for pairs in panels.values() for s in unique(pairs)], groups, strict=True
    ):
        result = choose(bank[s], options, [data[t] for t in options])
        selected.append([options[0], top, result["caption"]])
    assert [s[-1] for s in selected[108:172]] == [
        d["caption"] for d in load(root / "chosen.json")[128:]
    ]
    save(root / "pair-chosen.json", selected)
    save(
        root / "return-seal.json",
        {
            "proposals": sha(root / "pair-beam.json"),
            "chosen": sha(root / "pair-chosen.json"),
            "original_cache": sha(root / "feedback.json"),
            "batches": digests,
            "unique_with_windows": len(data),
            "additional_rows": len(planned(groups, root)),
        },
    )


def components(pairs):
    """Share one bootstrap draw across all rows connected through a source text."""
    parent = {}

    def root(t):
        parent.setdefault(t, t)
        while t != parent[t]:
            parent[t] = parent[parent[t]]
            t = parent[t]
        return t

    for p, h, _ in pairs:
        parent[root(p)] = root(h)
    labels = [root(p) for p, _, _ in pairs]
    return np.unique(labels, return_inverse=True)[1]


def paired(delta, groups):
    """Ratio of sums after resampling connected components with replacement."""
    sums = np.bincount(groups, weights=delta)
    counts = np.bincount(groups)
    rng = np.random.default_rng(5403)
    samples = rng.integers(len(sums), size=(10000, len(sums)))
    means = sums[samples].sum(1) / counts[samples].sum(1)
    return {
        "gain": float(np.mean(delta)),
        "ci": np.quantile(means, [0.025, 0.975]).tolist(),
    }


def judgment_stats(predictions, y, clusters):
    src, greedy, _, final = predictions
    stats = {}
    original = src == y
    for arm, out in zip(ARMS, predictions, strict=True):
        correct = out == y
        stats[arm] = {
            "agreement": int(sum(src == out)),
            "gold": int(sum(correct)),
            "original_right_lost": int(sum(original & ~correct)),
            "original_wrong_repaired": int(sum(~original & correct)),
            "gold_confusion": np.bincount(3 * y + out, minlength=9)
            .reshape(3, 3)
            .tolist(),
            "decision_transitions": np.bincount(3 * src + out, minlength=9)
            .reshape(3, 3)
            .tolist(),
        }
    for name, other in zip(("greedy", "beam"), predictions[1:3], strict=True):
        diff = {}
        for metric, target in (("agreement", src), ("gold", y)):
            delta = (final == target).astype(int) - (other == target).astype(int)
            diff[metric] = {
                **paired(delta, clusters),
                "rescues": int((delta > 0).sum()),
                "losses": int((delta < 0).sum()),
            }
        stats["feedback_vs_" + name] = diff
    stats["changed_from_greedy"] = int((greedy != final).sum())
    return stats


def reconstruction(original, output, bank, data, origin=False):
    def cue(s):
        return bool(
            set(tokens(s))
            & {"no", "not", "never", "nothing", "nobody", "none", "neither"}
        )

    ref = np.array(list(map(cue, original)))
    hyp = np.array(list(map(cue, output)))
    result = metrics(original, output, set())
    x = unit(np.stack([bank[t] for t in original]))
    other = bank if origin else data
    z = unit(np.stack([other[t] for t in output]))
    cos = np.sum(x * z, axis=1)
    return {
        "exact": result["exact"],
        "token_f1": result["mean_token_f1"],
        "normalized": result["normalized"],
        "mean_cosine": float(cos.mean()),
        "above_90": int((cos >= 0.9).sum()),
        "above_90_inexact": int(
            ((cos >= 0.9) & (np.array(output) != np.array(original))).sum()
        ),
        "cue_drops": int((ref & ~hyp).sum()),
        "cue_additions": int((~ref & hyp).sum()),
    }


def run(old, root):
    panels, bank = inputs(old, root)
    seal = load(root / "return-seal.json")
    for k, f in [
        ("proposals", "pair-beam"),
        ("chosen", "pair-chosen"),
        ("original_cache", "feedback"),
    ]:
        if seal[k] != sha(root / (f + ".json")):
            raise ValueError("changed " + k)
    groups = load(root / "pair-beam.json")
    data, batches = cache(root, groups)
    if seal["batches"] != batches:
        raise ValueError("changed embeddings")
    selected = load(root / "pair-chosen.json")
    calls = load(root / "calls.json")
    if sha(root / "calls.json") != load(D / "seal.json")["calls"]:
        raise ValueError("Q54 source calls")
    hybrid, fits = models(old, root)
    offset = 0
    results = {}
    decisions = {}
    for name, pairs in panels.items():
        source = unique(pairs)
        cut = slice(offset, offset + len(source))
        offset += len(source)
        eligible = {s for s, (_, g) in zip(source, groups[cut], strict=True) if s in g}
        returned = [source, *map(list, zip(*selected[cut], strict=True))]
        clusters = components(pairs)
        out = {
            "n": len(pairs),
            "components": int(clusters.max() + 1),
            "texts": len(source),
            "available": len(eligible),
            "pair_ceiling": sum(p in eligible and h in eligible for p, h, _ in pairs),
        }
        y = np.array([label for _, _, label in pairs])
        matrix = []
        for arm, sentences in zip(ARMS, returned, strict=True):
            mapping = dict(zip(source, sentences, strict=True))
            ref = bank if arm == "source" else data
            pred = []
            for a, b, _ in pairs:
                p, h = mapping[a], mapping[b]
                if name == "sick":
                    label = judge(p, h, ref[p], ref[h], hybrid)["prediction"]
                else:
                    label = classify(p, h, ref, hybrid, fits["contrast"])["prediction"]
                pred.append(LABELS.index(label))
                if (
                    name == "authored"
                    and arm == "source"
                    and pred[-1] != np.argmax(calls[key(a, b)]["contrast"])
                ):
                    raise ValueError("source decision mismatch")
            matrix.append(pred)
            out[arm] = reconstruction(source, sentences, bank, data, arm == "source")
            out[arm]["both_exact"] = sum(
                mapping[p] == p and mapping[h] == h for p, h, _ in pairs
            )
        matrix = np.asarray(matrix)
        stats = judgment_stats(matrix, y, clusters)
        for k, v in stats.items():
            if k in ARMS:
                out[k].update(v)
            else:
                out[k] = v
        results[name] = out
        decisions[name] = [
            {
                "group": int(c),
                "gold": int(target),
                **dict(zip(ARMS, pred.tolist(), strict=True)),
            }
            for c, target, pred in zip(clusters, y, matrix.T, strict=True)
        ]
        print(
            name, len(pairs), out["components"], out["available"], out["pair_ceiling"]
        )
        for arm in ARMS:
            print(
                arm,
                *(
                    out[arm][m]
                    for m in [
                        "exact",
                        "token_f1",
                        "mean_cosine",
                        "both_exact",
                        "agreement",
                        "gold",
                        "original_right_lost",
                        "original_wrong_repaired",
                    ]
                ),
            )
        print(out["feedback_vs_greedy"])
    if offset != len(selected):
        raise ValueError("misaligned data")
    save(root / "judgments.json", results)
    save(root / "decision-rows.json", decisions)


if __name__ == "__main__":
    {"prepare": prepare, "freeze": freeze, "score": run}[sys.argv[1]](
        *map(Path, sys.argv[2:])
    )
