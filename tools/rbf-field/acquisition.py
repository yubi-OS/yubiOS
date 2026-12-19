"""Q19. Select an evidence queue using only the original embeddings and availability."""
import argparse
import json
from math import comb
from pathlib import Path

import numpy as np
from scipy.stats import binomtest, rankdata

from acquire_input import HERE, QUERIES, EXAMPLES
from route import (MODEL, checked_vectors, class_scores, digest, embed, load, normalize,
                   project, validate)
from selection import (HERE as Q18, angular, challenge, datasets, features, predict,
                       walsh, write)

ARMS = ("native", "powered")
POLICIES = ("combined", "geometry", "spectral", "gap", "support")
BUDGET = 44


def class_alignment(gram, n, labels, winner):
    """Cosine to winner's kernel mean, including reference self-pairs."""
    result = np.zeros(len(winner))
    for label in np.unique(labels):
        members = np.flatnonzero(labels == label)
        rows = np.flatnonzero(winner == label) + n
        mean_sq = gram[np.ix_(members, members)].mean()
        if mean_sq <= 1e-14 or not len(rows):
            continue
        norm = np.sqrt(np.maximum(gram[rows, rows], 0) * mean_sq)
        cross = gram[np.ix_(rows, members)].mean(axis=1)
        result[rows-n] = np.divide(cross, norm, out=np.zeros_like(cross), where=norm > 1e-12)
    return np.clip(result, -1, 1)


def residuals(bank, labels, x):
    winners, values = features(bank, labels, x)
    n = len(bank)
    y = normalize(np.vstack([bank, x]))
    charts, pcs, _, _ = project(y, np.arange(len(y)) < n)
    mean = y[:n].mean(0)
    axes = np.linalg.svd(y[:n] - mean, full_matrices=False)[2][:8]
    spectral = np.empty((len(x), 2, 5))
    for j, arm in enumerate(ARMS):
        coords = (charts[arm] - mean) @ axes.T
        signs = np.where(coords > np.median(coords[:n], axis=0), 1., -1.)
        grams = [*walsh(signs @ signs.T)]
        for start in (0, 3):
            pc = pcs[arm][:, start:start+3]
            grams.append(angular(np.vstack([pc, pc]), len(pc)))
        for k, gram in enumerate(grams):
            spectral[:, j, k] = 1 - class_alignment(gram, n, labels, winners[:, j])
    return winners, values, spectral


def plan(bank, labels, x, available):
    """No query labels, evidence vectors or type metadata enter this function."""
    winners, values, spectral = residuals(bank, labels, x)
    mask = np.asarray(available, bool)
    if mask.shape != (len(x),):
        raise ValueError("one availability flag required per record")
    idx = np.flatnonzero(mask)
    model = load(Q18 / "model.json")
    if model["reference_sha256"] != digest(bank.tobytes()):
        raise ValueError("Q18 reference bank changed")
    geo = 1 - values[:, :, 1]
    raw = dict(geometry=geo.mean(1), spectral=spectral.mean((1, 2)), gap=-values[:, 0, 0],
               support=-predict(model["models"]["spectral"], values).max(1))
    priority = {key: rankdata(v[idx]) / max(1, len(idx)) for key, v in raw.items()}
    priority["combined"] = (priority["geometry"] + priority["spectral"]) / 2
    order = {key: idx[np.argsort(-priority[key], kind="stable")] for key in POLICIES}
    ranks = np.zeros((len(x), len(order)), dtype=int)
    for j, indices in enumerate(order.values()):
        ranks[indices, j] = np.arange(1, len(indices) + 1)
    details = []
    for i in range(len(x)):
        details.append(dict(original=winners[i].tolist(), geometry=geo[i].tolist(),
                            spectral=spectral[i].tolist(), native_gap=-float(raw["gap"][i]),
                            q18_support=-float(raw["support"][i]),
                            ranks=dict(zip(POLICIES, ranks[i].tolist())) if mask[i] else {}))
    return winners, order, details


def prepare():
    rows, x = challenge()
    bank, labels, _, _ = datasets()
    manifest = load(HERE / "manifest.json")
    if (manifest["queries_sha256"] != digest(QUERIES.read_bytes())
            or manifest["examples_sha256"] != EXAMPLES):
        raise ValueError("source mismatch")
    available = []
    for q, m in zip(rows, manifest["rows"], strict=True):
        if q["id"] != m["id"] or q["blocks"][0] != m["block"]:
            raise ValueError("query or block order mismatch")
        if "index" in m and m["index"] != sum(available):
            raise ValueError("evidence index mismatch")
        available.append("index" in m)
    winners, order, details = plan(bank, labels, x, available)
    queues = {k: [rows[i]["id"] for i in v] for k,v in order.items()}
    return rows, x, bank, labels, winners, order, details, queues


def evidence_vectors():
    receipt = load(HERE / "receipt.json")
    path = HERE / "manifest.json"
    n = sum("index" in r for r in load(path)["rows"])
    if (receipt["manifest_sha256"] != digest(path.read_bytes()) or receipt["model"] != MODEL
            or receipt["shape"] != [n,1024] or receipt["pooling"] != "cls"
            or receipt["encoding"] != "float32-le"):
        raise ValueError("unexpected evidence receipt")
    chunks = []
    for i, part in enumerate(receipt["parts"]):
        if part["file"] != f"context-{i:02}.f32":
            raise ValueError("unexpected archive name")
        raw = (HERE / part["file"]).read_bytes()
        if digest(raw) != part["sha256"]:
            raise ValueError("evidence shard mismatch")
        chunks.append(raw)
    raw = b"".join(chunks)
    if digest(raw) != receipt["sha256"]:
        raise ValueError("evidence order mismatch")
    return checked_vectors(np.frombuffer(raw, dtype="<f4").reshape(-1, 1024), n)


def classify(bank, labels, x):
    y = normalize(np.vstack([bank, x]))
    n = len(bank)
    charts = project(y, np.arange(len(y)) < n)[0]
    families = np.unique(labels)
    return np.column_stack([families[class_scores(charts[k][:n], charts[k][n:], labels,
                                                   families).argmax(1)] for k in ARMS])


def fuse(x, e):
    return normalize(normalize(x) + normalize(e))


def paired(before, after):
    repairs = int((after & ~before).sum())
    harms = int((before & ~after).sum())
    return dict(correct=int(after.sum()), repairs=repairs, harms=harms, net=repairs-harms,
                p=float(binomtest(repairs, repairs+harms).pvalue) if repairs+harms else 1.)


def random_budget(change, k, observed):
    """Exact sampling without replacement over gain +1, loss -1 and no change."""
    wins, losses = int((change == 1).sum()), int((change == -1).sum())
    neutral = len(change) - wins - losses
    tail = 0
    for w in range(min(k, wins)+1):
        for h in range(min(k-w, losses)+1):
            if w-h >= observed:
                tail += comb(wins,w)*comb(losses,h)*comb(neutral,k-w-h)
    return dict(expected_net=float(k*change.mean()), upper_p=tail/comb(len(change),k),
                best_net=int(np.sort(change)[::-1][:k].sum()))


def shuffled(bank, labels, x, e, truth, observed):
    """Shuffle contexts within the combined queue. Cache each query-context prediction."""
    k = len(e)
    pairs = fuse(np.repeat(x, k, axis=0), np.tile(e, (k, 1)))
    scores = class_scores(normalize(bank), pairs, labels, np.unique(labels))
    correct = np.unique(labels)[scores.argmax(1)].reshape(k,k) == truth[:,None]
    if np.trace(correct) != observed:
        raise ValueError("shuffled control diagonal mismatch")
    rng = np.random.default_rng(34219)
    hits = np.array([correct[np.arange(k), rng.permutation(k)].sum() for _ in range(999)])
    return dict(observed=int(observed), mean=float(hits.mean()), draws=len(hits),
                upper_p=(1+int((hits >= observed).sum()))/1000)


def mismatches(bank, labels, x, e, truth, hashes, observed):
    """Exploratory placebo. Exclude exact duplicate texts, not just self-pairs."""
    k = len(e)
    pairs = fuse(np.repeat(x, k, axis=0), np.tile(e, (k, 1)))
    scores = class_scores(normalize(bank), pairs, labels, np.unique(labels))
    pred = np.unique(labels)[scores.argmax(1)].reshape(k, k)
    if not np.array_equal(pred.diagonal(), observed):
        raise ValueError("placebo diagonal mismatch")
    other = hashes[:, None] != hashes[None, :]
    out = []
    for i in range(k):
        alternatives = pred[i,other[i]]
        out.append(dict(alternatives=len(alternatives), correct=int((alternatives == truth[i]).sum()),
                        same_prediction=int((alternatives == observed[i]).sum())))
    return out


def study():
    rows, x, bank, labels, before, order, details, queues = prepare()
    if load(HERE / "queues.json") != queues:
        raise ValueError("evidence queues changed")
    source = load(HERE / "manifest.json")["rows"]
    ids = np.flatnonzero(["index" in m for m in source])
    e = evidence_vectors()
    merged = before.copy()
    merged[ids] = classify(bank, labels, fuse(x[ids], e))
    alone = before.copy()
    alone[ids] = classify(bank, labels, e)
    truth = np.array([r["label"] for r in rows])
    ok = before == truth[:,None]
    shared = ~ok.any(axis=1)
    baseline = ok[:,0]
    after = merged == truth[:,None]
    eligible = np.zeros(len(rows), bool)
    eligible[ids] = True
    result = dict(n=len(rows), available=len(ids), requested=BUDGET, shared=int(shared.sum()),
                  shared_available=int(shared[ids].sum()), shared_missing=int(shared[~eligible].sum()),
                  original={a:int(ok[:,j].sum()) for j,a in enumerate(ARMS)}, policies={})
    for policy, queue in order.items():
        table = []
        for k in (11,22,BUDGET,66,88,len(ids)):
            chosen = queue[:k]
            step = dict(budget=k, shared_requested=int(shared[chosen].sum()))
            for j, arm in enumerate(ARMS):
                hits = ok[:,j].copy()
                hits[chosen] = after[chosen,j]
                step[arm] = dict(**paired(ok[:,j], hits), shared_repaired=int((shared & hits).sum()))
                solo = ok[:,j].copy()
                solo[chosen] = alone[chosen,j] == truth[chosen]
                step[arm]["evidence_only"] = paired(ok[:,j], solo)
            table.append(step)
        result["policies"][policy] = table
    chosen = order["combined"][:BUDGET]
    def applied(policy):
        z = baseline.copy()
        use = order[policy][:BUDGET]
        z[use] = after[use,0]
        return z
    actual = applied("combined")
    change = after[ids,0].astype(int) - baseline[ids].astype(int)
    result["random"] = random_budget(change, BUDGET, int(actual.sum()-baseline.sum()))
    result["vs_gap"] = paired(applied("gap"), actual)
    result["shuffle"] = shuffled(bank, labels, x[chosen], e[np.searchsorted(ids, chosen)],
                                 truth[chosen], actual[chosen].sum())
    result["promote"] = bool(actual.sum()>baseline.sum() and result["random"]["upper_p"] < .05
                             and result["vs_gap"]["net"] > 0 and result["vs_gap"]["p"] < .05)
    records = []
    for i, (r, m, d) in enumerate(zip(rows, source, details, strict=True)):
        records.append(dict(id=r["id"], properties=r["text"], label=r["label"], block=m["block"],
                            fields=m["fields"], chars=m["chars"], shared=bool(shared[i]), **d,
                            fused=merged[i].tolist() if eligible[i] else None,
                            evidence_only=alone[i].tolist() if eligible[i] else None))
    hashes = np.array([source[i]["sha256"] for i in ids])
    diagnostics = {}
    for name, subset in (("primary", chosen), ("all", ids)):
        positions = np.searchsorted(ids, subset)
        counts = mismatches(bank, labels, x[subset], e[positions], truth[subset],
                            hashes[positions], merged[subset,0])
        diagnostics[name] = {rows[i]["id"]: v for i,v in zip(subset, counts, strict=True)}
    return dict(results=result, records=records, placebo=diagnostics)


def request_batch(items, budget, policy, out):
    """Round 1. Freeze IDs, scores and original vectors before seeing any replies."""
    bank, labels, _, _ = datasets()
    if not isinstance(items, list) or any(not isinstance(i, dict) or
            type(i.get("available")) is not bool for i in items):
        raise ValueError("each row needs a boolean available flag")
    available = [i["available"] for i in items]
    rows = [{k:v for k,v in i.items() if k != "available"} for i in items]
    validate(rows, set(labels))
    if budget < 1 or policy not in POLICIES:
        raise ValueError("invalid budget or policy")
    x = (checked_vectors([r["vector"] for r in rows], len(rows)) if "vector" in rows[0]
         else embed([r["text"] for r in rows]))
    _, order, details = plan(bank, labels, x, available)
    requests = [rows[i]["id"] for i in order[policy][:budget]]
    records = [dict(**{k:v for k,v in r.items() if k != "vector"}, **d)
               for r,d in zip(rows, details, strict=True)]
    out.mkdir(parents=True, exist_ok=False)
    (out / "original.f32").write_bytes(x.tobytes())
    write(out / "batch.json", dict(policy=policy, budget=budget, records=records, requests=requests,
                                   sha256=digest(x.tobytes()), bank_sha256=digest(bank.tobytes())))
    write(out / "requests.json", [dict(id=key, text="") for key in requests])


def apply_batch(folder, replies, out):
    """Round 2. Reject extra IDs, preserve missing cases and never update a source."""
    bank, labels, _, _ = datasets()
    doc = load(folder / "batch.json")
    rows = doc["records"]
    raw = (folder / "original.f32").read_bytes()
    if digest(raw) != doc["sha256"] or digest(bank.tobytes()) != doc["bank_sha256"]:
        raise ValueError("original vector or bank mismatch")
    x = checked_vectors(np.frombuffer(raw, dtype="<f4").reshape(-1,1024), len(rows))
    if (not isinstance(replies, list) or any(not isinstance(r,dict)
            or set(r) not in ({"id","text"},{"id","vector"}) for r in replies)):
        raise ValueError("replies must contain id and text or vector")
    requests = doc["requests"]
    idx = {r["id"]:i for i,r in enumerate(rows)}
    if replies:
        validate(replies, set(labels))
        if any(r["id"] not in requests for r in replies):
            raise ValueError("unrequested reply")
        if "text" in replies[0] and any(len(r["text"]) > 240 for r in replies):
            raise ValueError("reply exceeds 240 characters")
        e = (checked_vectors([r["vector"] for r in replies], len(replies)) if "vector" in replies[0]
             else embed([r["text"] for r in replies]))
        chosen = [idx[r["id"]] for r in replies]
        merged = classify(bank, labels, fuse(x[chosen], e))
        for j, i in enumerate(chosen):
            rows[i].update(fused=merged[j].tolist(), evidence_sha256=digest(e[j].tobytes()))
    for row in rows:
        row["status"] = ("review" if "fused" in row else "missing" if row["id"] in requests
                         else "not requested" if row["ranks"] else "unavailable")
    scored = [r for r in rows if "label" in r]
    if scored:
        doc["native_comparison"] = paired(*[np.array([r.get(k, r["original"])[0] == r["label"]
                                                       for r in scored]) for k in ("original","fused")])
        doc["scored"] = len(scored)
    out.mkdir(parents=True, exist_ok=False)
    write(out / "review.json", doc)
    if replies:
        (out / "responses.f32").write_bytes(e.tobytes())
        write(out / "response-order.json", [r["id"] for r in replies])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--study", action="store_true", help="replay 220 paired records offline")
    modes.add_argument("--request", type=Path, help="input JSON with available flags")
    modes.add_argument("--apply", type=Path, help="directory created by --request")
    p.add_argument("--replies", type=Path, help="response JSON for requested IDs")
    p.add_argument("--budget", type=int, default=BUDGET)
    p.add_argument("--policy", choices=POLICIES, default="combined")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists() or bool(args.replies) != bool(args.apply):
        p.error("use a new output folder and pair --apply with --replies")
    if args.request:
        request_batch(load(args.request), args.budget, args.policy, args.out)
    elif args.apply:
        apply_batch(args.apply, load(args.replies), args.out)
    else:
        report = study()
        args.out.mkdir(parents=True)
        write(args.out / "results.json", report["results"])
        write(args.out / "readings.json", report["records"])
        write(args.out / "placebo.json", report["placebo"])
        template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
        safe = json.dumps(report, allow_nan=False).replace("<", "\\u003c")
        (args.out / "review.html").write_text(template.replace("__DATA__", safe), encoding="utf8")


if __name__ == "__main__":
    main()
