"""Post-plan audit. Collapse repeated edges and bound one-answer recoverability."""
import json
from collections import Counter, defaultdict

import numpy as np

import transition as t


def audit(panel):
    train,x,probes,fields,ids = t.data(panel)
    f = t.frame(train,x,probes)
    titles = t.q.load(t.prior.ROOT/"occupations.json")["rows"]
    source = t.q.load(t.ROOT/"skills.json")["rows"] if panel=="skills" else titles
    y = np.searchsorted(f["classes"],[titles[i][0][:2] for i in ids])
    bits = np.array([list(map(int,source[i][-1])) for i in ids])
    old = f["p"].argmax(1)
    row,col = np.indices(bits.shape)
    dest = f["winner"][row,col,bits]
    wrong = old!=y
    possible = wrong & (f["winner"]==y[:,None,None]).any((1,2))
    reachable = wrong & (dest==y[:,None]).any(1)
    if np.any(reachable & ~possible):
        raise ArithmeticError("attainable class missing")
    edges = Counter()
    patterns = Counter()
    examples = []
    for i in range(len(y)):
        paths = defaultdict(list)
        for j,b in enumerate(dest[i]):
            if b!=old[i]:
                paths[int(b)].append(j)
        if not paths:
            continue
        events = set()
        details = []
        for b,indices in paths.items():
            outcome = "harm" if not wrong[i] else "repair" if b==y[i] else "wrong"
            edges[outcome] += 1
            events.add(outcome)
            j = indices[0]
            details.append(dict(destination=f["classes"][b],event=outcome,n=len(indices),
                                example=fields[j][1],answer=bool(bits[i,j])))
        patterns["+".join(sorted(events))] += 1
        if len(events)>1:
            examples.append(dict(title=titles[ids[i]][1],gold=f["classes"][y[i]],
                                 source=f["classes"][old[i]],destinations=details))
    return dict(initial_errors=int(wrong.sum()),no_branch=int(sum(wrong & ~possible)),
                possible_unrealized=int(sum(possible & ~reachable)),recoverable=int(reachable.sum()),
                ceiling=int((~wrong|reachable).sum()),unique_edges=dict(edges),patterns=dict(patterns),
                mixed=examples)


if __name__=="__main__":
    print(json.dumps({p:audit(p) for p in t.PANELS},indent=2))
