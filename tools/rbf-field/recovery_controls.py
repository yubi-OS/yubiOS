"""Post-plan diagnostics for the secondary single-coordinate allocator."""
import heapq
import json
import random

import numpy as np

from recovery import e, plans, single_value, schedule
from recovery_study import DRAWS, grouped, null, paired


def precompute(plan):
    """Compile each possible answer path. Nodes contain no gold or actual replies."""
    rates = plan["rates"]
    def node(p,exclude=None):
        g = single_value(p,rates).round(12)
        if exclude is not None:
            g[exclude] = -np.inf
        j = int(g.argmax())
        if g[j]<=0:
            return None
        branches = []
        for likelihood in (1-rates[:,j],rates[:,j]):
            post = p*likelihood
            post /= post.sum()
            branches.append((int(post.argmax()),node(post,j) if exclude is None else None))
        return (-float(g[j]),j,branches)
    return [node(p) for p in plan["p"]]


def simulate(nodes,free,budget,bits,donors,rng=None):
    # Give the random scheduler the same positive-gain choices and stopping rule.
    # Only the choice of which eligible record to serve next is randomized.
    queue = [(node[0],i,node) for i,node in enumerate(nodes) if node]
    if rng is None:
        heapq.heapify(queue)
    pred = free.copy()
    for count in range(budget):
        if not queue:
            return pred,count
        if rng is None:
            _,i,node = heapq.heappop(queue)
        else:
            j = rng.randrange(len(queue))
            queue[j],queue[-1] = queue[-1],queue[j]
            _,i,node = queue.pop()
        pred[i],child = node[2][bits[donors[i]][node[1]]]
        if child:
            entry = (child[0],i,child)
            if rng is None:
                heapq.heappush(queue,entry)
            else:
                queue.append(entry)
    return pred,budget


def audit():
    report = {}
    for key,_,t,plan in plans():
        y = t["gold"]
        k = 2*int(plan["flag"].sum())
        reserve = t["reserve"]
        pred,trace = schedule(plan,k,lambda i,j:bool(reserve[i,j]))
        full = np.array([e.decide(row["tree"],lambda j:bool(reserve[i,j]))[0]
                         for i,row in enumerate(plan["records"])])
        q23 = np.where(plan["flag"],full,plan["initial"])
        missed = (~plan["flag"]) & (plan["initial"]!=y) & (full==y)
        report[key] = out = dict(vs_q23=paired(q23==y,pred==y),
            vs_panel=paired(plan["initial"]==y,pred==y),
            missed=int(missed.sum()),recovered=int((missed&(pred==y)).sum()),
            names=[str(t["names"][i]) for i in np.flatnonzero(missed&(pred==y))],
            recovered_beyond_free=int((missed&(pred==y)&(plan["free"]!=y)).sum()))
        if "groups" in t:
            out["parent_vs_q23"] = grouped((pred==y).astype(int)-(q23==y).astype(int),t["groups"])
        if key!="nested_directional":
            continue
        nodes = precompute(plan)
        bits = reserve.tolist()
        free = plan["free"].tolist()
        indices = list(range(len(y)))
        base,count = simulate(nodes,free,k,bits,indices)
        np.testing.assert_array_equal(base,pred)
        if count!=len(trace):
            raise AssertionError("budget discrepancy")
        for label,shuffle in (("random_positive_queue",False),("shuffled_answers",True)):
            rng = random.Random(24101+int(shuffle))
            scores = []
            spent = []
            for _ in range(DRAWS):
                if shuffle:
                    rng.shuffle(indices)
                r,c = simulate(nodes,free,k,bits,indices,None if shuffle else rng)
                scores.append(int((y==r).sum()))
                spent.append(c)
            out[label] = dict(**null(np.array(scores),(pred==y).sum()),min_cost=min(spent),max_cost=max(spent))
    return report


if __name__=="__main__":
    print(json.dumps(audit(),indent=2,allow_nan=False))
