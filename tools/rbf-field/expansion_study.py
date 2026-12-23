"""Q22–23. Frozen held-out evaluation with receiver-by-donor counterfactuals."""
import argparse
from pathlib import Path
import numpy as np
from scipy.stats import binomtest, fisher_exact
import expansion as e

DRAWS = 9999


def paired(before,after):
    wins,loss = int((after & ~before).sum()),int((before & ~after).sum())
    return dict(repairs=wins,harms=loss,net=wins-loss,
                p=float(binomtest(wins,wins+loss,alternative="greater").pvalue) if wins+loss else 1.)


def null(values,observed):
    return dict(mean=float(values.mean()),interval95=np.percentile(values,[2.5,97.5]).tolist(),
                upper_p=(1+int((values>=observed).sum()))/(1+len(values)))


def metric(pred,y,cost):
    return dict(correct=int((pred==y).sum()),checks=int(cost.sum()),
                mean=float(cost.mean()),macro_recall=float(np.mean([(pred[y==i]==i).mean() for i in np.unique(y)])))


def shuffle_hits(matrix,seed,groups=None):
    rng = np.random.default_rng(seed)
    ids = np.arange(len(matrix))
    bins = [ids] if groups is None else [ids[groups==k] for k in np.unique(groups)]
    total = np.zeros(DRAWS,int)
    for block in bins:
        donors = rng.permuted(np.broadcast_to(block,(DRAWS,len(block))),axis=1)
        total += matrix[block,donors].sum(1)
    return total


def evaluate(model,test,d,panels,locked):
    y,ans,res = test["gold"],test["bits"],test["reserve"]
    n = len(y)
    cats = model["families"]
    rates = model["rates"][:,16:]
    reserve_fixed = [e.EXTRA.index(k) for k in locked["extra"]]
    rec,primary,control,follow,base_hits = [],[],[],[],[]
    for i,js in enumerate(panels):
        def fetch(j):
            return bool(ans[i,j])
        record = e.review(model,d,i,js,fetch,lambda j:bool(res[i,j]))
        initial = record["initial"]
        p = e.posterior(model,d,i,record["answers"])
        fixed_tree = e.branches(p,rates,reserve_fixed)
        fixed2 = e.decide(fixed_tree,lambda j:bool(res[i,j]))[0]
        # The donor's first answer determines which second field gets read.
        first,children = e.branches(p,rates)
        preds = np.empty(n,int)
        for v,(second,no,yes) in enumerate(children):
            which = res[:,first]==v
            preds[which] = np.where(res[which,second],yes,no)
        a,b = d["pair"][i]
        post = d["prior"][i]+(ans[:,js]*d["weights"][i,js]).sum(1)
        full = np.where(post>0,b,a)
        alt,known,_ = e.panel(d,i,js,fetch,False)
        if not (alt==initial==full[i]) or record["final"]!=(preds[i] if record["flag"] else initial):
            raise AssertionError("blind assessment and full replay disagree")
        primary.append(full==y[i])
        control.append(len(known))
        follow.append(preds)
        base_hits.append((initial,record["final"],fixed2,p.argmax(),len(record["answers"])))
        rec.append(dict(name=test["names"][i],pair=cats[[a,b]].tolist(),gold=cats[y[i]],
                        panel=[e.NAMES[j] for j in js],asked={e.NAMES[j]:v for j,v in record["answers"].items()},
                        bounds=[record["lower"],record["upper"]],first=cats[initial],
                        mass=record["mass"],flag=record["flag"],reopen=cats[p.argmax()],
                        extra={e.EXTRA[j]:v for j,v in record["extra"].items()},final=cats[record["final"]]))
    base,final,fixed,reopen,cost = np.array(base_hits).T
    flag = np.array([r["flag"] for r in rec])
    follow = np.array(follow)
    wrong = base!=y
    hit = final==y
    outside = (d["pair"]!=y[:,None]).all(1)
    reopened = np.where(flag,reopen,base)
    flagged_hits = np.where(flag[:,None],follow,base[:,None])==y[:,None]
    flag_table = [[int((wrong&f).sum()),int((~wrong&f).sum())] for f in (flag,~flag)]
    enrich = float(fisher_exact(flag_table,alternative="greater")[1])
    gains = (follow.diagonal()==y).astype(int)-(~wrong).astype(int)
    random = np.random.default_rng(23003).permuted(np.broadcast_to(gains,(DRAWS,n)),axis=1)
    check = cost+2*flag
    main = paired(~wrong,hit)
    against_reopen = paired(reopened==y,hit)
    shuf = null(shuffle_hits(flagged_hits,23001),hit.sum())
    passes = enrich<.05 and main["p"]<.05
    stats = dict(panel=metric(base,y,cost),input_order_checks=sum(control),
                 vs_native=paired(d["pair"][:,0]==y,~wrong),
                 shuffled_primary=null(shuffle_hits(np.array(primary),22001),(~wrong).sum()),
                 flagged=int(flag.sum()),flagged_unflagged_wrong_correct=flag_table,enrichment_p=enrich,
                 errors_outside_pair=int((wrong&outside).sum()),outside_repaired=int((hit&outside).sum()),
                 inside_repaired=int((hit&wrong&~outside).sum()),
                 expanded=metric(final,y,check),vs_panel=main,expansion_gate=passes,
                 reopen_only=metric(reopened,y,cost),vs_reopen=against_reopen,
                 fixed_extra=metric(np.where(flag,fixed,base),y,check),
                 vs_fixed_extra=paired(np.where(flag,fixed,base)==y,hit),
                 all_expanded=metric(follow.diagonal(),y,cost+2),
                 random_flags=null(random[:,:flag.sum()].sum(1)+(~wrong).sum(),hit.sum()),
                 shuffled_reserve=shuf,within_first_shuffle=null(shuffle_hits(flagged_hits,23002,base),hit.sum()),
                 new_evidence_gate=passes and against_reopen["p"]<.05 and shuf["upper_p"]<.05)
    stats["by_family"] = {k:[int((y==i).sum()),int((~wrong & (y==i)).sum()),int((hit & (y==i)).sum())]
                          for i,k in enumerate(cats)}
    # Post-plan diagnostics. How many recoverable errors did the flag miss?
    stats["review_opportunities"] = {
        key:paired(base[mask]==y[mask],follow.diagonal()[mask]==y[mask])
        for key,mask in (("flagged",flag),("unflagged",~flag))}
    stats["zero_checks"] = int((cost==0).sum())
    return stats,rec,base,cost,final


def study():
    model,sets = e.load()
    locked = e.lock(model,sets["dev"])
    test = sets["test"]
    d = e.blind(model,test["x"])
    y = test["gold"]
    n = len(y)
    fixed = np.tile([e.NAMES.index(key) for key in locked["fixed"]],(n,1))
    a,ra,pa,ca,fa = evaluate(model,test,d,d["directional"],locked)
    b,rb,pb,cb,fb = evaluate(model,test,d,fixed,locked)
    delta = cb-ca
    sims = np.random.default_rng(22002).choice([-1,1],size=(DRAWS,n))@delta
    acc = paired(pb==y,pa==y)
    cost = null(sims,delta.sum())
    summary = dict(test=n,draws=DRAWS,native=int((d["pair"][:,0]==y).sum()),
                   pair_ceiling=int((d["pair"]==y[:,None]).any(1).sum()),
                   directional=a,fixed=b,directional_vs_fixed=acc,checks_saved=int(delta.sum()),
                   cost_null=cost,superiority=acc["p"]<.05 and cost["upper_p"]<.05,
                   expanded_directional_vs_fixed=paired(fb==y,fa==y))
    # Exact answer-template reuse can make transfer look easier than it is.
    source = e.q.load(e.BASE/"presets.json")["rows"]
    seen = {r[3]+r[4] for r in source if r[2]!="test"}
    profiles = [r[3]+r[4] for r in source if r[2]=="test"]
    novel = np.array([v not in seen for v in profiles])
    summary["novel_profiles"] = dict(n=int(novel.sum()),distinct_total=len(set(profiles)),
        native=int((d["pair"][novel,0]==y[novel]).sum()),
        directional=metric(pa[novel],y[novel],ca[novel]),
        fixed=metric(pb[novel],y[novel],cb[novel]),
        expanded_directional=int((fa[novel]==y[novel]).sum()),
        expanded_fixed=int((fb[novel]==y[novel]).sum()))
    return summary,dict(directional=ra,fixed=rb)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    out = p.parse_args().out
    out.mkdir(parents=True)
    stats,rows = study()
    e.q.write(out/"results.json",stats)
    e.q.write(out/"readings.json",rows)
    template = Path(__file__).with_name("expansion.html").read_text(encoding="utf8")
    import json
    payload = json.dumps(dict(stats=stats,rows=rows),allow_nan=False).replace("<","\\u003c")
    (out/"audit.html").write_text(template.replace("__DATA__",payload),encoding="utf8")
