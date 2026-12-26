"""Independent Q54 feedback recount on the fixed 128 + 64 sources.

Run python tools/rbf-field/q54_feedback_check.py work53 work54.
Uses no training, decoding, scorer or network calls. Reads raw rows and prints
only aggregate metrics. Compares any available choice logs and reports.
"""

import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import fmean

import numpy as np
from q53_data import HERE, load, sha
from q53_data import D as Q53

Q54 = Q53.parent / "q54"
BEAM = "7fb9a5ce08cb555fe1d75239cb3f8bdf52ed5919c927457844146da565f683c7"
CAPTIONS = "eef49ffa8d56dc27edf7d170e783acc5a66a85f88a705256c6a605113bff2190"
NEGATION = {"no", "not", "never", "neither", "nothing", "nobody", "none"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def batch(root, tag, expected):
    prompts, data = root / f"{tag}.json", root / f"{tag}.f32"
    if expected is not None:
        require([sha(prompts), sha(data)] == expected, f"bad digest for {tag}")
    keys = load(prompts)
    raw = np.fromfile(data, "<f4").reshape(len(keys), 1024).astype(np.float64)
    lengths = np.linalg.norm(raw, axis=1)
    require(
        np.all(np.isfinite(lengths) & (lengths > 1e-8)), f"invalid vectors in {tag}"
    )
    return dict(zip(keys, raw, strict=True))


def order(s):
    return hashlib.sha256(s.encode()).digest()


def references(old, root):
    plan = load(Q54 / "decoder-plan.json")
    for field, path in [
        ("inventory_sha256", Q53 / "inventory.json"),
        ("seal_sha256", Q53 / "seal.json"),
        ("data_code_sha256", HERE / "q53_data.py"),
        ("code_sha256", HERE / "q54_decoder.py"),
    ]:
        require(sha(path) == plan[field], f"changed {path.name}")
    locked = load(Q54 / "decoder-results.json")["files"]
    require(
        sha(Q54 / "decoder-plan.json") == locked["decoder-plan.json"],
        "decoder plan mismatch",
    )
    for f, digest in [
        ("decoder.npz", locked["decoder.npz"]),
        ("decoder-rows.json", locked["decoder-rows.json"]),
        ("beam.json", BEAM),
        ("caption-map.json", CAPTIONS),
    ]:
        require(sha(root / f) == digest, f"changed {f}")
    sick = load(root / "decoder-rows.json")
    held = sorted({r["source"] for r in sick}, key=order)
    require(
        len(held) == 1032
        and hashlib.sha256("\n".join(held).encode()).hexdigest() == plan["test_sha256"],
        "held-out split",
    )
    require(held == [r["source"] for r in sick], "held-out order")
    authored = {
        r[k]
        for name in ("natural", "counter")
        for r in load(HERE / f"q54_{name}.json")
        for k in ("claim", "support", "conflict", "missing")
    }
    generated = load(root / "caption-map.json")
    require(len(authored) == 432 and authored == set(generated), "authored population")
    truth = held[128:256] + sorted(authored, key=order)[:64]
    generated.update({r["source"]: r["decoded"] for r in sick})
    require(len(set(truth)) == 192, "duplicate source")
    files = load(Q53 / "seal.json")["files"]
    bank = {}
    for tag, (digest, count) in load(Q53 / "inventory.json")["batches"].items():
        if tag.startswith("s"):
            rows = batch(old, tag, [digest, files[tag + ".f32"]])
            require(len(rows) == count, f"row count {tag}")
            bank.update(rows)
    for tag, expected in load(Q54 / "seal.json")["inputs"].items():
        if tag.startswith(("counter", "natural")):
            bank.update(batch(root, tag, expected))
    return truth, generated, bank


def metrics(truth, decoded):
    exact = changed = 0
    overlap = []
    for ref, guess in zip(truth, decoded, strict=True):
        a, b = (
            Counter(re.findall(r"\w+(?:[-']\w+)*|[^\s\w]", s.casefold()))
            for s in (ref, guess)
        )
        overlap.append(2 * sum(min(a[t], b[t]) for t in a) / (a.total() + b.total()))
        exact += ref == guess
        changed += NEGATION.isdisjoint(a) != NEGATION.isdisjoint(b)
    return {"exact": exact, "f1": fmean(overlap), "cue_changes": changed}


def summary(rows):
    truth, greedy, top, final, available, cosine = zip(*rows, strict=True)
    return {
        "n": len(rows),
        "greedy": metrics(truth, greedy),
        "beam": metrics(truth, top),
        "feedback": metrics(truth, final),
        "available": sum(available),
        "rescued": sum(
            g != t == f for t, g, f in zip(truth, greedy, final, strict=True)
        ),
        "lost": sum(g == t != f for t, g, f in zip(truth, greedy, final, strict=True)),
        "mean_cosine": fmean(cosine),
    }


def compare(expected, actual, path):
    if isinstance(expected, dict):
        require(
            isinstance(actual, dict) and expected.keys() <= actual.keys(),
            f"missing field in {path}",
        )
        for k, v in expected.items():
            compare(v, actual[k], path + "." + k)
    elif isinstance(expected, float):
        require(
            math.isclose(expected, actual, rel_tol=0, abs_tol=1e-12),
            f"mismatch at {path}",
        )
    else:
        require(expected == actual, f"mismatch at {path}")


def check(old, root):
    truth, greedy, bank = references(old, root)
    groups = load(root / "beam.json")
    flat = [s for _, group in groups for s in group]
    prompts = sorted(set(flat))
    require(len(flat) == 1580 and len(prompts) == 1575, "hypothesis inventory")
    embedded = {}
    hashes = {}
    for start in range(0, len(prompts), 160):
        tag = f"loop{start}"
        rows = batch(root, tag, None)
        require(list(rows) == prompts[start : start + 160], "prompt order " + tag)
        hashes[tag] = [sha(root / f"{tag}.{suffix}") for suffix in ("json", "f32")]
        embedded.update(rows)
    rows = []
    chosen_path = root / "chosen.json"
    chosen = load(chosen_path) if chosen_path.exists() else None
    if chosen is not None:
        require(len(chosen) == len(truth), "choice count")
    for i, (ref, (top, group)) in enumerate(zip(truth, groups, strict=True)):
        require(
            1 <= len(group) <= 9
            and len(set(group)) == len(group)
            and top in group
            and greedy[ref] == group[0],
            f"group {i}",
        )
        x = bank[ref]
        scores = []
        for candidate in group:
            y = embedded[candidate]
            scores.append(float((x @ y) / (np.linalg.norm(x) * np.linalg.norm(y))))
        j = scores.index(max(scores))
        rows.append((ref, group[0], top, group[j], ref in group, scores[j]))
        if chosen is not None:
            compare(
                {
                    "caption": group[j],
                    "index": j,
                    "cosine": scores[j],
                    "candidates": len(group),
                    "verified": False,
                },
                chosen[i],
                f"choice {i}",
            )
    result = {
        "captions": summary(rows[:128]),
        "authored": summary(rows[128:]),
        "hypotheses": len(flat),
        "unique": len(prompts),
        "proposal_sha": BEAM,
        "batches": hashes,
    }
    if chosen is not None:
        result["chosen_sha"] = sha(chosen_path)
    checked = []
    for location in (root, Q54):
        report = location / "feedback.json"
        if report.exists():
            compare(result, load(report), str(report))
            checked.append(location.name)
    return {
        **result,
        "verified_choices": len(chosen) if chosen is not None else 0,
        "reports_checked": checked,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            check(Path(sys.argv[1]), Path(sys.argv[2])), allow_nan=False, indent=2
        )
    )
