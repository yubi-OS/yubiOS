"""Outcome join. Can run without any raw vector, model weights or neural modules."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from q48_data import block, D, TEST, digest, save


def read(path):
    return json.loads(path.read_text())


def rate(x, n, draws):
    x, n = np.asarray(x), np.broadcast_to(n, len(x))
    den = n[draws].sum(1)
    vals = x[draws].sum(1)[den > 0]/den[den > 0]
    return dict(count=int(x.sum()), n=int(n.sum()),
                rate=float(x.sum()/n.sum()) if n.sum() else None,
                ci=np.quantile(vals, [.0125, .9875]).tolist() if len(vals) else None)


def compare(a, b, n, draws):
    delta = np.array(a)-np.array(b)
    out = rate(delta, n, draws)
    # Test action menus recur every 12 blocks. Treat each shared menu as a cluster.
    clusters = delta.reshape(3, 12).sum(0)
    out["menuCI"] = rate(clusters, 3*n, draws[:, :12] % 12)["ci"]
    out["omitOne"] = [float((delta.sum()-j)/(35*n)) for j in (delta.max(), delta.min())]
    out["winsTiesLosses"] = [int((np.sign(delta) == r).sum()) for r in (1, 0, -1)]
    return out


def text_control(clause, events):
    # Restricted relative-clause parser with text access, no vector or direction ID.
    tokens = clause.rstrip(".").split()
    if "one" in tokens:
        j = tokens.index("one")
        first, tail = tokens[j-3], tokens[j+1:]
    else:
        j = tokens.index("it")+2
        if tokens[j] == "by":
            return events.index((tokens[j+1], tokens[-1], tokens[j+3]))
        first, tail = tokens[j], tokens[j+1:]
    if tail[0] == "by":
        triple = (first, tail[-1], tail[2])
    elif tail[0] == "whom":
        triple = (tail[1], tail[2], first)
    elif tail[1] == "was":
        triple = (tail[-1], tail[2], first)
    else:
        triple = (first, tail[1], tail[2])
    return events.index(triple)


def join(i, plan, paid, back):
    texts, events, states, visible = block(i)
    ids = np.array([2*j+d for j in visible for d in (0, 1)])
    t = np.repeat(np.arange(12), 8)
    y = np.r_[t, [-1]*4]
    keep = np.isin(t, ids)
    proposal = ids[np.array(plan["local"])]
    assert np.array_equal(plan["local"], back["pred"]["native"])
    d = {}
    ok = {}
    for name, ans in back["pred"].items():
        a = ids[ans][:96]
        correct = (a == t) & keep
        ok[name] = correct
        pairs = correct.reshape(6, 2, 8).all(1)
        d[name] = dict(hits=int(correct.sum()), pairs=int(pairs.sum()),
                       byFrame=pairs.sum(0).tolist(),
                       wrongEvent=int(((a//2 != t//2) & keep).sum()),
                       reverse=int(((a == (t ^ 1)) & keep).sum()),
                       original=int((ids[back["original"][name]][:96] == t).sum()))
    shared = (np.array(back["pred"]["native"][:96]) == back["pred"]["phase"][:96])
    missed = keep & ~ok["native"] & shared
    st = dict(shared=int(missed.sum()), nearest=int((missed & ok["nearest"]).sum()),
              signed=int((missed & ok["signed"]).sum()))
    voice = (np.arange(96)//2) % 2
    forced = ids[np.array(back["voices"])[:96]]
    rows = np.arange(96)
    admit = np.array(back["admit"], bool)
    removed = np.array(back["deleted"], bool)
    controls = dict(matched=int((forced[rows, voice] == t).sum()),
                    opposite=int((forced[rows, 1-voice] == t).sum()),
                    visibleAdmit=int(admit[:96][keep].sum()),
                    absentAdmit=int(admit[:96][~keep].sum()),
                    nonassertAdmit=int(admit[96:].sum()),
                    replacedAdmit=sum(int(removed[j, :96][t == a].sum()) for j in range(5)
                                      for a in ids[2*j:2*j+2]),
                    parsed=int(sum(text_control(s, events) == j//8 for j, s in
                               enumerate(texts["queries"][:96]) if keep[j])))
    ret = {n: ids[np.array(a)].reshape(12, 2) for n, a in back["returns"].items()}
    exact = ids[np.array(back["exact"]["nearest"])].reshape(12, 2)
    for j, v in enumerate(["active", "passive"]):
        controls["exact"+v] = int((exact[ids, j] == ids).sum())
        controls["alt"+v] = int((ret["nearest"][ids, j] == ids).sum())
    table = np.array(plan["table"])
    assert table.shape == (10, 4) and table.min() >= 0
    np.testing.assert_allclose(table.sum(1), 1., atol=1e-8)
    change = table[:, 1]-table[:, 2] > .025
    active, passive = (ret["nearest"][ids] == ids[:, None]).T
    target = 2*passive.astype(int)+active
    def result(rule):
        return [int((rule & ~passive & active).sum()), int((rule & passive & ~active).sum())]
    calibration = dict(n=int(change.sum()), default=int(passive.sum()),
                       selected=result(change), direct=result(np.array(plan["direct"]) > .025),
                       forecast=table[change, 1:3].sum(0).tolist(),
                       brier=float(((table-np.eye(4)[target])**2).sum(1).mean()))
    queues = {}
    expected = np.array(plan["expected"])
    assert set(paid) == {"gap", "value", "uniform", "audit"}
    for name, log in paid.items():
        assert [j for j, *_ in log] == plan["queues"][name]
        assert len(log) == len(set(row[0] for row in log)) == 50
        count = Counter()
        for j, requested, reply, size in log:
            assert requested == proposal[j]
            state = states[y[j]//2] if j < 96 else ("negative" if j == 96 else "unknown")
            if state in ("conflict", "unknown"):
                outcome = state
            else:
                outcome = "yes" if y[j] == requested else "no"
            assert outcome == reply and ((0 < size <= 8192) if reply == "yes" else size == 0)
            count[reply] += 1
            if reply != "yes":
                continue
            count["unsupported"] += int(state != "yes" or requested != y[j])
            count["bytes"] += size
            count["messageBytes"] += len(texts["messages"][2*requested+1].encode())
            for reader, choices in ret.items():
                count[reader] += int(choices[requested, 1] == y[j])
            g = 1-int(change[np.flatnonzero(ids == requested)[0]])
            count["selector"] += int(ret["nearest"][requested, g] == y[j])
        record = {k: count[k] for k in ("yes", "no", "unknown", "conflict", "unsupported",
                                       "bytes", "messageBytes", *ret, "selector")}
        record["forecast"] = float(expected[plan["queues"][name]].sum())
        queues[name] = record
    return dict(readers=d, controls=controls, shared=st, paid=queues, switches=calibration)


def analyze(folder):
    frozen = read(folder/"plan.json")
    pay, back = read(folder/"paid.json"), read(folder/"back.json")
    blocks = [join(i, p, log, row) for i, p, log, row in
              zip(TEST, frozen["plans"], pay, back["blocks"], strict=True)]
    draws = np.random.default_rng(4808).integers(36, size=(20000, 36))
    def values(*path):
        result = blocks
        for k in path:
            result = [row[k] for row in result]
        return np.array(result)
    def totals(*path):
        obj = blocks[0]
        for k in path:
            obj = obj[k]
        return {k: values(*path, k).sum(0).tolist() for k in obj}
    r = {n: totals("readers", n) for n in blocks[0]["readers"]}
    def hit(n):
        return values("readers", n, "pairs")
    paired = {n: compare(hit("signed"), hit(n), 40, draws) for n in r if n != "signed"}
    supports = lambda a: a["rate"] >= .05 and a["ci"][0] > 0
    delta = np.subtract(r["signed"]["byFrame"], r["nearest"]["byFrame"]).reshape(2, 4)
    receiver = all(map(supports, paired.values())) and bool((delta.sum(0) >= 0).all())
    schedules = {n: totals("paid", n) for n in blocks[0]["paid"]}
    def paid(n, reader="nearest"):
        return values("paid", n, reader)
    contrasts = {n: compare(paid("value"), paid(n), 100, draws) for n in ("gap", "uniform")}
    safe = not any(z["unsupported"] for z in schedules.values())
    upper = 1-.05**(1/36) if safe else 1.
    # Marginal bound conditional on independent blocks. Also present the coarser menu bound.
    delivery = safe and upper < .10 and all(map(supports, contrasts.values()))
    crossed = compare(paid("value", "signed"), paid("gap"), 100, draws)
    sent = np.array(back["prose"])
    assert sent.shape == (15, 30)
    within = sent[np.arange(15)[:, None], 2*np.arange(15)[:, None]+[0, 1]]
    prose = dict(n=15, exact=int((sent.argmax(1) == 2*np.arange(15)).sum()),
                 pair=int((within[:, 0] > within[:, 1]).sum()))
    switches = totals("switches")
    switches["brier"] /= 36
    return dict(receiverPass=receiver, deliveryPass=delivery, readers=r,
                controls=totals("controls"), paired=paired, shared=totals("shared"),
                sharedRecovery=rate(values("shared", "nearest"), values("shared", "shared"), draws),
                switches=switches, schedules=schedules, contrasts=contrasts, crossed=crossed,
                unsafeBlockUpper=upper, unsafeMenuUpper=1-.05**(1/12) if safe else 1.,
                prose=prose, blocks=blocks)


if __name__ == "__main__":
    result = analyze(D)
    if "--write" in sys.argv:
        save(D / "results.json", result)
    else:
        assert result == read(D / "results.json")
        print("Verified Q48 outcome join and paired intervals")
