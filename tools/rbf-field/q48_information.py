"""Post-freeze S0-S15 measurements. Never used to select the rule or the menu."""
import sys
from pathlib import Path
import numpy as np
from scipy.special import softmax, logsumexp
from entropy_math import chain, gaussian, h, partition, processing, rate_distortion, renyi, thermal
from group_bank import training
from group_math import unit
from q48_data import D, TEST, save
from q48_model import inputs, load, reference, scores
from q48_math import charts, counterexamples, check_lens, factorial, warp


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (tuple, list, np.ndarray)):
        return [clean(a) for a in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), 12)
    if isinstance(x, np.generic):
        return x.item()
    return x


def gaussian_control(z):
    # Event x direction x opening x voice x actor-last. At fixed opening and
    # actor-last, marginalize voice. Compare raw and equal-variance SNR.
    a = z.transpose(0, 2, 4, 1, 3).reshape(-1, 4)
    a = a-a.mean(1, keepdims=True)
    ans = {}
    for key, u in [("fixed", 10*a), ("matched", a/a.std(1, keepdims=True).clip(1e-10))]:
        def g(s):
            return gaussian(u, s).mean(0)
        val = g(1)
        diff = (g(1.0001)-g(.9999))[:2]/.0002
        error = np.max(abs(diff-val[2:]/2))
        assert error < 1e-6
        ans[key] = [val[1]/np.log(2), error]
    return ans


def frame(x, k, p, scale):
    x = warp(x, p, scale)
    k = warp(k.reshape(-1, 1024), p, scale).reshape(5, 4, 1024)
    raw = x @ k.reshape(-1, 1024).T
    axis = unit(k[:, :2].mean(1) - k[:, 2:].mean(1))
    proj = (x.reshape(5, 16, 1024)*axis[:, None, :]).sum(-1).reshape(5, 2, 2, 2, 2)
    grid = []
    for beta in (8, 16, 32, 64, 128):
        w, heat = thermal(raw, beta)
        by_direction = w.reshape(-1, 10, 2).sum(2)
        by_event = by_direction.reshape(-1, 5, 2).sum(2)
        np.testing.assert_allclose(by_event.sum(1), 1, atol=1e-12)
        grid.append([beta, heat.mean(), (by_direction.argmax(1) == np.arange(80)//8).mean(),
                     np.exp2(renyi(w, 2)).mean(), np.exp2(renyi(by_event, 2)).mean()])
    w = softmax(32*raw, axis=1)
    decomposition = chain(w.reshape(-1, 5, 2, 2)).mean(0)
    np.testing.assert_allclose(sum(decomposition[:3]), decomposition[3], atol=1e-10)
    return dict(entropy=decomposition, grid=grid, projection=proj)


def rd():
    # Uniform visible direction menu for the receiver, no refusal.
    n = 10
    y = np.arange(n)
    cost = (y[:, None] != y).astype(int) + (y[:, None]//2 != y//2)
    out = []
    for b in [4, 6]:
        f = rate_distortion(np.ones(n)/n, cost, b)
        q = 2.**-b
        z = 1+q + (n-2)*q*q
        delta = (q+2*(n-2)*q*q)/z
        np.testing.assert_allclose([f["distortion"], f["bits"]],
                                   [delta, np.log2(n/z)-b*delta], atol=1e-10)
        out.append(f)
    return out


def metrics(root, out):
    ref = reference(root)
    lock = load(out/"model.json")
    backs = load(out/"back.json")["blocks"]
    p, s = ref.pole, np.sqrt(ref.Q)
    powers = [1., s, 2*s, s*s, 2*s*s]
    frames = [[] for _ in powers]
    errors, xs, costs, info, watts, losses, empirical = [], [], [], [], [], [], []
    for i, b in zip(TEST, backs, strict=True):
        x, k, ids, _, _, m = inputs(root, i)
        x = x[:96]
        xs.append(x)
        z = x.reshape(12, 8, 1024)[ids].reshape(80, 1024)
        watts.append(factorial(z))
        errors.append(check_lens(x, k.reshape(-1, 1024), p, ref.Q))
        for g, power in enumerate(powers):
            frames[g].append(frame(z, k, p, power))
        y = np.repeat(np.arange(10), 8)
        voice = np.arange(80)//2 % 2
        first = np.array(b["pred"]["native"])[:96].reshape(12, 8)[ids].ravel()
        pre = processing(y, z, first, first//2)
        passive = m.reshape(12, 2, 1024)[ids, 1]
        after = np.array(b["returns"]["nearest"]).reshape(12, 2)[ids, 1]
        empirical.append(((after != np.arange(10)).astype(int)
                          + (after//2 != np.arange(10)//2)).mean())
        info.append(pre+processing(np.arange(10), passive, after))
        costs.append([list(partition(y, voice, code)[k] for k in
                           ("rate", "semantic", "voiceLeak", "direction"))
                      for code in (first, first//2)])
        # Prospective log probabilities from the calibrated signed head, and
        # fixed-temperature Gibbs and native scores for descriptive comparison.
        base, raw = scores(ref, z, k, lock)
        losses.append([np.mean(logsumexp(v, axis=1)-v[np.arange(80), y])/np.log(2)
                       for v in (base["signed"]/lock["temperature"],
                                 logsumexp(32*raw, axis=2), base["native"])])
    result = []
    for scale, a in zip(powers, frames):
        result.append(dict(scale=scale, entropy=np.mean([j["entropy"] for j in a], 0),
                           grid=np.mean([j["grid"] for j in a], 0),
                           noise=gaussian_control(np.vstack([j["projection"] for j in a]))))
    report, bits = charts(training(root/"group")[0].reshape(-1, 1024), np.vstack(xs))
    y = np.arange(len(bits))//8
    report["prefixBits"] = [h(bits[:, :j]) for j in range(1, 9)]
    report["bottleneck"] = partition(y, np.arange(len(bits))//2 % 2, bits)
    return clean(dict(counterexamples=counterexamples(), chart=report,
                      maxGramError=float(max(errors))*1e15, gramErrorUnit="1e-15",
                      walsh=np.mean(watts, 0), frames=result, rateDistortion=rd(),
                      passiveCost=np.mean(empirical), processing=np.mean(info, 0),
                      bottlenecks=np.mean(costs, 0), logLossBits=np.mean(losses, 0)))


if __name__ == "__main__":
    save(D / "information.json", metrics(Path(sys.argv[1]), D))
