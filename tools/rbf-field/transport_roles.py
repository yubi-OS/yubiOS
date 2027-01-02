"""Infer and render a role triple. No labels, companion rows or returned text side channel."""

from pathlib import Path
import sys
import torch
import numpy as np
from grounded import Grounded
from formation_roles import markers, trace, direction
from transport import Field, axis_write, protect
from transport_data import (
    ROOT,
    PANELS,
    data,
    r,
    inputs,
    load,
    render_bank,
    surfaces,
    hypotheses,
)


class Axis:
    def __init__(self, hidden, y):
        x = direction(hidden)
        beta = x.T @ r.kernel_fit(x @ x.T, y)
        self.axis = beta / np.linalg.norm(beta)
        delta = hidden[:, 0] - hidden[:, 1]
        self.unit = np.mean(np.abs(delta @ self.axis))

    def score(self, h):
        return (h[:, 0] - h[:, 1]) @ self.axis / self.unit


class Transport:
    def __init__(self, *, prior="equal"):
        g = Grounded("E")
        self.reader = r.Reader()
        self.frame = g.reader.frame
        self.net = g.reader.model
        self.field = Field(self.frame, prior=prior)
        seen = {}
        for q, a, _, b in data.rows("train"):
            seen.setdefault(r.probes(q, (a, b))[0], (q, 1 if a < b else -1))
        queries, y = zip(*seen.values())
        X = markers(queries, data.roster("train"), self.reader.bank)
        h = trace(g, self.net, X, False)
        self.axes = {
            k: Axis(h[k], np.asarray(y)) for k in ("memory", "layer1", "layer2")
        }

    @torch.inference_mode()
    def patch(self, X, target, gain, carry, mode):
        net = self.net
        z = self.frame.encode(X.reshape(-1, 1024), True)
        ids = torch.ones(len(z), 1, dtype=torch.long)
        reports = []

        def write(key):
            probe = self.axes[key]

            def hook(_, args, h):
                # Only the first masked site in each of the paired marker streams.
                pair = h[:, 1].numpy().astype(float).reshape(len(X), 2, -1)
                raw = probe.score(pair)
                desired = protect(raw, target, gain, carry)
                if (
                    mode == "plain"
                    or (mode == "early" and key == "layer2")
                    or (mode == "late" and key == "layer1")
                ):
                    desired = raw
                if mode == "erase":
                    desired = np.zeros_like(raw)
                if mode == "constant":
                    desired = protect(raw, target, np.zeros_like(gain), 0.25)
                if mode == "reverse":
                    desired = -desired
                patched = axis_write(pair, probe.axis, probe.unit * desired)
                if mode == "random":
                    rng = np.random.default_rng(4402 + int(key[-1]))
                    noise = r.unit(rng.normal(size=pair[:, 0].shape)) * np.linalg.norm(
                        (patched - pair)[:, 0], axis=1, keepdims=True
                    )
                    patched = pair + np.stack([noise, -noise], 1)
                assert np.allclose(pair.mean(1), patched.mean(1))
                out = h.clone()
                out[:, 1] = torch.as_tensor(patched.reshape(len(z), -1), dtype=h.dtype)
                actual = probe.score(
                    out[:, 1].numpy().astype(float).reshape(len(X), 2, -1)
                )
                if mode != "random":
                    np.testing.assert_allclose(actual, desired, atol=2e-5, rtol=1e-5)
                reports.append((raw, actual))
                return out

            return hook

        hooks = [
            layer.norm2.register_forward_hook(write("layer" + str(j + 1)))
            for j, layer in enumerate(net.layers)
        ]
        try:
            net(z, ids, tail=True)
        finally:
            for hook in hooks:
                hook.remove()
        return np.column_stack([v for a in reports for v in a])

    @torch.inference_mode()
    def infer(self, qs, x, bank, A, names):
        pre = [self.reader.pooled.infer(z, names, A) for z in x]
        gains = np.array([self.reader.gain(a[2]) for a in pre])
        ranks = np.argsort(np.argsort(-gains, kind="stable"))
        pairs = [r.bind(q, names) for q in qs]
        X = markers(qs, names, bank)
        enc = self.frame.encode(X.reshape(-1, 1024), True)
        mem = self.net.memory(enc).numpy().astype(float).reshape(len(X), 2, -1)
        p, g, carry = self.field.observe(r.unit(X.mean(1)))
        estimates = [
            self.reader.source.infer(q, pair, bank) for q, pair in zip(qs, pairs)
        ]
        m = self.axes["memory"].score(mem)
        local = np.array([v[2]["combined"] for v in estimates])
        marker = np.array([v[2]["marker"] for v in estimates])
        target = 0.4 * m + 0.4 * local + 0.2 * marker
        runs = {
            k: self.patch(X, target, g, carry, k)
            for k in [
                "plain",
                "full",
                "early",
                "late",
                "constant",
                "erase",
                "reverse",
                "random",
            ]
        }
        # Matched sign flip of the entire transported direction. A donor shift tests provenance.
        runs["shift"] = self.patch(X, np.roll(target, 1), g, carry, "full")
        rows = []
        for i, (pair, (src, what, _)) in enumerate(zip(pairs, estimates)):
            verb = r.best(what)
            states = {
                k: (
                    r.triple(pair, verb, float(v[i, -1]))
                    if abs(v[i, -1]) > 2e-5
                    else None
                )
                for k, v in runs.items()
            }
            assert states["erase"] is None
            states.update(
                memory=r.triple(pair, verb, float(m[i])),
                combined=src["combined"],
                marker=src["marker"],
                pooled=pre[i][1],
                cosine=pre[i][0],
            )
            states["half"] = (
                states["full"] if ranks[i] < len(qs) // 2 else states["pooled"]
            )
            rows.append(
                dict(
                    hash=data.digest(qs[i].encode()),
                    growth=round(float(g[i]), 7),
                    mass=p[i].round(8).tolist(),
                    carry=round(float(carry[i]), 7),
                    rank=int(ranks[i]),
                    source=[round(float(a[i]), 7) for a in (m, local, marker, target)],
                    writes={k: v[i].round(7).tolist() for k, v in runs.items()},
                    proposals=states,
                )
            )
        return rows


def read(reader, z, names, A):
    nearest, pooled, _, _ = reader.pooled.infer(z, names, A)
    return pooled, nearest


def select(t, readings, allow_active):
    if not t:
        return None
    options = range(0 if allow_active else 1, 4)
    # Prefer the first faithful wording, falling back to the first allowed expression.
    return next((j for j in options if readings[j] == list(t)), options[0])


def render(panel, rows, names, A, reader):
    vectors = dict(zip(data.anchors(names), A, strict=True))
    vectors.update(
        load("styles" if panel == "new" else "priorstyles", render_bank(names))
    )
    styles = {}
    for t in hypotheses(names):
        texts = surfaces(t)
        pred = [reader.pooled.infer(vectors[s], names, A)[1] for s in texts]
        styles[t] = [select(t, pred, True), select(t, pred, False)]
    result = []
    for row in rows:
        q = row["proposals"]
        chosen = {}
        for k, t in q.items():
            if not t:
                chosen[k] = None
                continue
            style = styles[tuple(t)][0]
            chosen[k] = surfaces(t)[style]
        for k in ["plain", "full", "memory", "combined", "pooled"]:
            t = q[k]
            chosen[k + "Active"] = surfaces(t)[0] if t else None
        t = q["full"]
        chosen["excludeActive"] = surfaces(t)[styles[tuple(t)][1]] if t else None
        result.append(dict(**row, text=chosen))
    return result


def predict(dest):
    model = Transport(prior="empirical")
    alltexts = []
    for panel in PANELS:
        args = inputs(panel)
        rows = model.infer(*args)
        rows = render(panel, rows, args[-1], args[-2], model.reader)
        data.save(ROOT / (panel + "-decisions.json"), rows)
        alltexts.extend(t for row in rows for t in row["text"].values() if t)
    data.save(dest / "readback.json", list(dict.fromkeys(alltexts)))
    print(len(set(alltexts)), "distinct strings for fresh readback")


if __name__ == "__main__":
    predict(Path(sys.argv[1]))
