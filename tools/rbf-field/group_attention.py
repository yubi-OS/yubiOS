"""Group-relative candidate attention. A bank is an explicit extra input."""

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp, softmax
from group_math import H, Representation, unit, field, split, rotate
from decoder import lift

CHANNELS = ("shared", "role", "voice", "interaction")
VIEWS = ("native", "lens", "occupancy", "signed", "separated", "rotary")
MODES = (
    "nearest",
    "mean",
    "plain",
    "relative",
    "noRole",
    "noPhase",
    "noRotary",
    "onlyEven",
    "noVoice",
    "noInteraction",
    "noBias",
    "noStability",
    "noSeparation",
    "shuffled",
)


def relative(weights):
    # Score mixing kernel on group offsets (g inverse times h).
    return np.einsum("gi,fi,hi->fgh", H, weights, H) / 4


def group_scores(inputs, kernel):
    return np.einsum("nefh,fgh->neg", inputs, kernel)


class Memory:
    def __init__(self, train):
        self.rep = Representation(train)
        self.ref = train[0].reshape(-1, 1024)
        self.pole = unit(self.ref.mean(0))
        h = self.ref @ self.pole
        self.scale = np.mean((1 - h) / (1 + h)) ** (-0.5)
        self.R = lift(self.ref, self.pole, self.scale)
        self.identity = unit(train[0].mean(1))
        self.center = self.views(self.ref)
        self.center = [a.mean(0) for a in self.center]

    def views(self, x):
        y = lift(x, self.pole, self.scale)
        l = 32 * (y @ self.R.T)
        a = softmax(l, axis=1)
        occ = a.reshape(len(a), -1, 4).sum(2)
        # Equal-sized orbits have identical class prior.
        if not np.allclose(occ.sum(1), 1):
            raise ValueError("mass")
        logs = l.reshape(len(a), -1, 4)
        sign = (logs[:, :, 0] + logs[:, :, 1] - logs[:, :, 2] - logs[:, :, 3]) / 2
        parts = self.rep.parts(x)
        # Normalize the three odd subspaces separately. Keep shared content in other views.
        z = unit(parts[:, 1:]).reshape(len(x), -1)
        return [x, y, np.sqrt(occ), sign, z]

    def rotary(self, x, k, phase=True):
        # Represent each axis and its analytic log-scale velocity as a plane.
        def state(y):
            velocity = (y @ self.pole)[:, None] * y - self.pole
            return unit(np.stack([y, velocity], axis=-1).reshape(len(y), -1))

        a = state(x)
        b = state(lift(k, self.pole, self.scale))
        if phase:
            b = rotate(b, np.log(self.scale))
        return (a @ b.T).reshape(len(x), -1, 4)

    def features(self, x, bank):
        if x.ndim != 2 or x.shape[-1] != 1024 or bank.shape[1:] != (4, 1024):
            raise ValueError("shape")
        x = unit(x)
        k = unit(bank).reshape(-1, 1024)
        views = []
        for i, (a, b, m) in enumerate(
            zip(self.views(x), self.views(k), self.center, strict=True)
        ):
            # Scale and center from reference only. No batch normalization on held rows.
            views.append((unit(a - m) @ unit(b - m).T).reshape(len(x), -1, 4))
        views.append(self.rotary(x, k))
        z = np.stack(views, axis=2)
        _, growth = field(lift(x, self.pole, self.scale), self.R)
        voice = self.rep.voice_logit(x)
        return z, growth, voice


class Reader:
    def __init__(self, train, plain=False):
        self.mem = Memory(train)
        self.plain = plain
        # Training queries and neutral memory use different sentence frames.
        q = train[1:].reshape(-1, 1024)
        self.bank = train[0]
        z, g, v = self.mem.features(q, self.bank)
        labels = np.tile(np.arange(len(self.bank) * 4), len(train) - 1)
        gain = 1 / (1 + np.maximum(g, 0))
        z = self.damp(z, gain)
        bias = v[:, None, None] * H[:, 2]
        # Same initialization for free and tied kernels.
        weights = np.zeros((len(VIEWS), 4))
        weights[0] = 20
        w = relative(weights) if plain else weights

        def objective(theta):
            A = theta[:-1].reshape(w.shape)
            K = A if plain else relative(A)
            logits = group_scores(z, K) + theta[-1] * bias
            flat = logits.reshape(len(q), -1)
            loss = (logsumexp(flat, axis=1) - flat[np.arange(len(q)), labels]).mean()
            d = softmax(flat, axis=1)
            d[np.arange(len(q)), labels] -= 1
            d = d.reshape(logits.shape) / len(q)
            dk = np.einsum("neg,nefh->fgh", d, z)
            da = dk if plain else np.einsum("fgh,gi,hi->fi", dk, H, H) / 4
            return (
                loss + 1e-5 * (theta @ theta),
                np.r_[da.ravel(), (d * bias).sum()] + 2e-5 * theta,
            )

        fit = minimize(
            objective,
            np.r_[w.ravel(), 0.0],
            jac=True,
            method="L-BFGS-B",
            options={"maxiter": 600, "gtol": 1e-8, "ftol": 1e-12},
        )
        if not fit.success:
            raise ValueError(fit.message)
        self.theta = fit.x[:-1].reshape(w.shape)
        self.beta = float(fit.x[-1])
        self.loss = float(fit.fun)

    @staticmethod
    def damp(z, gain):
        # Contract only the nonconstant character scores.
        mean = z.mean(-1, keepdims=True)
        return mean + (z - mean) * gain[:, None, None, None]

    def logits(self, x, bank, mode="relative", features=None):
        if mode not in MODES:
            raise ValueError(mode)
        k = unit(bank).reshape(-1, 1024)
        direct = (unit(x) @ k.T).reshape(len(x), -1, 4)
        if mode == "nearest":
            return direct * 100
        if mode == "mean":
            return (
                np.repeat(
                    direct.reshape(len(x), -1, 2, 2).mean(-1), 2, axis=-1
                ).reshape(direct.shape)
                * 100
            )
        if self.plain != (mode == "plain"):
            raise ValueError("wrong fit")
        z, g, v = self.mem.features(x, bank) if features is None else features
        if mode == "noPhase":
            z = z.copy()
            z[:, :, VIEWS.index("rotary")] = self.mem.rotary(unit(x), k, False)
        if mode != "noStability":
            z = self.damp(z, 1 / (1 + np.maximum(g, 0)))
        w = self.theta.copy()
        if mode in ["noVoice", "noRole", "noInteraction"]:
            w[:, CHANNELS.index(mode[2:].lower())] = 0
        if mode == "noSeparation":
            w[VIEWS.index("separated")] = 0
        if mode == "noRotary":
            w[VIEWS.index("rotary")] = 0
        if mode == "onlyEven":
            w[:, [1, 3]] = 0
        if mode == "shuffled":
            z = z[:, :, :, [0, 3, 1, 2]]
        logits = group_scores(z, w if self.plain else relative(w))
        if mode not in ["noBias", "noVoice"]:
            logits += self.beta * v[:, None, None] * H[:, 2]
        return logits


def decode(logits, mode):
    # Each output hypothesis is a bound event. Select the joint role and entity pair.
    n = len(logits)
    by = logits.reshape(n, -1, 2)
    posterior = softmax(logits.reshape(n, -1), axis=1).reshape(by.shape)
    mass = posterior.sum(2)
    idx = mass.argmax(1)
    if mode == "nearest":
        idx = by.reshape(n, -1).argmax(1) // 2
    best = mass[np.arange(n), idx]
    voice = by[np.arange(n), idx].argmax(1)
    # An exact tie cannot be resolved by the enumeration of names.
    rank = by.max(2) if mode == "nearest" else mass
    gap = np.diff(np.sort(rank, axis=1)[:, -2:], axis=1).ravel()
    idx = np.where(gap > 1e-10, idx, -1)
    return idx, voice, best


def read(reader, x, bank, cases, mode="relative"):
    if len(cases) != len(bank):
        raise ValueError("manifest")
    logits = reader.logits(x, bank, mode)
    ids, voices, confidence = decode(logits, mode)
    result = []
    for code, voice, conf in zip(ids, voices, confidence, strict=True):
        if code < 0:
            result.append(dict(text=None, verified=False))
            continue
        a, v, b = cases[code // 2]
        if code % 2:
            a, b = b, a
        text = (
            f"The record states that {b} was {v} by {a}."
            if voice
            else f"The record states that {a} {v} {b}."
        )
        result.append(
            dict(
                actor=a,
                verb=v,
                patient=b,
                passive=bool(voice),
                text=text,
                attentionMass=float(conf),
                verified=False,
            )
        )
    return result
