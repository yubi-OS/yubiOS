"""Recheck two shortcuts in Q56v and optionally search the archived embeddings.

Usage from PR 342 or the extracted ssm-q56-validation-replay directory
    python SSM-Q57-audit.py
    python SSM-Q57-audit.py --vectors work56v

The optional section uses NumPy. No fitting, API calls, labels in retrieval,
file writes or changes to the selector. Outputs are retrospective controls.
"""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

DIGESTS = {
    "rows.json": "ec0efe73925182f58692a5c961ed85fe6b6c74731dedb688c966bcd9b35ef3c9",
    "choices.json": "06981d9f2559cd1ad4eaf928616ea0cb43aa696c157af51fafedc87a6ab062d1",
    "pairs.json": "185348189aa314243c2acaa6d9a0fd8d07a8bc111683defc2fdb5f6c0751546c",
    "lists.json": "f971eaba2d5cd5714153853e58b820d5b70b3f52e1cf15ee189c27af7465a788",
}


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected input bytes in {path}")
    return data


def key(row):
    return sha256(row["text"].encode("utf-8")).hexdigest()


def signed_margins(row, choice):
    """Gold-aligned diagnostic only, never used in the search or the selector.

    Every list here contains one unordered pair. Its two orientations have
    opposite constant adjustments J - cosine. That recovers the two groups
    without the private generator. The four Q55b templates identify the
    selected actor by the final name after 'by', otherwise the first token.
    """
    delta = [s - c for s, c in zip(choice["score"], choice["cos"], strict=True)]
    a = max(delta)
    if a <= 0 or min(delta) >= 0 or any(abs(abs(x) - a) > 1e-12 for x in delta):
        raise ValueError("Expected nonzero opposite adjustments")
    pos = choice["q56"]
    tokens = re.findall(r"\w+", row["q56"])
    actor = tokens[-1] if "by" in tokens else tokens[0]
    if actor not in (row["gold"]["actor"], row["gold"]["recipient"]):
        raise ValueError("Unexpected Q55b template")
    sign = 1 if actor == row["gold"]["actor"] else -1
    gold = [(x * delta[pos] * sign > 0) for x in delta]

    def margin(scores):
        return max(s for s, g in zip(scores, gold) if g) - max(
            s for s, g in zip(scores, gold) if not g
        )

    values = {method: margin(choice[method]) for method in ("cos", "score")}
    if abs(values["score"] - sign * choice["gap"]) > 1e-12:
        raise ValueError("Unexpected margin")
    return values


def gain_control(panel, rows, choices):
    from statistics import fmean

    blocks = [
        [signed_margins(rows[i], choices[key(rows[i])]) for i in entry["ids"]]
        for entry in panel["records"]
    ]
    output = {}
    for method, label in (("cos", "cosine"), ("score", "q56")):
        signal = [(p[method] + q[method]) / 2 for p, q in blocks]
        imbalance = [abs(p[method] - q[method]) / 2 for p, q in blocks]
        count = sum(s > b for s, b in zip(signal, imbalance))
        if count != panel[label]["both_roles"]:
            raise ValueError("Pair successes changed")
        output[label] = {
            "mean_signal": fmean(signal),
            "mean_abs_imbalance": fmean(imbalance),
            "positive_signal": sum(s > 0 for s in signal),
            "both_roles": count,
        }
    for metric in ("mean_signal", "mean_abs_imbalance"):
        output["ratio_" + metric] = output["q56"][metric] / output["cosine"][metric]
    return output


def pair_control(records, expected, rows, choices):
    result = {
        "pairs": len(records),
        "designed_relation_hits": 0,
        "unchanged_pairs": 0,
        "ties": 0,
        "equal_token_bags": 0,
        "positional_rule_hits": 0,
        "max_error": 0.0,
    }
    for rec in records:
        obs = [rows[i] for i in rec["ids"]]
        scores = [choices[key(r)] for r in obs]
        indices = rec["choices"]
        if indices["q56"] != [s["q56"] for s in scores]:
            raise ValueError("Unexpected independent choices")

        def value(relation, scores=scores, indices=indices):
            return sum(
                s["score"][i] for s, i in zip(scores, indices[relation], strict=True)
            )

        difference = value("same") - value("opposite")
        gap = min(s["gap"] for s in scores)
        result["max_error"] = max(result["max_error"], abs(abs(difference) - gap))
        if difference == 0:
            result["ties"] += 1
        else:
            rule = "same" if difference > 0 else "opposite"
            result["designed_relation_hits"] += int(rule == expected)
            result["unchanged_pairs"] += int(indices[rule] == indices["q56"])

        # Deliberately privileged text baseline. Never pass it to the vector reader.
        a, b = [re.findall("[a-z0-9]+", r["text"].lower()) for r in obs]
        result["equal_token_bags"] += int(sorted(a) == sorted(b))
        two = len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 2
        result["positional_rule_hits"] += int(two == (expected == "opposite"))
    return result


def retrieval(folder, lists, rows, pairs):
    import numpy as np

    # Q56v stored input batches in UTF-8 text hash order, 192 per batch.
    obs = sorted(rows.values(), key=key)
    arrays = []
    for start, block in ((0, obs[:192]), (192, obs[192:])):
        stem = f"source{start}"
        raw = checked(folder / (stem + ".f32"), lists["source"][stem][1])
        arrays.append(np.frombuffer(raw, dtype="<f4").reshape(len(block), 1024))
    x = np.concatenate(arrays).astype(np.float64)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    sim = x @ x.T
    np.fill_diagonal(sim, -np.inf)
    ranking = np.argsort(-sim, kind="stable", axis=1)
    if not np.all(np.isfinite(sim[np.arange(len(obs)), ranking[:, 0]])):
        raise ValueError("Missing nearest neighbor")

    # Only after ranking, join the benchmark counterpart and panel labels.
    ix = {r["id"]: k for k, r in enumerate(obs)}
    output = {}
    endpoints = set()
    for name in ("swaps", "paraphrases"):
        edges = [tuple(ix[i] for i in rec["ids"]) for rec in pairs[name]["records"]]
        cos = [sim[i, j] for i, j in edges]
        oriented = edges + [(j, i) for i, j in edges]
        endpoints.update(i for i, j in oriented)
        output[name] = {
            "queries": len(oriented),
            "exact_partner_top1": sum(int(ranking[i, 0] == j) for i, j in oriented),
            "exact_partner_top3": sum(int(j in ranking[i, :3]) for i, j in oriented),
            "mutual_top1_pairs": sum(
                int(ranking[i, 0] == j and ranking[j, 0] == i) for i, j in edges
            ),
            "pair_similarity_min_median_max": np.quantile(cos, [0, 0.5, 1]).tolist(),
        }
    singles = sorted(set(range(len(obs))) - endpoints)
    output["no_designed_partner"] = {
        "queries": len(singles),
        "best_similarity_min_median_max": np.quantile(
            sim[singles].max(axis=1), [0, 0.5, 1]
        ).tolist(),
    }
    output["factor_same_event_any_variant_top1"] = sum(
        int(
            obs[ranking[i, 0]]["panel"] == "factor"
            and r["group"] == obs[ranking[i, 0]]["group"]
        )
        for i, r in enumerate(obs)
        if r["panel"] == "factor"
    )
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("papers/data/rbf-field/q56v"))
    parser.add_argument(
        "--vectors", type=Path, help="Existing Q56v source .f32 directory"
    )
    args = parser.parse_args()
    data = {
        name: json.loads(checked(args.data / name, value))
        for name, value in DIGESTS.items()
    }
    rows = {r["id"]: r for r in data["rows.json"]}
    pairs = data["pairs.json"]
    result = {
        name: pair_control(pairs[name]["records"], rule, rows, data["choices.json"])
        for name, rule in (("swaps", "opposite"), ("paraphrases", "same"))
    }
    for name in ("swaps", "paraphrases"):
        result[name]["gain"] = gain_control(pairs[name], rows, data["choices.json"])
    if args.vectors:
        result["retrieval"] = retrieval(args.vectors, data["lists.json"], rows, pairs)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
