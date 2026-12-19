"""Measure geometry, pattern labels and angular probes on one frozen embedding bank."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import minimize
from scipy.spatial.distance import cdist, pdist

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ontology-field"))
from measure import centers, normalize, project

SEED = 34212


def pca(points, ref):
    center = points[ref].mean(0)
    _, sigma, axes = np.linalg.svd(points[ref] - center, full_matrices=False)
    axes *= np.sign(axes[np.arange(len(axes)), np.abs(axes).argmax(1)])[:, None]
    return (points - center) @ axes[:48].T, sigma**2 / (sigma @ sigma)


def readout(points, refs, field, labels):
    """Q9 nested 16/64 landmarks and reference-only plurality in each pattern."""
    dist = cdist(points, points[refs], "sqeuclidean")
    kept = [0]
    nearest = dist[refs, 0].copy()
    while len(kept) < 64:
        index = int(nearest.argmax())
        if nearest[index] <= 0:
            raise ValueError("fewer than 64 distinct reference points")
        kept.append(index)
        nearest = np.minimum(nearest, dist[refs, index])
    keys = list(zip(dist[:, kept[:16]].argmin(1), dist[:, kept].argmin(1)))
    votes = {}
    for i in refs:
        votes.setdefault(keys[i], Counter())[labels[i]] += 1
    winners = {k: min(v, key=lambda family: (-v[family], family)) for k, v in votes.items()}
    patterns = [[int(refs[kept[a]]), int(refs[kept[b]])] for a, b in (keys[i] for i in field)]
    return ([winners.get(keys[i]) for i in field], patterns,
            refs[dist[field].argmin(1)], len(set(keys[i] for i in field)))


def fourier(points, pc, labels, refs, field):
    bits = pc > np.median(pc[refs], axis=0)
    counts = [1]
    for d in range(1, 49):
        counts.append(len(np.unique(bits[refs, :d], axis=0)))
        if np.log2(counts[-1] / counts[-2]) < .5:
            break
    depth = len(counts) - 1 - int(np.log2(counts[-1] / counts[-2]) < .5)
    # PC1 gives a continuous item address inside the retained prefix.
    t = np.clip((pc[:, 0] - pc[refs, 0].min()) / np.ptp(pc[refs, 0]), 0, 1)
    def design(freq):
        phase = 2*np.pi*t[:, None]*freq
        return np.column_stack([np.ones(len(t)), np.sin(phase), np.cos(phase)])
    def fit(freq):
        a = design(freq)[refs]
        c = np.linalg.solve(a.T @ a + .001*np.eye(a.shape[1]), a.T @ points[refs])
        return c, np.sum((a @ c - points[refs])**2)+.001*np.sum(c*c)
    initial = np.arange(1., 9.)
    opt = minimize(lambda f: fit(f)[1], initial, method="L-BFGS-B",
                   bounds=[(f-.49, f+.49) for f in initial], options={"maxiter":100})
    coefficients, _ = fit(opt.x)
    pred = normalize(design(opt.x)[field] @ coefficients)
    dc = normalize(points[refs].mean(0)[None])
    order = cdist(pred, points[refs]).argmin(1)
    target = cdist(points[field], points[refs]).argmin(1)
    majority = Counter(labels[refs]).most_common(1)[0][0]
    return dict(reference_cells=counts, focal_depth=depth, reference_frequency_fit_converged=bool(opt.success),
                frequencies=opt.x.tolist(), field_source_cosine=float(np.mean(np.sum(pred*points[field],1))),
                dc_source_cosine=float((points[field] @ dc.T).mean()),
                same_nearest_reference=int(np.sum(order==target)),
                empty_prefix_cells=1, empty_prefix_majority_correct=int(np.sum(labels[field]==majority)))


def run(rows, bank):
    x = normalize(bank.astype(float))
    refs = np.array([i for i,r in enumerate(rows) if r["split"]=="reference"])
    field = np.array([i for i,r in enumerate(rows) if r["split"]=="field"])
    if (len(refs), len(field), bank.shape) != (404, 254, (658, 1024)):
        raise ValueError("expected the frozen question 9 bank")
    labels = np.array([r["family"] for r in rows])
    sign_labels = labels[field]
    mask = np.zeros(len(x), dtype=bool)
    mask[refs] = True
    charts, pcs, scale, _ = project(x, mask)
    sources = [dict(term=rows[i]["term"], source_family=labels[i], views={}) for i in field]
    report = dict(refs=len(refs), field=len(field), lens_power=scale, input_sha256=hashlib.sha256(bank.tobytes()).hexdigest(),
                  views={}, fourier={}, lobes={})
    views = {}
    for arm, points in charts.items():
        pc, share = pca(points, refs)
        w = pc / pc[refs].std(0)
        report["fourier"][arm] = dict(pc1_pc2_share=float(share[:2].sum()), **fourier(points, pc, labels, refs, field))
        views[arm] = {"ambient":points, "decoder48":w, "PC1-3":normalize(pcs[arm][:,:3]),
                      "PC4-6":normalize(pcs[arm][:,3:6])}
    rng = np.random.default_rng(SEED)
    draws = rng.integers(len(field), size=(10000,len(field)))
    permutations = np.asarray([rng.permutation(sign_labels) for _ in range(999)])
    probe_nulls = []
    for name in views["native"]:
        eps = float(np.median(pdist(views["native"][name][refs])))
        results, hits = {}, {}
        for arm,ch in views.items():
            points = ch[name]
            predicted, patterns, nn, occupied = readout(points, refs, field, labels)
            hits[arm] = np.array(predicted)==sign_labels
            null = (permutations == np.array(predicted)[None,:]).sum(1)
            results[arm] = dict(fixed_chord_pack=len(centers(points[field],eps)),
                                own_chord_pack=len(centers(points[field],np.median(pdist(points[refs])))),
                                field_patterns=occupied, family_correct=int(hits[arm].sum()),
                                abstained=predicted.count(None), label_shuffle_p=float((1+sum(null>=hits[arm].sum()))/1000))
            for j, item in enumerate(sources):
                item["views"].setdefault(name,{})[arm] = dict(vote=predicted[j], neighbor=rows[nn[j]]["term"],
                    pattern=[rows[k]["term"] for k in patterns[j]])
            if name.startswith("PC"):
                phi = np.arctan2(points[:,1], points[:,0])
                for m in (3,128,256,384):
                    h = np.sqrt(70/(64*np.pi))*np.hypot(points[:,0],points[:,1])**3*np.cos(m*phi)
                    families = np.unique(labels[refs])
                    means = np.array([h[refs][labels[refs]==f].mean() for f in families])
                    vote = families[np.abs(h[field,None]-means).argmin(1)]
                    key = f"{arm}/{name}/m{m}"
                    report["lobes"][key] = dict(field_signed_mean=float(h[field].mean()),
                        field_mean_square=float(np.mean(h[field]**2)), family_correct=int(sum(vote==sign_labels)))
                    probe_nulls.append((permutations==vote[None,:]).sum(1))
        delta = hits["powered"].astype(int)-hits["native"].astype(int)
        ci = np.quantile(delta[draws].mean(1),[.025,.975])
        report["views"][name] = dict(native_reference_median_chord=eps, **results, gained=int(sum(delta>0)),
            lost=int(sum(delta<0)), accuracy_delta=float(delta.mean()), paired_ci95=ci.tolist(),
            joint_pass=bool(results["powered"]["fixed_chord_pack"]>results["native"]["fixed_chord_pack"] and ci[0]>0))
    max_null = np.max(probe_nulls,axis=0)
    for r in report["lobes"].values():
        r["max_test_shuffle_p"] = float((1+sum(max_null>=r["family_correct"]))/1000)
    return report,sources


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    rows=json.loads((args.work/"rows.json").read_text())
    report,records=run(rows,np.fromfile(args.work/"vectors.f32",dtype="<f4").reshape(-1,1024))
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"full-circle.json").write_text(json.dumps(report,indent=2)+"\n")
    (args.output/"full-circle-terms.jsonl").write_text("".join(json.dumps(r,separators=(",",":"))+"\n" for r in records))
