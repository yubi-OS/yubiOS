"""Q20. Select structural questions on a pair of native and powered spheres."""
import argparse
from pathlib import Path
import json
import re

import numpy as np
from scipy.spatial.distance import pdist
from scipy.special import logsumexp, softmax

from route import DATA, MODEL, class_scores, checked_vectors, digest, embed, load, normalize, project, validate
from selection import angular, challenge, datasets, walsh, write
from acquisition import HERE as ACQ, evidence_vectors, paired
from acquire_input import EXAMPLES, QUERIES

HERE = DATA / "direction"
PROBES = load(HERE / "probes.json")
NAMES = [p[0] for p in PROBES]
DRAWS = 9999


def receipt(raw):
    return dict(service="Cloudflare Workers AI", model=MODEL, pooling="cls", encoding="float32-le",
                inputs_sha256=digest((HERE / "probes.json").read_bytes()),
                shape=[len(PROBES), 1024], sha256=digest(raw))


def probe_bank():
    raw = (HERE / "probes.f32").read_bytes()
    if receipt(raw) != load(HERE / "receipt.json"):
        raise ValueError("mismatched probe bank")
    return checked_vectors(np.frombuffer(raw, dtype="<f4").reshape(-1,1024), len(PROBES))


def unit(v):
    norm = np.linalg.norm(v, axis=-1, keepdims=True)
    return np.divide(v, norm, out=np.zeros_like(v), where=norm > 1e-12)


def boltzmann(ref, labels, families, q, pair, tau):
    """Within-class conditional means and the surface gradient of log2(pB/pA)."""
    logits = (q @ ref.T - 1) / tau
    mean = np.zeros_like(q)
    z = []
    for j, family in enumerate(families):
        member = labels == family
        values = logits[:, member]
        z.append(logsumexp(values, axis=1) - np.log(member.sum()))
        sign = (pair[:, 1] == j).astype(float) - (pair[:, 0] == j)
        mean += sign[:, None] * (softmax(values, axis=1) @ ref[member])
    occupancy = softmax(np.column_stack(z), axis=1)
    tangent = mean - (q * mean).sum(1, keepdims=True) * q
    return occupancy, tangent / (tau * np.log(2))


def alignments(kernel, members):
    """Probe-to-family kernel-mean cosine. Self-pairs enter the class norm."""
    n = len(members)
    norm2 = np.diag(members.T @ kernel[:n,:n] @ members)
    scale = np.sqrt(np.maximum(np.diag(kernel)[n:,None] * norm2[None,:], 0))
    values = kernel[n:,:n] @ members
    return np.clip(np.divide(values, scale, out=np.zeros_like(values), where=scale>1e-10), -1, 1)


def direction(bank, labels, x, probes, reverse=False):
    """No query identifiers, query labels, property keys, or answers enter the policy."""
    n, t = len(bank), len(x)
    y = normalize(np.vstack((bank, x, probes)))
    charts, pcs, scale, _ = project(y, np.arange(len(y)) < n)
    families = np.unique(labels)
    membership = (labels[:,None] == families).astype(float)
    membership /= membership.sum(0)
    scores = class_scores(y[:n], y[n:n+t], labels, families)
    pair = np.argsort(-scores, axis=1, kind="stable")[:, :2]
    if reverse:
        pair = pair[:, ::-1]
    a, b = pair.T
    idx = np.arange(t)
    prior = np.log2(scores[idx,b]) - np.log2(scores[idx,a])
    mu = y[:n].mean(0)
    axes = np.linalg.svd(y[:n]-mu, full_matrices=False)[2][:8]
    use = np.r_[0:n, n+t:len(y)]
    tangent, signed, stats = [], [], {}
    for chart in ("native", "powered"):
        points = charts[chart]
        r, q, p = points[:n], points[n:n+t], points[n+t:]
        tau = .05 * np.median(pdist(r, "sqeuclidean")) / np.median(pdist(y[:n], "sqeuclidean"))
        occupancy, g = boltzmann(r, labels, families, q, pair, tau)
        # g is tangent, so only the norm of the projected probe is needed.
        denom = np.sqrt(np.maximum(0, 1-(q @ p.T)**2))
        dot = unit(g) @ p.T
        tangent.append(np.clip(np.divide(dot, denom, out=np.zeros_like(dot), where=denom>1e-7), -1, 1))
        coord = (points[use]-mu) @ axes.T
        signs = np.where(coord > np.median(coord[:n], axis=0), 1., -1.)
        kernels = list(walsh(signs @ signs.T))
        for start in [0,3]:
            triple = pcs[chart][use, start:start+3]
            kernels.append(angular(np.vstack((triple,triple)), len(triple)))
        cos = np.stack([alignments(k,membership) for k in kernels], axis=2)
        signed.append((cos[:,b].transpose(1,0,2) - cos[:,a].transpose(1,0,2)) / 2)
        stats[chart] = dict(occupancy=occupancy, gradient_norm=np.linalg.norm(g,axis=1),
                            tau=float(tau), log_odds=np.log2(occupancy[idx,b]/occupancy[idx,a]))
    geo = np.mean(tangent,axis=0)
    spectrum = np.mean(signed,axis=(0,3))
    weights = dict(full=(geo+spectrum)/2, native=tangent[0], powered=tangent[1],
                   geometry=geo, spectral=spectrum)
    return dict(pair=families[pair], prior=prior, weights=weights, axes=np.stack(signed,axis=2),
                stats=stats, families=families, scale=float(scale))


def select(w):
    order = np.argsort(w, axis=1, kind="stable")
    return np.column_stack((order[:,:2],order[:,-2:]))


def sealed(ids, result):
    selected = select(result["weights"]["full"])
    return [dict(id=key, candidates=c.tolist(), ask=[NAMES[k] for k in js])
            for key, c, js in zip(ids, result["pair"], selected, strict=True)]


def experiment():
    manifest = load(ACQ / "manifest.json")
    if manifest["examples_sha256"] != EXAMPLES or manifest["queries_sha256"] != digest(QUERIES.read_bytes()):
        raise ValueError("acquisition source changed")
    rows = [r for r in manifest["rows"] if "index" in r]
    if [r["index"] for r in rows] != list(range(len(rows))):
        raise ValueError("incorrect source order")
    bank, labels, _, _ = datasets()
    result = direction(bank, labels, evidence_vectors(), probe_bank())
    return rows, result, sealed([r["id"] for r in rows], result)


def answers_from_release(examples, rows):
    raw = examples.read_bytes()
    if digest(raw) != EXAMPLES:
        raise ValueError("wrong examples source")
    blocks = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',raw.decode(),re.I|re.S)
    answers = {}
    for row in rows:
        keys = set(json.loads(blocks[row["block"]-1]))
        answers[row["id"]] = [name for name, _, fields in PROBES if keys.intersection(fields)]
    return answers


def decision(d, answers, kind="full"):
    w = d["weights"]["full" if kind == "all" else kind]
    ask = np.ones_like(w, dtype=bool)
    if kind != "all":
        ask[:] = False
        np.put_along_axis(ask, select(w), True, axis=1)
    update = ask * w
    post = d["prior"] + (update * answers).sum(axis=1)
    return np.where(post>0,d["pair"][:,1],d["pair"][:,0]), post, update


def distribution(counts, observed):
    return dict(mean=float(counts.mean()), draws=len(counts),
                interval90=np.percentile(counts,[5,95]).tolist(),
                upper_p=(1+int(np.sum(counts>=observed)))/(len(counts)+1))


def nulls(d, answers, truth):
    pred, post, update = decision(d, answers)
    observed = int((pred == truth).sum())
    a, b = d["pair"].T
    n = len(a)
    rng = np.random.default_rng(34220)
    # Cache every donor assignment under each recipient's own fixed questions.
    logits = d["prior"][:,None] + (update[:,None,:] * answers[None,:,:]).sum(-1)
    hit = np.where(logits>0, b[:,None], a[:,None]) == truth[:,None]
    if observed != np.trace(hit):
        raise ValueError("null diagonal does not reproduce score")
    rows = np.arange(n)
    perms = np.array([rng.permutation(n) for _ in range(DRAWS)])
    whole = hit[rows, perms].sum(1)
    groups = np.unique(np.sort(d["pair"],axis=1), axis=0, return_inverse=True)[1].reshape(-1)
    grouped = np.zeros(DRAWS, dtype=int)
    for g in np.unique(groups):
        ii = np.flatnonzero(groups == g)
        within = ii[rng.random((DRAWS,len(ii))).argsort(axis=1)]
        grouped += hit[ii,within].sum(1)
    random = []
    votes = d["weights"]["full"] * answers
    for start in range(0, DRAWS, 128):
        ids = rng.random((min(128,DRAWS-start),n,len(PROBES))).argsort(axis=2)[:,:,:4]
        selected = np.take_along_axis(votes[None,:,:],ids,axis=2)
        choose = d["prior"] + selected.sum(-1) > 0
        random.extend((np.where(choose,b,a)==truth).sum(1).tolist())
    return dict(whole=distribution(whole,observed), within_pair=distribution(grouped,observed),
                random_questions=distribution(np.asarray(random),observed),
                pair_sizes=sorted(np.bincount(groups).tolist(),reverse=True))


def score(d, ans, truth):
    a, b = d["pair"].T
    baseline = a==truth
    out = dict(n=len(a), baseline=int(baseline.sum()), possible_repairs=int((b==truth).sum()),
               neither=int(((a!=truth)&(b!=truth)).sum()))
    for kind in (*d["weights"],"all"):
        pred, _, _ = decision(d,ans,kind)
        out[kind] = dict(**paired(baseline,pred==truth), switches=int((pred!=a).sum()))
    out["nulls"] = nulls(d,ans,truth)
    out["survives_shuffle"] = bool(out["full"]["net"]>0 and out["full"]["p"]<.05
                                     and max(out["nulls"][k]["upper_p"] for k in ("whole","within_pair"))<.05)
    out["targeting_supported"] = out["survives_shuffle"] and out["nulls"]["random_questions"]["upper_p"]<.05
    return out


def forward():
    rows, x = challenge()
    indices = {m["id"]:m["index"] for m in load(ACQ / "manifest.json")["rows"] if "index" in m}
    ids = load(ACQ / "queues.json")["combined"][:44]
    lookup = {r["id"]:i for i,r in enumerate(rows)}
    idx = [lookup[i] for i in ids]
    bank, labels, _, _ = datasets()
    e = evidence_vectors()[[indices[i] for i in ids]]
    d = direction(bank, labels, x[idx], e)
    truth = np.array([rows[i]["label"] for i in idx])
    a,b = d["pair"].T
    post = d["prior"][:,None]+d["weights"]["full"]
    predicted = np.where(post>0,b[:,None],a[:,None])
    hit = predicted == truth[:,None]
    rng = np.random.default_rng(34220)
    sims = np.array([hit[np.arange(len(ids)),rng.permutation(len(ids))].sum() for _ in range(DRAWS)])
    return dict(n=len(ids), baseline=int((a==truth).sum()), **paired(a==truth, hit.diagonal()),
                shuffle=distribution(sims,np.trace(hit)),
                switched=[key for key,v in zip(ids,post.diagonal()) if v>0])


def study():
    rows, d, requests = experiment()
    if requests != load(HERE / "requests.json"):
        raise ValueError("sealed requests changed")
    answers = load(HERE / "answers.json")
    gold = {r["id"]:r["label"] for r in load(QUERIES)}
    truth = np.array([gold[r["id"]] for r in rows])
    ans = np.array([[name in answers[r["id"]] for name in NAMES] for r in rows])
    if set(answers) != {r["id"] for r in rows} or any(not set(v)<=set(NAMES) for v in answers.values()):
        raise ValueError("answer keys changed")
    summary = score(d,ans,truth)
    keep = np.sort(np.unique([r["sha256"] for r in rows],return_index=True)[1])
    sub = dict(pair=d["pair"][keep],prior=d["prior"][keep],
               weights={k:v[keep] for k,v in d["weights"].items()})
    summary["unique_text"] = score(sub,ans[keep],truth[keep])
    summary["forward"] = forward()
    pred, post, update = decision(d,ans)
    records = []
    for i,(row,req) in enumerate(zip(rows,requests,strict=True)):
        questions = []
        for name in req["ask"]:
            j = NAMES.index(name)
            questions.append(dict(probe=name, yes=bool(ans[i,j]), weight=float(update[i,j]),
                native=float(d["weights"]["native"][i,j]), powered=float(d["weights"]["powered"][i,j]),
                spectral=float(d["weights"]["spectral"][i,j]), modes=d["axes"][i,j].tolist()))
        info = {k:dict(occupancy=dict(zip(d["families"],v["occupancy"][i].tolist())),
                       log_odds=float(v["log_odds"][i]), gradient_norm=float(v["gradient_norm"][i]))
                for k,v in d["stats"].items()}
        records.append(dict(id=row["id"],block=row["block"],truth=truth[i],candidates=req["candidates"],
                            prior=float(d["prior"][i]),post=float(post[i]),prediction=pred[i],
                            questions=questions,charts=info))
    return dict(summary=summary,records=records)
