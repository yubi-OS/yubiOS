"""Exploratory Q21 diagnostic. Is proximity to equal occupancy a useful warning?"""
import numpy as np
from pole_study import cohorts, q


def ambiguity(p):
    np.testing.assert_allclose(p.sum(1), 1.,atol=1.e-12,rtol=0)
    # sqrt maps the simplex into the positive orthant of the unit sphere.
    return np.sqrt(p).sum(1)/np.sqrt(p.shape[1])


def compare(scores, event):
    """Probability a positive example outranks a negative, with half credit for ties."""
    delta = scores[event,None]-scores[None,~event]
    return float(((delta>0).sum()+0.5*(delta==0).sum())/delta.size)


def audit():
    bank,labels,_,_ = q.datasets()
    out = {}
    for name, (_,_,x,answers,gold) in cohorts():
        model = q.direction(bank,labels,x,q.probe_bank())
        wrong = model["pair"][:,0] != gold
        final_error = q.decision(model,answers)[0] != gold
        # A near-zero prior is ambiguous since A always leads or ties B.
        scores = dict(negative_margin=model["prior"])
        for chart,stat in model["stats"].items():
            p = stat["occupancy"]
            u = ambiguity(p)
            np.testing.assert_allclose(np.sum((np.sqrt(p)-1/np.sqrt(p.shape[1]))**2,1),2-2*u)
            scores[chart] = u
        out[name] = {key:dict(initial_error_auc=compare(v,wrong),
                              final_error_auc=compare(v,final_error),
                              repair_among_initial_errors_auc=compare(v[wrong],~final_error[wrong]))
                     for key,v in scores.items()}
    return out


if __name__=="__main__":
    import json
    print(json.dumps(audit(),indent=2))
