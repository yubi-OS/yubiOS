"""Matched readout changes. Freeze inputs and charges before joining labels."""

import numpy as np
import torch, sys, json
from pathlib import Path
from scipy.special import softmax
from integration_data import occupations, unit, get, c
from evidence_policy import Model, schedule, coupled
from ordered_reader import output
from ordered_score import cards_idx
from bridge_panel import f1
from fact_checks import score


class Frame(c.Frame):
    prior = "empirical"
    spectrum = True

    def features(self, x, y):
        parts = super().features(x, y)
        if self.prior == "balanced":
            a = parts[3] / self.hot.sum(0)
            parts[3] = a / a.sum(1, keepdims=True)
        if not self.spectrum:
            parts[5] = np.broadcast_to(self.stats[5][0], parts[5].shape)
        return parts


def priors():
    rows, x, ref, te = c.bank()
    r = c.Reader(c.ARCHIVE, "E")
    r.frame = Frame()
    result = {}
    base = get("conditioning/E.json")["direct"]["field"]
    for prior in ["empirical", "balanced", "recentered"]:
        for keep in [True, False]:
            r.frame.prior = "balanced" if prior == "recentered" else prior
            if prior == "recentered":
                raw = r.frame.features(r.frame.x, r.frame.y)[3]
                r.frame.stats[3] = (raw.mean(0), raw.std(0).clip(1e-8))
            r.frame.spectrum = keep
            y = r(x[te])
            if keep and prior == "empirical":
                assert base == y
            result[prior + ("Full" if keep else "Reduced")] = dict(
                changed=sum(a != b for a, b in zip(base, y)),
                f1=float(np.mean([f1(rows[i]["text"], s) for i, s in zip(te, y)])),
                support=score(get("grounded/cards.json"), [y[i] for i in cards_idx()]),
            )
    return result


def contrast(reverse):
    x, code, bits, ref, test = occupations(reverse)
    x = unit(x.astype(float))
    m = Model(x[ref], code[ref], bits[ref])
    P = m.priors(x[test])
    S, trace = schedule(m, x[test], lambda i, j: bits[test[i], j], 705, False)
    assert len(trace) == 705
    predictions = []
    for p, s in zip(P, S):
        # No terminal verification bit can affect the offer it is testing.
        ids = s.top
        ell = np.log(p[ids])
        d = ell[:, None] - ell
        W = np.ones_like(d)
        D = np.zeros_like(d)
        for j, z in s.seen[: len(s.seen) - int(s.done)]:
            r = m.rate[ids, j]
            b = (r[:, None] + r) / 2
            I = (r[:, None] - r) ** 2 / (b * (1 - b))
            ll = np.log(r if z else 1 - r)
            D += (ll[:, None] - ll) * I / (1 + I)
            W += I
        post = np.log(s.p[ids])
        post = post[:, None] - post

        def hodge(a):
            L = np.diag(W.sum(1)) - W
            return np.linalg.solve(L + np.ones_like(L), (W * a).sum(1))

        methods = dict(history=post, prior=d, once=d + D, twice=post + D)
        pred = {}
        for key, a in methods.items():
            for name, q in [("chain", coupled(a, W)), ("hodge", hodge(a))]:
                j = ids[q.argmax()]
                if s.done:
                    k, z = s.seen[-1]
                    # Match the frozen terminal safeguard using the same paid bit.
                    w = softmax(s.log)
                    A = (m.assign.T @ (w * m.sub[:, k])) / np.maximum(s.p, 1e-100)
                    if (A[j] - A[s.initial]) * (2 * z - 1) <= 0:
                        j = s.initial
                else:
                    j = s.initial
                pred[key + name] = int(j)
        assert pred["historychain"] == s.final(0)
        predictions.append(pred)
    Y = np.array([code[i][:2] for i in test])
    ok = {k: m.classes[[r[k] for r in predictions]] == Y for k in predictions[0]}
    base = ok["historychain"]
    return {
        k: [int(a.sum()), int((a & ~base).sum()), int((base & ~a).sum())]
        for k, a in ok.items()
    }


def retired():
    out = {}
    for case, r in get("calibration/results.json").items():
        out[case] = [r["ranking"][k]["correct"] for k in ["full", "without_spectral"]]
    R = get("repair/results.json")["primary"]["policies"]
    out["repair"] = [R[k]["correct"] for k in ["full", "no_spectral"]]
    for case in ["skills", "activities"]:
        r = get("transitions/results.json")[case]["events"]["metrics"]
        out[case] = [r[k]["brier"] for k in ["full", "no_spectrum"]]
    return out


if __name__ == "__main__":
    torch.set_num_threads(1)
    output(
        Path(sys.argv[1]),
        dict(
            archive=retired(),
            queues=[contrast(r) for r in [False, True]],
            decoder=priors(),
        ),
    )
