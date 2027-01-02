"""Run in order. Save predictions before consulting evidence or scoring outcomes."""
import sys
from pathlib import Path
import numpy as np

from q45_freeze import Source
from q48_data import block, D, FIT, CAL, TEST, digest, save
from q48_model import (READERS, inputs, load, matrix, propose, reference, scores, train)


def material(root):
    protocol = load(D / "protocol.json")
    for name, h in protocol["textHashes"].items():
        if digest(root / (name+".json")) != h:
            raise ValueError("text binding")
    return {name: digest(root / (name+".f32")) for name in protocol["textHashes"]}


def fit(root):
    model = train(root)
    model["inputs"] = {str(i): digest(root / f"{i}.f32") for i in (*FIT, *CAL)}
    return model


def schedule(root, lock):
    data = material(root)
    if any(data[k] != v for k, v in lock["inputs"].items()):
        raise ValueError("fit drift")
    ref = reference(root)
    plans = []
    for i in TEST:
        x, k, *_ = inputs(root, i)
        plans.append(propose(ref, x, k, lock, 480000+i))
    return dict(inputs=data, plans=plans)


def records(events, states):
    facts = []
    for j, (a, v, b) in enumerate(events):
        claim = dict(actor=a, verb=v, patient=b, negative=False, event="Report")
        state = states[j//2]
        claims = ([] if state == "unknown" else [claim, dict(claim, actor=b, patient=a)]
                  if state == "conflict" else [claim])
        facts.extend([claims]*8)
    # Explicit negation, absent agent, reported denial and unspecified action.
    facts.extend([[dict(facts_claim(events[0]), negative=True)], [], [], []])
    return facts


def facts_claim(event):
    a, v, b = event
    return dict(actor=a, verb=v, patient=b, negative=False, event="Report")


def pay(root, frozen):
    if frozen["inputs"] != material(root):
        raise ValueError("input drift")
    replies = []
    for i, plan in zip(TEST, frozen["plans"], strict=True):
        texts, events, state, _ = block(i)
        _, _, ids, *_ = inputs(root, i)
        # Use the original float32 input, not its normalized scoring copy.
        raw = np.fromfile(root / f"{i}.f32", "<f4").reshape(-1, 1024)[72:172]
        log = {}
        for name, queue in plan["queues"].items():
            if len(set(queue)) != 50 or len(queue) != 50:
                raise ValueError("budget")
            source = Source(raw, records(events, state), events)
            rows = []
            for j in queue:
                t = int(ids[plan["local"][j]])
                reply = source.ask(j, t)
                n = 0
                if reply == "yes":
                    u, active, n = source.sent[j]
                    a, v, b = events[u]
                    receipt = f"Report — {b} was {v} by {a}."
                    assert active == texts["messages"][2*u] and u == t
                    assert receipt == texts["messages"][2*t+1] and 0 < n <= 8192
                rows.append([j, t, reply, n])
            log[name] = rows
        replies.append(log)
    return replies


def isolated(ref, x, k, lock):
    # No event IDs, test labels, claims, originating query, or neighboring messages.
    s, raw = scores(ref, x, k, lock)
    return {n: a.argmax(1) for n, a in s.items()}, raw


def readback(root, lock, frozen):
    if frozen["inputs"] != material(root):
        raise ValueError("input drift")
    ref = reference(root)
    out = []
    for i in TEST:
        x, k, ids, keys, spare, m = inputs(root, i)
        rng = np.random.default_rng(480600+i)
        order = rng.permutation(len(x))
        ret = rng.permutation(len(m))
        def run(z, bank, perm):
            pred, raw = isolated(ref, z[perm], bank, lock)
            undo = np.argsort(perm)
            return {n: a[undo].tolist() for n, a in pred.items()}, raw[undo]
        pred, raw = run(x, k, order)
        # Verify row independence and equivariance to reversed bank and role labels.
        test, _ = isolated(ref, x[[13]], k[::-1, [2, 3, 0, 1]], lock)
        for n in READERS:
            assert int(test[n][0]) == 9-pred[n][13]
        absent = []
        for j in range(5):
            bank = k.copy()
            bank[j] = spare[j]
            sims = x @ bank.reshape(-1, 1024).T
            absent.append((sims.max(1) >= lock["gate"]).astype(int).tolist())
        out.append(dict(pred=pred, original=run(x, keys, order)[0],
                        admit=(raw.max((1, 2)) >= lock["gate"]).astype(int).tolist(),
                        deleted=absent,
                        voices=raw.argmax(1).tolist(),
                        returns=run(m, k, ret)[0], exact=run(m, keys, ret)[0]))
    prose = matrix(root, "prose").reshape(-1, 3, 1024)
    sim = prose[:, 0] @ prose[:, 1:].reshape(-1, 1024).T
    return dict(blocks=out, prose=sim.round(9).tolist())


def freeze(root, out):
    for name, fn, args in [
        ("model", fit, ()), ("plan", schedule, ("model",)),
        ("paid", pay, ("plan",)), ("back", readback, ("model", "plan"))
    ]:
        result = fn(root, *[load(out / (a+".json")) for a in args])
        save(out / (name+".json"), result)


if __name__ == "__main__":
    name, data = sys.argv[1:]
    root = Path(data)
    if name == "model":
        res = fit(root)
    elif name == "plan":
        res = schedule(root, load(D / "model.json"))
    elif name == "paid":
        res = pay(root, load(D / "plan.json"))
    elif name == "back":
        res = readback(root, load(D / "model.json"), load(D / "plan.json"))
    else:
        raise ValueError(name)
    save(D / (name+".json"), res)
