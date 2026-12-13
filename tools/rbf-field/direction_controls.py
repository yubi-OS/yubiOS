"""Additional question-policy controls following the Q20 primary test."""
from itertools import combinations
import numpy as np
from direction import DRAWS, HERE, QUERIES, NAMES, decision, distribution, experiment, load, paired, select, write


def controls():
    rows,d,req = experiment()
    assert req == load(HERE / "requests.json")
    gold = {r["id"]:r["label"] for r in load(QUERIES)}
    truth = np.array([gold[r["id"]] for r in rows])
    answers = load(HERE / "answers.json")
    ans = np.array([[name in answers[r["id"]] for name in NAMES] for r in rows])
    a,b = d["pair"].T
    w = d["weights"]["full"]
    votes = ans*w
    hits = lambda ids: np.where(d["prior"] + np.take_along_axis(votes,ids,axis=1).sum(1)>0,b,a)==truth
    asked = select(w)
    target = hits(asked)
    rank = lambda indices: np.argsort(-np.bincount(indices.ravel(),minlength=len(NAMES)),kind="stable")[:4]
    common = rank(asked)
    by_pair = np.empty_like(asked)
    group = np.unique(np.sort(d["pair"],axis=1),axis=0,return_inverse=True)[1].reshape(-1)
    rng = np.random.default_rng(34221)
    swaps = np.zeros(DRAWS,dtype=int)
    for key in np.unique(group):
        ii = np.flatnonzero(group==key)
        by_pair[ii] = rank(asked[ii])
        shuffled = ii[rng.random((DRAWS,len(ii))).argsort(1)]
        values = votes[ii[None,:,None],asked[shuffled]].sum(2)
        swaps += (np.where(d["prior"][ii]+values>0,b[ii],a[ii])==truth[ii]).sum(1)
    fixed = np.array(list(combinations(range(len(NAMES)),4)))
    counts = (np.where(d["prior"][:,None]+votes[:,fixed].sum(2)>0,b[:,None],a[:,None])==truth[:,None]).sum(0)
    native = (d["weights"]["native"] + d["axes"][:,:,0,:].mean(2))/2
    d["weights"]["no_lens"] = native
    report = dict(common=[NAMES[i] for i in common], common_score=paired(a==truth,hits(common[None,:])),
        pair_common_score=paired(a==truth,hits(by_pair)), full_vs_pair_common=paired(hits(by_pair),target),
        within_pair_request_shuffle=distribution(swaps,int(target.sum())),
        fixed_count=len(fixed), fixed_max=int(counts.max()), fixed_at_least_target=int((counts>=target.sum()).sum()),
        no_lens=paired(a==truth,decision(d,ans,"no_lens")[0]==truth))
    # Post-hoc diagnostic. Choose a cheap fixed set using the first bank only.
    from direction_transfer import inputs
    _, other, _, bits, other_truth = inputs()
    first,second = other["pair"].T
    def transfer(js):
        delta = (other["weights"]["full"] * bits)[:,js].sum(1)
        best = np.where(other["prior"] + delta > 0, second, first)
        return paired(first==other_truth, best==other_truth)
    retrospective = fixed[counts.argmax()]
    report["posthoc_transfer"] = dict(
        common=transfer(common), best_primary_names=[NAMES[i] for i in retrospective],
        best_primary_on_nested=transfer(retrospective))
    return report


if __name__=="__main__":
    import json
    print(json.dumps(controls(),indent=2))
