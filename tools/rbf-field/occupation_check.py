"""Independent NumPy audit of OMN-268 occupation choices, without outcome labels."""

import base64
import gzip
import hashlib
import json
import zlib
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
STUDY = DATA / "revisit/occupation"
MASK = (np.arange(16)[:, None] & (1 << np.arange(4))) != 0
PREFIX = [0, 1, 3, 7, 15]


def require(condition, name):
    if not condition:
        raise ValueError(f"Occupation audit mismatch at {name}")


def check_numbers(saved, expected, name):
    saved = np.asarray(saved, dtype=float)
    require(saved.shape == expected.shape, name)
    require(np.all(np.isfinite(saved)), name)
    require(np.allclose(saved, expected, rtol=2e-11, atol=2e-13), name)


def read(path):
    return json.loads(path.read_bytes())


def ratings(name):
    meta = read(DATA / f"quaternary/{name}.json")
    raw = zlib.decompress(base64.b64decode(meta["data"], validate=True))
    require(hashlib.sha256(raw).hexdigest() == meta["sha256"], name)
    return np.frombuffer(raw, dtype="<u2").reshape(872, 76, 2)


def unit(v):
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def centered(matrix):
    return matrix - matrix.max(axis=1, keepdims=True)


def receivers(model):
    def view(index):
        meta = read(DATA / f"allocation/view{index}.json")
        require(meta["column"] == index, "caption order")
        return unit(
            np.array(
                [
                    np.frombuffer(base64.b64decode(v, validate=True), dtype="<f4")
                    for v in meta["f32le"]
                ],
                dtype=float,
            )
        )

    require(
        [r[0] for r in read(DATA / "allocation/anchors.json")] == model["classes"],
        "caption classes",
    )
    headings = view(1)
    for channel, col in [("activity", 3), ("noun", 2)]:
        cosine = view(col) @ headings.T
        saved = model["receiver"][channel]
        check_numbers(saved["gaps"], centered(cosine), channel)
        require(saved["winner"] == cosine.argmax(axis=1).tolist(), channel)


def geometry(vectors, train, held, membership):
    """Normalized RBF class sums. Fit the scale on distinct train pairs only."""
    x = unit(vectors.astype(float))
    refs = x[train]
    dist = 2 - 2 * refs @ refs.T
    gamma = 2 / np.median(dist[np.tril_indices(len(train), k=-1)])
    norms = np.sqrt(np.diag(membership.T @ np.exp(-gamma * dist) @ membership))
    cosine = x[held] @ refs.T
    scores = (np.exp(2 * gamma * (cosine - 1)) @ membership / norms) ** 20
    return centered(cosine), scores / scores.sum(axis=1, keepdims=True)


def paired_tables(bits, membership, model):
    """Reconstruct the matching from class-centered sufficient statistics."""
    sizes = membership.sum(axis=0)
    counts = bits.T @ membership
    rates = (counts + 1) / (sizes + 2)
    check_numbers(model["rates"], rates, "reference frequencies")
    groups = [bits[g] for g in membership.T.astype(bool)]
    pairs = np.stack([b.T @ b for b in groups], axis=-1)
    cov = (pairs - counts[:, None] * counts[None, :] / sizes).sum(axis=2)
    scale = np.sqrt(np.outer(cov.diagonal(), cov.diagonal()))
    match = np.full(76, -1)
    condition = np.zeros((76, 2, len(groups)))
    edges = [
        (j, k)
        for j, k in zip(*np.tril_indices(76, k=-1))
        if scale[j, k] > 0 and abs(cov[j, k]) > 1e-12
    ]
    for j, k in sorted(edges, key=lambda e: -abs(cov[e]) / scale[e]):
        if match[j] != -1 or match[k] != -1:
            continue
        match[j], match[k] = k, j
        joint = ((pairs[j, k] + 0.5) / (sizes + 2) + rates[j] * rates[k]) / 2
        for i, other in [(j, k), (k, j)]:
            condition[i, 0] = (rates[other] - joint) / (1 - rates[i])
            condition[i, 1] = joint / rates[i]
            check_numbers(model["joint"][i], joint, f"joint {i}")
            check_numbers(model["conditional"][i], condition[i], f"conditionals {i}")
    require(model["mate"] == match.tolist(), "field pairing")
    return rates, match, condition


def posteriors(prior, fields, yes, tables):
    """Evaluate all subsets at once. Only condition on a mate present in that mask."""
    rates, match, conditional = tables
    mass = np.tile(prior, (16, 1))
    for k, j in enumerate(fields):
        p = np.tile(rates[j], (16, 1))
        if match[j] in fields[:k]:
            h = fields.index(match[j])
            p[MASK[:, h]] = conditional[fields[h], int(yes[h])]
        mass[MASK[:, k]] *= (p if yes[k] else 1 - p)[MASK[:, k]]
    return mass / mass.sum(axis=1, keepdims=True)


def level_tables(ratings, membership, model):
    """Independent class-conditional bit probabilities and Gaussian locations."""
    valid = ratings != 65535
    values = np.where(valid, ratings / 100, 0)
    totals = valid.sum(axis=0).clip(min=1)
    centers = values.sum(axis=0) / totals
    variance = np.maximum(0.25, (valid * (values - centers) ** 2).sum(axis=0) / totals)
    counts = valid.T @ membership
    rates = (1 + (values >= 4).T @ membership) / (counts + 2)
    means = (values.T @ membership + 2 * centers[:, None]) / (counts + 2)
    check_numbers([r["center"] for r in model["level"]], centers, "Level centers")
    check_numbers([r["variance"] for r in model["level"]], variance, "Level variances")
    for name, values in [("count", counts), ("rate", rates), ("mean", means)]:
        check_numbers(
            [[s[name] for s in r["stats"]] for r in model["level"]],
            values,
            "Level " + name,
        )
    return rates, means, variance


def entropy(a):
    return -(a * np.log(a) + (1 - a) * np.log1p(-a))


def check_purchases(arm, fields, yes, post, control, tables, offers):
    rates, match, conditional = tables
    law = rates.copy()
    stop = 4
    for k, j in enumerate(fields):
        p = post[PREFIX[k]]
        positive = p * law
        gain = positive.max(axis=1) + (p - positive).max(axis=1) - p.max()
        if arm == "control":
            values = -np.argsort(control).astype(float)
        elif arm == "gain":
            values = gain
        else:
            values = entropy(law @ p) - entropy(law) @ p
        available = np.ones(76, dtype=bool)
        available[fields[:k]] = False
        require(
            [x is not None for x in offers[k]] == available.tolist(), "offer inventory"
        )
        logged = np.array(offers[k], dtype=float)[available]
        # The offer ledger is rounded to ten decimal places.
        require(
            np.allclose(logged, values[available], atol=5.1e-11, rtol=0),
            f"{arm} offer values",
        )
        best = -np.inf
        choice = -1
        for field in np.flatnonzero(available):
            if values[field] > best + 1e-12:
                choice, best = field, values[field]
        require(choice == j, f"{arm} purchase")
        if gain[available].max() <= 0.005 + 1e-12:
            stop = min(stop, k)
        if match[j] != -1:
            law[match[j]] = conditional[j, int(yes[k])]
    return PREFIX[stop]


def project(score, winners):
    legal = np.unique(winners)
    return int(legal[score[legal].argmax()])


def check_schedule(row, arm, trace, source, prior, control, tables, levels):
    paid = trace["paid"]
    require(
        len(paid) == 4 and all(type(j) is int and 0 < abs(j) <= 76 for j in paid),
        "paid coordinates",
    )
    fields = [abs(j) - 1 for j in paid]
    require(len(set(fields)) == 4, "repeated field")
    yes = [j > 0 for j in paid]
    im = source[row, fields, 0]
    require((im != 65535).all() and (im >= 300).tolist() == yes, "Importance")
    lv = [None if v == 65535 else int(v) for v in source[row, fields[:2], 1]]
    require(trace["levels"] == lv, "Level")
    post = posteriors(prior, fields, yes, tables)
    winners = post.argmax(axis=1)
    require(winners.tolist() == trace["winners"], "paid subset winners")
    require(len(trace["offers"]) == 4, "offer count")
    stop = check_purchases(arm, fields, yes, post, control, tables, trace["offers"])
    require(trace["stopMask"] == stop, "stop mask")
    check_numbers(trace["mean"], post.mean(axis=0), "mean posterior")
    prefix = winners[PREFIX].tolist()
    expected = {
        "full": prefix[-1],
        "first": prefix[1],
        "stop": winners[stop],
        "plurality": max(prefix, key=prefix.count),
        "mean": project(post.mean(axis=0), winners),
        "two": prefix[2],
    }
    rates, means, variance = levels
    bit = np.log(post[3])
    continuous = bit.copy()
    for field, reading in zip(fields[:2], lv, strict=True):
        if reading is None:
            continue
        bit += np.log(rates[field] if reading >= 400 else 1 - rates[field])
        continuous -= (reading / 100 - means[field]) ** 2 / (2 * variance[field])
    for key, score in [("bit", bit), ("continuous", continuous)]:
        check_numbers(trace["levelScores"][key], score - score.max(), "Level scores")
        expected[key] = project(score, winners[:4])
    require(trace["select"] == expected, f"{arm} {row} selections")


def check():
    lock = read(STUDY / "lock.json")
    for path, digest in lock["inputs"].items():
        require(hashlib.sha256((DATA / path).read_bytes()).hexdigest() == digest, path)
    model = read(STUDY / "model.json")
    split = lock["split"]
    train, held = split["training"], split["original"] + split["reverse"]
    require(sorted(train + held + split["quarantine"]) == list(range(872)), "partition")
    require(
        [len(train), len(split["original"]), len(split["reverse"])] == [366, 117, 126],
        "sizes",
    )
    occ = read(DATA / "repair/occupations.json")["rows"]
    labels = np.array([occ[i][0][:2] for i in train])
    classes = np.unique(labels)
    require(model["classes"] == classes.tolist(), "reference classes")
    membership = (labels[:, None] == classes).astype(float)
    receivers(model)
    raw = np.fromfile(DATA / "repair/vectors.f32", dtype="<f4").reshape(872, 1024)
    gaps, priors = geometry(raw, train, held, membership)
    with gzip.open(STUDY / "title-gaps.f64.gz") as f:
        check_numbers(
            np.frombuffer(f.read(), dtype="<f8").reshape(gaps.shape), gaps, "title gaps"
        )
    data = {"old": ratings("reference"), "new": ratings("delta")}
    tables = paired_tables(
        (data["old"][train, :, 0] >= 300).astype(float), membership, model
    )
    levels = level_tables(data["old"][train, :, 1], membership, model)
    with gzip.open(STUDY / "choices.json.gz", "rt") as f:
        choices = json.load(f)
    rows = []
    for name in ("original", "reverse"):
        require([r["id"] for r in choices[name]] == split[name], name)
        rows.extend(choices[name])
    for row, prior in zip(rows, priors, strict=True):
        i = row["id"]
        check_numbers(row["prior"], prior, f"prior {i}")
        control = sorted(
            range(76),
            key=lambda j: hashlib.sha256(raw[i].tobytes() + bytes([j])).digest(),
        )
        for edition, source in data.items():
            for arm in ("gain", "information", "control"):
                check_schedule(
                    i, arm, row[edition][arm], source, prior, control, tables, levels
                )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run the independent occupation audit without -O")
    check()
    print(
        "Verified 243 priors, 1,458 paid schedules, 23,328 subset votes and both return maps"
    )
