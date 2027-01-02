"""Q28 post-plan checks for structural support, ties and conditional evidence."""
import json

import numpy as np

from reach_study import auc_rows, contrast, winners, r, w


def audit(panel):
    f = r.inputs(panel)
    p,rates = f["p"],f["rates"]
    gold,ans,rows = r.actual(panel,f)
    like = np.where(ans[:,:,None],rates.T,1-rates.T)
    paths = r.t.q.load(r.ROOT/(panel+"-paths.json"))
    costs = np.array([len(v[c]) if v[c] is not None else -1 for v,c in zip(paths,gold)])
    all_fields = (p*like.prod(1)).argmax(1)
    old = p.argmax(1)
    change = np.any((p[:,None,:]*rates.T).argmax(-1)==gold[:,None],axis=1)
    change |= np.any((p[:,None,:]*(1-rates.T)).argmax(-1)==gold[:,None],axis=1)
    impossible = (old!=gold)&~change
    out = dict(all_at_once=int(sum(all_fields==gold)),no_single_branch=int(sum(impossible)),
               pair_beyond_branch=int(sum(impossible&(costs==2))),
               ever_beyond_branch=int(sum(impossible&(costs>1))))
    for k in (2,3):
        idx = np.flatnonzero(costs==k)
        sets = r.subsets(ans.shape[1],k)
        vals,groups,support,examples = [],[],[],[]
        for i in idx:
            scores = w.scores(p[i],rates,k)
            possible = scores["degree0"]>0
            hits = winners(p[i],like[i],sets)==gold[i]
            if (hits&~possible).any():
                raise ArithmeticError("excluded true minimal combination")
            if hits.sum()==possible.sum():
                continue
            support.append(int(possible.sum()))
            groups.append(r.t.prior.group(rows[i][0]))
            vals.append([float(auc_rows(scores["degree"+str(j)][None,possible].round(12),
                                        hits[None,possible])[0]) for j in range(k+1)])
            ids = paths[i][gold[i]]
            if k==2:
                a,c = old[i],gold[i]
                prior = np.log2(p[i,c]/p[i,a])
                increments = np.log2(like[i,ids,c]/like[i,ids,a])
                examples.append(dict(id=int(i),title=rows[i][1],initial=f["classes"][a],
                     gold=f["classes"][c],initial_log2=float(prior),
                     fields=[dict(name=f["fields"][h][1],yes=bool(ans[i,h]),
                         log2=float(v),winner=f["classes"][r.winner(p[i],like[i],[h])])
                         for h,v in zip(ids,increments)],final_log2=float(prior+increments.sum()),
                     beyond_single_branch=bool(impossible[i])))
        v = np.array(vals)
        out[str(k)] = dict(n=len(idx),comparable=len(groups),mean_supported=float(np.mean(support)),
            means=v.mean(0).tolist(),increment=contrast(v[:,-1]-v[:,-2],np.array(groups)),
            examples=examples)
    return out


def mixed():
    """Post-plan gold-only bound with both panels. Field dependence is ignored."""
    a,b = (r.inputs(panel) for panel in r.PANELS)
    y,z,rows = r.actual("skills",a)
    y2,z2,_ = r.actual("activities",b)
    np.testing.assert_array_equal(y,y2)
    np.testing.assert_allclose(a["p"],b["p"])
    ans = np.column_stack([z,z2])
    rates = np.column_stack([a["rates"],b["rates"]])
    panel_paths = [r.t.q.load(r.ROOT/(k+"-paths.json")) for k in r.PANELS]
    witnesses = []
    for i,c in enumerate(y):
        p = a["p"][i]
        if p.argmax()==c:
            continue
        like = np.where(ans[i,:,None],rates.T,1-rates.T)
        single = [None if v[i][c] is None else len(v[i][c]) for v in panel_paths]
        chosen = r.minimum(p,like,c)
        size = None if chosen is None else len(chosen)
        best = min((s for s in single if s is not None),default=77)
        if (77 if size is None else size)>best:
            raise ValueError("mixed menu lost an available witness")
        witnesses.append(dict(id=i,title=rows[i][1],separate=single,indices=chosen,cost=size,
                              strict=size is not None and size<best))
    return dict(witnesses=witnesses,
                neither=sum(w["separate"]==[None,None] for w in witnesses),
                only_mixed=sum(w["separate"]==[None,None] and w["cost"] is not None for w in witnesses),
                strict=sum(w["strict"] for w in witnesses),
                mixed_pair_first=sum(w["strict"] and w["cost"]==2 for w in witnesses),
                ceiling=len(y)-sum(w["cost"] is None for w in witnesses))


if __name__=="__main__":
    print(json.dumps(dict(**{p:audit(p) for p in r.PANELS},mixed=mixed()),indent=2))
