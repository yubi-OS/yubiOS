"""Minimum subset under Q29's disjoint pairs. Read retrospective cases from Node."""
import json
import sys

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def minimum(p, target, blocks):
    # Each block lists mutually exclusive nonempty choices. All zero means skip.
    choices = [entry for block in blocks for entry in block]
    fields, likelihood = zip(*choices)
    cost = np.array(list(map(len, fields)))
    group = np.repeat(np.arange(len(blocks)), list(map(len, blocks)))
    loglike = np.log(np.array(likelihood))
    rivals = np.arange(len(p)) != target
    margins = (loglike[:, target, None] - loglike[:, rivals]).T
    rhs = np.log(p[rivals]) - np.log(p[target])
    constraints = [
        LinearConstraint(group == np.arange(len(blocks))[:, None], 0, 1),
        LinearConstraint(margins, rhs - 1e-9, np.inf)
    ]
    for _ in range(100):
        opt = milp(cost, integrality=np.ones(len(cost)), bounds=Bounds(0, 1),
                   constraints=constraints, options={'mip_rel_gap': 0.})
        if opt.status == 2:
            return None
        if not opt.success:
            raise ArithmeticError(opt.message)
        mask = opt.x > .5
        path = sorted(j for i in np.flatnonzero(mask) for j in fields[i])
        if opt.mip_dual_bound <= len(path) - 1 + 1e-7:
            raise ArithmeticError("uncertified minimum")
        if (p * np.array(likelihood)[mask].prod(axis=0)).argmax() == target:
            return path
        # Exclude a numerical near-tie rejected by the direct winner.
        constraints.append(LinearConstraint(np.where(mask, -1., 1.), 1-mask.sum(), np.inf))
    raise ArithmeticError("too many ambiguous ties")


def solve(row):
    p, gold, blocks, purchased = row
    menus = [blocks]
    for panel in (range(35), range(35, 76), *purchased):
        subset = [[v for v in b if all(j in panel for j in v[0])] for b in blocks]
        menus.append([b for b in subset if b])
    return [minimum(np.array(p), gold, menu) if menu else None for menu in menus]


if __name__ == '__main__':
    print(json.dumps([solve(row) for row in json.load(sys.stdin)]))
