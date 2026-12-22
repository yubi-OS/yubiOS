"""Trace the early Q39D and Q39C (Q40E verifier) responses to an identity swap."""

from pathlib import Path
from itertools import combinations
from importlib import import_module
import json, sys
import numpy as np
import torch

sys.path.insert(0, str(Path("tools/rbf-field").resolve()))
import condition as c
import relations as r
from grounded import Grounded

tr = import_module("relation-transfer")
torch.set_num_threads(1)
views = ["native", "lens", "landmarks", "occupancy", "reciprocal", "Walsh"]


def batch(split):
    if split == "transfer":
        prompts, x, a, _ = tr.inputs()
        names = tr.NAMES
        cases = tr.rows()
    else:
        prompts, x, names, a = r.inputs(split)
        cases = r.data.rows(split)
    assert prompts == [z[0] for z in cases]
    # Match exact reversed text, with an intermediate sentinel to handle Eva/Evan.
    lookup = {s: i for i, s in enumerate(prompts)}
    import re

    mate = []
    anchor = []
    pairs = list(combinations(sorted(names), 2))
    for text, actor, v, patient in cases:
        reverse = re.sub(
            r"[A-Za-z]+",
            lambda m: {actor: patient, patient: actor}.get(m.group(), m.group()),
            text,
        )
        j = lookup[reverse]
        assert cases[j][1:] == (patient, v, actor)
        mate.append(j)
        k = pairs.index(tuple(sorted((actor, patient)))) * 24 + 2 * r.VERBS.index(v)
        anchor.append([k + int(actor > patient), k + int(actor < patient)])
    mate = np.asarray(mate)
    assert np.array_equal(mate[mate], np.arange(len(x)))
    return cases, np.vstack([x, a]), mate, np.array(anchor) + len(x)


def similarity(z, n, anchor, mate):
    # This is a probe conditional on the supplied verb and names, not a prediction of all slots.
    z = r.unit(z.reshape(len(z), -1).astype(float))
    margin = np.sum(z[:n] * (z[anchor[:, 0]] - z[anchor[:, 1]]), axis=1)
    return dict(
        hits=int((margin > 1e-10).sum()),
        complete=int(((margin > 1e-10) & (margin[mate] > 1e-10)).sum() // 2),
        paired=int(((margin + margin[mate]) > 1e-10).sum() // 2),
    )


@torch.inference_mode()
def trace(g, which, split):
    cases, x, mate, anchor = batch(split)
    n = len(cases)
    f = g.reader.frame
    model = g.reader.model if which == "D" else g.reader.verifier
    ids = torch.ones(len(x), 1, dtype=torch.long)
    z = f.encode(x, True)
    mem = model.memory(z)
    assert mem.shape[1] == 6

    # Capture each write to the same receive sites under a fixed BOS prefix.
    def act(m0, m1):
        outputs = []

        def replace(layer, args):
            h, k, v = args
            k = torch.cat([m0 if not outputs else m1, h], dim=1)
            outputs.append(None)
            return (h, k, k)

        def record(layer, args, out):
            outputs[-1] = out

        hooks = []
        for layer in model.layers:
            hooks.extend(
                [
                    layer.self_attn.register_forward_pre_hook(replace),
                    layer.norm2.register_forward_hook(record),
                ]
            )
        try:
            logits = model(z[: len(m0)], ids[: len(m0)], tail=True)[0]
        finally:
            for h in hooks:
                h.remove()
        idx = 1 if model.block else 0
        return [layer[:, idx] for layer in outputs] + [logits[:, 0]]

    l1, l2, logits = act(mem, mem)
    assert torch.allclose(logits, model(z, ids, tail=True)[0][:, 0], atol=2e-5)

    def norm(z):
        return torch.linalg.vector_norm(z, dim=-1)

    start = logits[:n]
    delta = logits[mate] - start
    den = (delta.double() ** 2).sum().item()

    def effect(h0, h1):
        move = (act(h0, h1)[-1] - start).double()
        return round(float((move * delta).sum()) / den, 6)

    src = mem[:n]
    donor = mem[mate]
    # Matched-length random directions within each slot.
    noise = torch.randn(src.shape, generator=torch.Generator().manual_seed(342))
    random_mem = src + noise * (norm(donor - src) / norm(noise)).unsqueeze(-1)
    patch = dict(
        both=effect(donor, donor),
        first=effect(donor, src),
        second=effect(src, donor),
        randomControl=effect(random_mem, random_mem),
    )
    for j, name in enumerate(views):
        hybrid = src.clone()
        hybrid[:, j] = donor[:, j]
        patch[name] = effect(hybrid, hybrid)
    assert abs(patch["both"] - 1) < 1e-4
    # Appended token memory lacks position IDs. Test in-vocab tokens, not unknowns.
    tok = torch.tensor([g.ids[t] for t in ["actor", "pays", "patient"]]).expand(n, -1)

    def predict(ev):
        return model(z[:n], ids[:n], tail=True, evidence=ev)[0]

    out = predict(tok)
    perm = float((out - predict(tok.flip(1))).abs().max())
    assert perm < 1e-4

    def seq(a, v, b):
        return [g.ids.get(w, 3) for w in c.words(f"{a} {v} {b}.")]

    collision = sum(seq(a, v, b) == seq(b, v, a) for _, a, v, b in cases)
    stages = {
        k: similarity(h, n, anchor, mate)
        for k, h in [
            ("input", x),
            ("memory", mem.numpy()),
            ("layer1", l1.numpy()),
            ("layer2", l2.numpy()),
            ("logits", logits.numpy()),
        ]
    }
    return dict(
        n=n,
        token_collisions=collision,
        permutation_max_abs=perm,
        changed_logits=int((norm(delta) > 1e-5).sum()),
        stages=stages,
        patch=patch,
    )


g = Grounded("E")
out = {}
for split in ["q40", "test", "transfer"]:
    for arm in "DC":
        result = trace(g, arm, split)
        out[split + arm] = result
        print(split, arm, result)
Path(__file__).with_suffix(".json").write_text(json.dumps(out, indent=2) + "\n")
