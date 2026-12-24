"""Public, post-freeze diagnostics. Distinguish cue following and semantic failure."""
import sys
import numpy as np
from q48_data import TEST, D, save, block
from q48_audit import read


def check(folder):
    plans = read(folder/"plan.json")["plans"]
    logs = read(folder/"paid.json")
    back = read(folder/"back.json")
    menu = {}
    policy = {}
    safety = {}
    tables, truth, known = [], [], []
    uniform_total = 0.
    for i, p, log, b in zip(TEST, plans, logs, back["blocks"], strict=True):
        _, events, states, visible = block(i)
        ids = np.array([2*j+r for j in visible for r in (0, 1)])
        y = np.arange(96)//8
        for name, votes in b["pred"].items():
            pred = ids[votes][:96]
            group = menu.setdefault(name, np.zeros((4, 3), int))
            for g in range(4):
                sel = (np.arange(96)%4 == g) & np.isin(y, ids)
                group[g] += [sum(pred[sel] == y[sel]), sum(pred[sel] == (y[sel]^1)),
                             sum(pred[sel]//2 != y[sel]//2)]
        for name in ("nearest", "signed"):
            pred = ids[b["pred"][name]][:96]
            admitted = np.array(b["admit"][:96], bool)
            ok = np.isin(y, ids)
            counts = safety.setdefault(name, np.zeros(4, int))
            counts += [sum(admitted & (pred == y)), sum(admitted & ok & (pred != y)),
                       sum(admitted & ~ok), sum(~admitted & ok)]
        choices = ids[b["returns"]["nearest"]].reshape(12, 2)
        choices = choices[ids] == ids[:, None]
        tables.extend(p["table"])
        truth.extend(2*choices[:, 1].astype(int) + choices[:, 0])
        known.extend([states[t//2] == "yes" for t in ids])
        for key, ledger in log.items():
            summary = policy.setdefault(key, np.zeros(4, float))
            for position, (j, t, reply, _) in enumerate(ledger):
                success = reply == "yes" and choices[np.flatnonzero(ids == t)[0], 1]
                forecast = p["expected"][j]
                summary += [forecast, int(success), (forecast-int(success))**2, 1]
                if key == "audit":
                    # Conditional inclusion 1 for the top 40 and 1/6 for the other 60.
                    uniform_total += int(success)*(1 if position < 40 else 6)
    for group in menu.values():
        assert (group.sum(1) == 720).all()
    tables = np.asarray(tables)
    predicted = tables[:, 1]-tables[:, 2]
    baseline, alternative = tables[:, 2:].sum(1), tables[:, [1, 3]].sum(1)
    assert np.allclose(predicted, alternative-baseline)
    assert np.all(tables[:, 1:3].sum(1) <= 1)
    switches = {}
    for name, mask in [("visible", np.ones(len(known), bool)), ("supported", np.array(known))]:
        sel = mask & (predicted > .025)
        switches[name] = dict(n=int(mask.sum()), maxGain=float(predicted[mask].max()),
            expected=tables[mask, 1:3].sum(0).tolist(),
            realized=np.bincount(np.array(truth)[mask], minlength=4)[1:3].tolist(),
            selected=int(sel.sum()), expectedSelected=tables[sel, 1:3].sum(0).tolist(),
            realizedSelected=np.bincount(np.array(truth)[sel], minlength=4)[1:3].tolist())
    s = np.array(back["prose"])
    return dict(orientation={k: v.tolist() for k, v in menu.items()},
                gate={k: v.tolist() for k, v in safety.items()}, switches=switches,
                paid={k: (v[:3]/v[3]).tolist() for k, v in policy.items()},
                auditEstimatePer100=uniform_total/36,
                proseEvent=int((s.argmax(1)//2 == np.arange(15)).sum()))


if __name__ == "__main__":
    obj = check(D)
    if "--write" in sys.argv:
        save(D/"checks.json", obj)
    else:
        assert obj == read(D/"checks.json")
