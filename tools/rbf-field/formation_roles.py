"""Q43D/E. Predict from each source separately. Use the case key only for scoring."""

import sys
import numpy as np
import torch
from formation_data import ROOT, NAMES, PAIRS, data, r, records, load
from grounded import Grounded, action
import condition as c

torch.set_num_threads(1)


def markers(texts, names, bank):
    return np.stack([[bank[t] for t in r.probes(q, r.bind(q, names))] for q in texts])


def pairwise(m):
    return m.reshape(-1, 2, *m.shape[1:])


@torch.inference_mode()
def trace(g, model, x, patch):
    z = g.reader.frame.encode(x.reshape(-1, 1024), True)
    m = model.memory(z)
    ids = torch.ones(len(z), 1, dtype=torch.long)

    # Intervene on writes from memory. The token stream is recomputed.
    def run(first, second):
        out = []
        hooks = []

        def swap(_, args):
            h = args[0]
            kv = torch.cat([first if len(out) == 0 else second, h], dim=1)
            return h, kv, kv

        def capture(_, args, value):
            out.append(value[:, int(model.block)])

        for layer in model.layers:
            hooks.extend(
                [
                    layer.self_attn.register_forward_pre_hook(swap),
                    layer.norm2.register_forward_hook(capture),
                ]
            )
        try:
            logits = model(z, ids, tail=True)[0][:, 0]
            return (*out, logits)
        finally:
            for h in hooks:
                h.remove()

    a, b, logit = run(m, m)
    torch.testing.assert_close(
        logit, model(z, ids, tail=True)[0][:, 0], atol=2e-5, rtol=2e-5
    )
    states = dict(memory=m, layer1=a, layer2=b, logits=logit)
    if patch:
        mean = pairwise(m).mean(1).repeat_interleave(2, 0)
        odd = m - mean
        flip = pairwise(m).flip(1).reshape_as(m)

        def last(u, v):
            return run(u, v)[1]

        states.update(
            erased=last(mean, mean),
            reversed=last(flip, flip),
            restored=last(mean + odd, mean + odd),
            firstOnly=last(m, mean),
            secondOnly=last(mean, m),
        )
        noise = torch.randn(
            odd[::2].shape, generator=torch.Generator().manual_seed(4307)
        )
        noise = noise * (
            torch.linalg.vector_norm(odd[::2], dim=-1, keepdim=True)
            / torch.linalg.vector_norm(noise, dim=-1, keepdim=True)
        )
        u = mean + torch.stack((noise, -noise), 1).reshape_as(m)
        states["random"] = last(u, u)
        for j, k in enumerate(["native", "lens", "rbf", "mass", "signed", "walsh"]):
            u = mean.clone()
            u[:, j] = m[:, j]
            states[k] = last(u, u)
        assert torch.allclose(states["restored"], b, atol=2e-5)
        # Teacher-forced prefix sensitivity. No true name or predicate provided.
        for j in (1, 2, 3):
            prefix = torch.tensor([[1] + [3] * j]).expand(len(z), -1)
            states["prefix" + str(j)] = model(z, prefix, tail=True)[0][:, 0]
    return {
        k: pairwise(h.reshape(len(z), -1)).numpy().astype(float)
        for k, h in states.items()
    }


def direction(p):
    return r.unit(p[:, 0] - p[:, 1])


def readouts(train, test, y):
    out = {}
    for k, values in test.items():
        base = k if k in train else "layer2"
        if k.startswith("prefix"):
            base = "logits"
        X = direction(train[base])
        w = X.T @ r.kernel_fit(X @ X.T, y)
        out[k] = direction(values) @ w
    return out


def predict():
    qs, x, bank, anchors = load()
    reader = r.Reader()
    # One example per canonical training form, as in Q41.
    seen = {}
    for q, a, v, b in data.rows("train"):
        seen.setdefault(r.probes(q, (a, b))[0], (q, 1 if a < b else -1))
    assert len(seen) == 72
    train, y = zip(*seen.values())
    ref = markers(train, data.roster("train"), reader.bank)
    test = markers(qs, NAMES, bank)
    g = Grounded("E")
    m = {}
    for which, model in [("D", g.reader.model), ("C", g.reader.verifier)]:
        scores = readouts(
            trace(g, model, ref, False), trace(g, model, test, True), np.array(y)
        )
        m.update({which + "-" + k: u for k, u in scores.items()})
    # A typed pointer copies from two sorted name slots. Direction alone orders them.
    rows = []
    lines = data.anchors(NAMES)
    for i, (q, z) in enumerate(zip(qs, x)):
        near, pooled, u, _ = reader.pooled.infer(z, NAMES, anchors)
        vals = np.sort(anchors @ z)
        gap = float(vals[-1] - vals[-2])
        gain = reader.gain(u)
        pair = r.bind(q, NAMES)
        src, what, _ = reader.source.infer(q, pair, bank)
        pred = dict(
            cosine=near,
            pooled=pooled,
            combined=src["combined"],
            marker=src["marker"],
            first=src["first"],
        )
        pred.update(
            {
                k: r.triple(pair, r.best(what), float(margin[i]))
                for k, margin in m.items()
            }
        )
        proposal = pred["D-layer2"]
        assert pred["D-erased"] is None and pred["D-restored"] == proposal
        if proposal:
            assert pred["D-reversed"] == proposal[::-1]
        text = action(*proposal)[0] if proposal else None
        # Use the independent embedding already computed for every candidate string.
        returned = None
        if text:
            vec = anchors[lines.index(text)]
            returned = reader.pooled.infer(vec, NAMES, anchors)[1]
        pred["return"] = returned

        def ids(a, b):
            return [g.ids.get(w, 3) for w in c.words(a + " pays " + b + ".")]

        rows.append(
            dict(
                hash=data.digest(q.encode()),
                gap=gap,
                gain=gain,
                pred=pred,
                utterance=text,
                collision=ids(*pair) == ids(*pair[::-1]),
                margins={k: round(float(v[i]), 8) for k, v in m.items()},
            )
        )
    # The ranking consumes only pre-purchase features, never marker votes.
    for key, order in [
        ("ambiguity", np.argsort([a["gap"] for a in rows], kind="stable")),
        ("learned", np.argsort([-a["gain"] for a in rows], kind="stable")),
    ]:
        for rank, j in enumerate(order):
            rows[j][key] = int(rank)
    data.save(ROOT / "predictions.json", rows)


def score():
    rows = data.read(ROOT / "predictions.json")
    gold = records()
    assert [z["hash"] for z in rows] == [data.digest(q.encode()) for q, *_ in gold]
    idx = {(a, v, b, j): i for i, (_, a, v, b, j) in enumerate(gold)}
    mate = np.array([idx[b, v, a, j] for _, a, v, b, j in gold])
    para = np.array(
        [[i, idx[a, v, b, 3]] for i, (_, a, v, b, j) in enumerate(gold) if j == 2]
    )
    truth = [list(t[1:4]) for t in gold]
    groups = np.array([[i for i, t in enumerate(gold) if t[2] == v] for v in r.VERBS])
    draw = np.random.default_rng(4308).integers(12, size=(9999, 12))

    def ci(a, b):
        delta = (a - b.astype(float))[groups].sum(1)
        return np.percentile(delta[draw].sum(1), [2.5, 97.5]).tolist()

    hit = {}
    scores = {}
    for k in rows[0]["pred"]:
        p = [row["pred"][k] for row in rows]
        h = np.array([a == b for a, b in zip(p, truth)])
        hit[k] = h
        scores[k] = dict(
            exact=int(sum(h)),
            both=int(sum(h & h[mate]) // 2),
            swapped=sum(bool(a) and a[::-1] == p[j] for a, j in zip(p, mate)) // 2,
            identity=sum(
                bool(a) and set(a[::2]) == set(b[::2]) for a, b in zip(p, truth)
            ),
            actor=sum(bool(a) and a[0] == b[0] for a, b in zip(p, truth)),
            verb=sum(bool(a) and a[1] == b[1] for a, b in zip(p, truth)),
            abstain=p.count(None),
            voiceBoth=int(h[para].all(1).sum()),
            voiceSame=sum(bool(p[i]) and p[i] == p[j] for i, j in para),
            byVerb=h[groups].sum(1).tolist(),
        )
    base = hit["pooled"]
    assisted = hit["combined"]
    choices = {}
    deltas = {}
    for name in ("ambiguity", "learned"):
        mask = np.array([z[name] < 48 for z in rows])
        assert sum(mask) == 48
        h = np.where(mask, assisted, base)
        deltas[name] = h
        choices[name] = dict(
            exact=int(sum(h)),
            repairs=int(sum(h & ~base)),
            harms=int(sum(~h & base)),
            utility=float(sum(h) - 48 * r.COST),
        )
    result = dict(
        scores=scores,
        collisions=sum(z["collision"] for z in rows),
        budget=choices,
        random=float((base.sum() + assisted.sum()) / 2),
        geometryMinusLearned=ci(deltas["ambiguity"], deltas["learned"]),
        DminusMarker=ci(hit["D-layer2"], hit["marker"]),
    )
    data.save(ROOT / "roles.json", result)
    print({k: v for k, v in result.items() if k != "scores"})
    print({k: v["exact"] for k, v in scores.items()})


if __name__ == "__main__":
    dict(predict=predict, score=score)[sys.argv[1]]()
