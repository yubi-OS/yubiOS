"""Replay Q27 after verifying the prediction lock. Only scoring reads field answers."""
import argparse
import json
from pathlib import Path

import numpy as np
import transition as t
from expansion_study import DRAWS, null, shuffle_hits
from recovery_study import grouped
from repair_diagnostics import auc


def contrast(d,groups):
    """Paired mean difference across titles, resampling all members of a prefix together."""
    _,inv = np.unique(groups,return_inverse=True)
    sums = np.bincount(inv,weights=d)
    size = np.bincount(inv)
    g = np.random.default_rng(27001)
    idx = g.integers(len(size),size=(DRAWS,len(size)))
    means = sums[idx].sum(1)/size[idx].sum(1)
    return dict(delta=float(d.mean()),ci95=np.percentile(means,[2.5,97.5]).tolist(),
                groups=len(size),p=grouped(d,groups)["upper_p"])


def destination(f,dest,empirical):
    p,T = f["p"],f["T"]
    a = p.argmax(1)
    c = p.shape[1]
    counts = np.zeros((c,T.shape[1],c))
    for i,j,b,n in empirical:
        counts[i,j,b] = n
    # Empirical row by initial prediction and question, stay for unseen initial classes.
    freq = np.broadcast_to(np.eye(c)[:,None,:],counts.shape).copy()
    denom = counts.sum(-1,keepdims=True)
    np.divide(counts,denom,out=freq,where=denom>0)
    observed = np.eye(c)[dest]
    membership = np.eye(c)[a].T
    def aggregate(z):
        return (membership@z.sum(1)).tolist()
    def loss(z):
        return ((z-observed)**2).sum(-1).mean(1)
    stay_loss = loss(np.eye(c)[a,None,:])
    empirical_loss = loss(freq[a])
    main = loss(T)
    return dict(pairs=dest.size,brier=float(main.mean()),stay_brier=float(stay_loss.mean()),
                empirical_brier=float(empirical_loss.mean()),classes=f["classes"].tolist(),
                expected=aggregate(T),observed=aggregate(observed))


def events(f,probs,ans,truth,groups):
    i,j,z = f["index"]
    use = ans[i,j]==z
    i,j,z = i[use],j[use],z[use]
    b = f["winner"][i,j,z]
    a = f["p"][i].argmax(1)
    repair = b==truth[i]
    harm = a==truth[i]
    wrong = ~(repair|harm)
    y = np.column_stack([repair,harm,wrong])
    filtered = i[~harm]
    ids,index = np.unique(filtered,return_inverse=True)
    _,allidx = np.unique(i,return_inverse=True)
    target = repair[~harm]
    losses,metrics = {},{}
    for key,prob in probs.items():
        pr = prob[use]
        score = (pr[:,0]/(pr[:,0]+pr[:,2]))[~harm]
        loss = np.bincount(index,weights=(score-target)**2)/np.bincount(index)
        losses[key] = loss
        three = np.bincount(allidx,weights=((y-pr)**2).sum(1))/np.bincount(allidx)
        metrics[key] = dict(brier=float(loss.mean()),pooled_auc=auc(score,target),
                            three_event_brier=float(three.mean()),forecast_counts=pr.sum(0).tolist())
    tests = {k:contrast(v-losses["full"],groups[ids]) for k,v in losses.items() if k!="full"}
    def beat(k):
        return tests[k]["delta"]>0 and tests[k]["p"]<.05
    passed = beat("direct") and beat("base")
    return dict(changes=len(i),repairs=int(repair.sum()),harms=int(harm.sum()),
                wrong_to_wrong=int(wrong.sum()),starting_wrong_titles=len(ids),
                titles_with_changes=len(set(i)),metrics=metrics,full_vs=tests,passed=passed,
                blocks={k:passed and beat("no_"+k) for k in t.BLOCKS})


def decisions(old,new,gold):
    changed = old!=new
    repairs = int(((new==gold)&changed).sum())
    harms = int(((old==gold)&changed).sum())
    return dict(correct=int(sum(new==gold)),repairs=repairs,harms=harms,net=repairs-harms,
                wrong_to_wrong=int(sum(changed))-repairs-harms,stays=int(sum(~changed)))


def review(f,probs,ans,dest,truth,groups):
    old = f["p"].argmax(1)
    ix,js,scores = t.priorities(f,probs)
    n,k = len(ix),len(ix)//2
    values = np.zeros_like(f["mass"])
    values[f["index"]] = probs["full"][:,0]-probs["full"][:,1]
    modes,choices,contrasts = {},{},{}
    for key,score in scores.items():
        order = t.prior.rank(score)[:k]
        idx,j = ix[order],js[order]
        chosen = old.copy()
        chosen[idx] = dest[idx,j]
        veto = chosen.copy()
        drop = idx[values[idx,j,ans[idx,j]]<=0]
        veto[drop] = old[drop]
        modes[key] = dict(always=decisions(old,chosen,truth),guarded=decisions(old,veto,truth))
        choices[key] = chosen==truth
        if key=="full":
            mask = np.zeros(n,bool)
            mask[order] = True
            bits = ans[ix][:,js].T
            potential = f["winner"][ix[:,None],js[:,None],bits]
            match = np.where(mask[:,None],potential,old[ix,None])==truth[ix,None]
            shuffled = null(shuffle_hits(match,27002),int(match.diagonal().sum()))
            gains = (dest[ix,js]==truth[ix]).astype(int)-(old[ix]==truth[ix]).astype(int)
            sims = np.random.default_rng(27003).permuted(np.broadcast_to(gains,(DRAWS,n)),axis=1)
            random = null(sims[:,:k].sum(1),int(gains[mask].sum()))
    for key in ("raw","information"):
        contrasts[key] = contrast(choices["full"].astype(int)-choices[key].astype(int),groups)
    return dict(eligible=n,budget=k,free=int((old==truth).sum()),modes=modes,
                full_vs=contrasts,random_net=random,shuffled_correct_eligible=shuffled,
                eligible_correct=int(choices["full"][ix].sum()),
                all_best=decisions(old[ix],dest[ix,js],truth[ix]))


def study(panel):
    train,x,probes,fields,ids = t.data(panel)
    f = t.frame(train,x,probes)
    model = t.q.load(t.ROOT/"model.json")[panel]
    probs = t.predict(f,model["params"])
    if t.seal(f,probs)!=t.q.load(t.ROOT/"queues.json")[panel]:
        raise ValueError("transition forecast lock mismatch")
    manifest = t.q.load(t.prior.ROOT/"occupations.json")["rows"]
    rows = [manifest[i] for i in ids]
    skills = t.q.load(t.ROOT/"skills.json")["rows"]
    ans = np.array([list(map(int,skills[i][1] if panel=="skills" else manifest[i][3])) for i in ids])
    truth = np.searchsorted(f["classes"],[r[0][:2] for r in rows])
    groups = np.array([t.prior.group(r[0]) for r in rows])
    row,col = np.indices(ans.shape)
    dest = f["winner"][row,col,ans]
    summary = dict(destination=destination(f,dest,model["empirical"]),
                   events=events(f,probs,ans,truth,groups),
                   review=review(f,probs,ans,dest,truth,groups))
    readings = []
    old = f["p"].argmax(1)
    for h,(i,j,z) in enumerate(zip(*f["index"])):
        if ans[i,j]!=z:
            continue
        a,b = old[i],dest[i,j]
        result = "repair" if b==truth[i] else "harm" if a==truth[i] else "wrong to wrong"
        v = probs["full"][h]
        readings.append(dict(id=int(i),code=rows[i][0],title=rows[i][1],field=fields[j][1],
            yes=bool(z),before=f["classes"][a],after=f["classes"][b],actual=result,
            destination=float(f["T"][i,j,b]),repair=float(v[0]),harm=float(v[1]),wrong=float(v[2]),
            descriptors=f["features"][h,len(t.BASE):].round(7).tolist()))
    return summary,readings


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True)
    stats,records = {},{}
    for panel in t.PANELS:
        stats[panel],records[panel] = study(panel)
    t.q.write(out/"results.json",stats)
    t.q.write(out/"readings.json",dict(columns=t.EXTRA,panels=records))
    template = Path(__file__).with_name("transition.html").read_text(encoding="utf8")
    payload = dict(summary=stats,records=records,bounds=t.q.load(t.ROOT/"bounds.json"))
    encoded = json.dumps(payload,allow_nan=False).replace("<","\\u003c")
    (out/"review.html").write_text(template.replace("__DATA__",encoded),encoding="utf8")
