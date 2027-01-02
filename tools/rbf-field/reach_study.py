"""Q28. Check blind locks before joining actual outcomes and minimum costs."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

import reach_fourier as w
from reach_fourier import r
from transition_study import contrast
from expansion_study import shuffle_hits, null


def choices(f,locked,panel,k):
    scores = w.forecast(panel,k,f)
    actual = w.seal(scores)
    expected = locked[panel+str(k)]
    if actual.keys()!=expected.keys():
        raise ValueError("different policy list")
    for key,row in actual.items():
        if row["indices"]!=expected[key]["indices"]:
            raise ValueError("blind selection changed")
        np.testing.assert_allclose(row["values"],expected[key]["values"],atol=1e-9,rtol=0)
    return scores


def auc_rows(scores,hits):
    # Include ties with weight one half, using equal weight per comparable title.
    n = hits.sum(1)
    denom = n*(scores.shape[1]-n)
    if (denom<=0).any():
        raise ValueError("require at least one success and failure")
    return ((rankdata(scores,axis=1)*hits).sum(1)-n*(n+1)/2)/denom


def winners(p,likelihood,sets):
    joint = p*likelihood[sets[:,0]]
    for j in range(1,sets.shape[1]):
        joint *= likelihood[sets[:,j]]
    return joint.argmax(1)


def policy(f,answers,gold,costs,groups,k,scores):
    n,d = answers.shape
    sets = r.subsets(d,k)
    p,rates = f["p"],f["rates"]
    base = p.argmax(1)
    rows = np.arange(n)
    like = np.where(answers[:,:,None],rates.T,1-rates.T)
    eligible = np.flatnonzero(costs==k)
    hits = np.array([winners(p[i],like[i],sets)==gold[i] for i in eligible])
    ok = hits.any(1)&~hits.all(1)
    ix = eligible[ok]
    hits = hits[ok]
    auc = {key:auc_rows(a[ix],hits) for key,a in scores.items()}
    primary = "degree"+str(k)
    prev = "degree"+str(k-1)
    tests = dict(chance=contrast(auc[primary]-.5,groups[ix]),
                 lower=contrast(auc[primary]-auc[prev],groups[ix]))
    passed = all(v["delta"]>0 and v["p"]<.05 for v in tests.values())
    modes,predictions = {},{}
    for key,a in scores.items():
        selected = sets[a.argmax(1)]
        pred = (p*like[rows[:,None],selected].prod(axis=1)).argmax(1)
        predictions[key] = pred
        repaired = (pred==gold)&(base!=gold)
        harmed = (pred!=gold)&(base==gold)
        modes[key] = dict(auc=float(auc[key].mean()),correct=int(sum(pred==gold)),
                          repairs=int(repaired.sum()),harms=int(harmed.sum()),
                          net=int(repaired.sum()-harmed.sum()),first_time=int(sum(repaired&(costs==k))),
                          wrong_to_wrong=int(sum((pred!=base)&(pred!=gold)&(base!=gold))))
    selected = sets[scores[primary].argmax(1)]
    # Whole donor profiles keep correlations between the purchased fields intact.
    match = np.empty((n,n),bool)
    for i,js in enumerate(selected):
        match[i] = (p[i]*like[:,js].prod(axis=1)).argmax(1)==gold[i]
    np.testing.assert_array_equal(match.diagonal(),predictions[primary]==gold)
    paired = (predictions[primary]==gold).astype(int)-(predictions["joint"]==gold).astype(int)
    out = dict(combinations=len(sets),spend=k*n,minimum_k=len(eligible),comparable=len(ix),
               successes=int(hits.sum()),mean_hit_fraction=float(hits.mean()),tests=tests,
               ranking_pass=passed,modes=modes,full_vs_joint=contrast(paired,groups),
               shuffle=null(shuffle_hits(match,28000+k),modes[primary]["correct"]))
    details = []
    for h,i in enumerate(ix):
        best = np.flatnonzero(hits[h])
        details.append(dict(id=int(i),successful=len(best),
                        auc={key:float(val[h]) for key,val in auc.items()},
                        best_rank={key:int(1+sum(v[i]>v[i,best].max())) for key,v in scores.items()},
                        full_picks=selected[i].tolist(),full_after=f["classes"][predictions[primary][i]]))
    return out,details


def study():
    locks = r.t.q.load(r.ROOT/"queues.json")
    results,records = {},{}
    for panel in r.PANELS:
        f = r.inputs(panel)
        offers = {k:choices(f,locks,panel,k) for k in (2,3)}
        gold,answers,rows = r.actual(panel,f)
        paths = r.t.q.load(r.ROOT/(panel+"-paths.json"))
        costs = np.array([len(v[c]) if v[c] is not None else -1 for v,c in zip(paths,gold)])
        groups = np.array([r.t.prior.group(row[0]) for row in rows])
        for k,scores in offers.items():
            key = panel+str(k)
            results[key],records[key] = policy(f,answers,gold,costs,groups,k,scores)
    return results,records


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True,exist_ok=True)
    summary,records = study()
    r.t.q.write(out/"results.json",summary)
    r.t.q.write(out/"readings.json",records)
    template = Path(__file__).with_name("reach.html").read_text(encoding="utf8")
    titles = {k:r.summarize(k,r.t.q.load(r.ROOT/(k+"-paths.json")))[1] for k in r.PANELS}
    payload = dict(results=summary,titles=titles,curves=r.t.q.load(r.ROOT/"curves.json"),
                   diagnostics=r.t.q.load(r.ROOT/"diagnostics.json"))
    data = json.dumps(payload,allow_nan=False).replace("<","\\u003c")
    (out/"review.html").write_text(template.replace("__DATA__",data),encoding="utf8")
