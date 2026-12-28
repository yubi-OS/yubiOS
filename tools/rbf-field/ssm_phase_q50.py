"""Secondary comparison using Q50's exact centered banks, 54-column gate and logistic training."""

import json

import numpy as np
import q50_model as old
import ssm_phase_reader as reader


def features(x, ref):
    n = len(ref)
    keys = ref[:, 4:].reshape(n, 2, 8, -1)
    event, f, base, d = old.make(x, ref[:, :4].reshape(n, 2, 2, -1), keys)
    s = d["signed"]
    u = d["unit"]
    uv = d["uv"]
    # Rebuild the unchanged even gate from the actual diagnostic arrays.
    norms = np.linalg.norm(old.H @ keys / 8, axis=-1)[event]
    gate = np.concatenate(
        [
            np.ones((*u.shape[:2], 1)),
            np.broadcast_to(np.eye(2), (*u.shape[:2], 2)),
            abs(u[:, :, 1:3]),
            np.linalg.norm(s, axis=-1, keepdims=True),
            abs(u[:, :, 3:4]),
            d["share"],
            abs(uv[..., 1]),
            abs(uv[..., 0]),
            norms[:, :, 1:3],
        ],
        axis=-1,
    )

    def route(value):
        return np.einsum("nf,nfj,nfk->njk", d["router"], value, gate).reshape(
            len(x), -1
        )

    U, V = uv[..., 0], uv[..., 1]
    np.testing.assert_allclose(route(V * d["share"]), f["gated"], atol=1e-13, rtol=0)
    extra = {
        "circle": route(V),
        "gold": route(U - V / 2),
        "equal": route(U - V),
        "double": route(U - 2 * V),
    }
    return event, f | extra, base


def train(path):
    refs, q = reader.development(path)
    # Original Q50 fit uses 32 blocks. The eight calibration blocks stay out.
    with reader.checked(path) as z:
        locked = json.loads(z.read("model.json"))
    rows = [
        features(a.reshape(-1, 1024), r)[1]
        for a, r in zip(q[:32], refs[:32], strict=True)
    ]
    names = ("gated", "raw", "free", "direct", "circle", "gold", "equal", "double")
    y = np.tile(np.repeat([1.0, -1.0], 16), 160)
    fold = (np.arange(len(y)) // 160) % 4
    models = {}
    for name in names:
        x = np.vstack([v[name] for v in rows])
        loss = []
        for reg in old.RIDGE:
            oof = np.zeros_like(y)
            for k in range(4):
                test = fold == k
                oof[test] = x[test] @ old.fit(x[~test], y[~test], reg)
            loss.append(np.logaddexp(0, -y * oof).mean())
        reg = old.RIDGE[np.argmin(loss)]
        w = old.fit(x, y, reg)
        if name in locked["weights"]:
            if reg != locked["reg"][name]:
                raise ValueError("Q50 fold mismatch")
            np.testing.assert_allclose(
                x @ w, x @ locked["weights"][name], rtol=1e-6, atol=1e-6
            )
            w = np.asarray(locked["weights"][name])
        models[name] = {"reg": reg, "weights": w.tolist()}
    return models


def predict(ref, q, model):
    def batch(keys):
        ids = []
        for r, t in zip(keys, q, strict=True):
            event, f, base = features(t.reshape(-1, 1024), r)
            scores = {k: f[k] @ v["weights"] for k, v in model.items()}
            for k in ("nearest", "product"):
                scores[k] = base[k]
            ids.append(
                {
                    k: np.where(abs(m) > old.EPS, 2 * event + (m < 0), -1)
                    for k, m in scores.items()
                }
            )
        return {k: np.stack([v[k] for v in ids]) for k in ids[0]}

    a = batch(ref)
    b = batch(ref[:, :, reader.FLIP])
    return a, {k: int(((v < 0) | (b[k] != (v ^ 1))).sum()) for k, v in a.items()}


def run(data, model):
    ref = data["reference"]
    messages, _ = predict(ref, data["return"], model)
    result = {}
    for label, q in data.items():
        if label in ("reference", "return"):
            continue
        ids, failures = predict(ref, q, model)
        n, e, _, v, _ = q.shape
        answers = np.tile(np.repeat(np.arange(e * 2), v), (n, 1))
        arms = {}
        for k, a in ids.items():
            hit = a == answers
            out = np.where(a >= 0, messages[k][np.arange(n)[:, None], a.clip(0)], -1)
            pairs = hit.reshape(n, e, 2, v).all(2)
            arms[k] = {
                "hits": int(hit.sum()),
                "pairs": int(pairs.sum()),
                "by_block": pairs.sum((1, 2)).tolist(),
                "relabel_failures": failures[k],
                "ties": int((a < 0).sum()),
                "returned": int((out == answers).sum()),
            }
        result[label] = arms
    if "primary" in result and result["primary"]["gated"]["pairs"] != 1195:
        raise ValueError("historical check failed")
    return result
