"""Full-history, costed evidence policy. Evaluation labels stay outside the queue."""

from itertools import combinations
import heapq
import numpy as np
from scipy.special import softmax, logit
from integration_data import occupations, kernel, unit, save


def ejs(p, rates):
    """Extrinsic Jensen-Shannon in nats per Bernoulli observation."""
    p = np.asarray(p, float)
    if np.any(p < 0) or not np.isclose(p.sum(), 1):
        raise ValueError("posterior")
    if p.max() >= 1 - 1e-13:
        return np.zeros(rates.shape[1])
    a = np.clip(rates, 1e-9, 1 - 1e-9)
    b = np.clip((p @ a - p[:, None] * a) / (1 - p[:, None]), 1e-9, 1 - 1e-9)
    return np.maximum(0, p @ (a * np.log(a / b) + (1 - a) * np.log((1 - a) / (1 - b))))


def coupled(d, info):
    """Pairwise balance chain with transition from i to j proportional to r_ji."""
    if not np.allclose(d, -d.T) or not np.allclose(info, info.T) or np.any(info < 0):
        raise ValueError("edge")
    n = len(d)
    w = info.copy()
    np.fill_diagonal(w, 0)
    P = w / (1 + np.exp(d.clip(-45, 45)))
    P /= max(1.0, w.sum(1).max())
    P += np.diag(1 - P.sum(1))
    q = np.linalg.solve(np.eye(n) - P.T + np.ones_like(P), np.ones(n))
    if q.min() < -1e-8 or not np.allclose(q @ P, q):
        raise ValueError("nonstationary")
    return q


def threshold(offers, alpha=0.05):
    # Frozen row proposals. The loss is a group indicator of any harmful switch.
    worst = {}
    for group, score, harm in offers:
        worst.setdefault(group, -np.inf)
        if harm:
            worst[group] = max(worst[group], score)
    n = len(worst)
    if 1 / (n + 1) > alpha:
        return np.inf
    for tau in [0.0, *sorted({v for v in worst.values() if v > 0})]:
        if (1 + sum(v > tau for v in worst.values())) / (n + 1) <= alpha:
            return tau
    return np.inf


class Model:
    def __init__(self, x, codes, bits):
        self.classes, y = np.unique([s[:2] for s in codes], return_inverse=True)
        H = np.eye(len(self.classes))[y]
        self.H = H
        self.n = H.sum(0)
        self.rate = (H.T @ bits + 1) / (self.n[:, None] + 2)
        # Shrink broad SOC group rates to the corresponding major group.
        _, z = np.unique([s[:5] for s in codes], return_inverse=True)
        B = np.eye(z.max() + 1)[z]
        counts = B.T @ H
        self.assign = (counts > 0).astype(float)
        self.mix = counts.sum(1) / (self.assign @ self.n)
        self.sub = (B.T @ bits + 4 * self.assign @ self.rate) / (B.sum(0)[:, None] + 4)
        K = kernel(x, np.arange(len(x)))
        self.norm = np.sqrt(np.diag(H.T @ K @ H))
        from scipy.spatial.distance import pdist

        self.scale = 4 / np.median(pdist(x, "sqeuclidean"))
        self.x = x

    def priors(self, x):
        return softmax(
            20 * np.log(np.exp(self.scale * (x @ self.x.T - 1)) @ self.H / self.norm),
            axis=1,
        )


class Session:
    def __init__(self, m, p, cycles):
        self.m = m
        self.initial = int(p.argmax())
        self.log = np.log((m.assign @ p) * m.mix)
        self.seen = []
        self.done = False
        self.cycles = cycles
        self.offer()

    def offer(self):
        m = self.m
        w = softmax(self.log)
        p = w @ m.assign
        a = (m.assign.T @ (w[:, None] * m.sub)) / np.maximum(p[:, None], 1e-100)
        ids = np.argsort(-p)[:5]
        ell = np.log(p[ids])
        d = ell[:, None] - ell
        info = np.ones_like(d)
        if self.seen:
            j, z = np.asarray(self.seen).T
            r = m.rate[ids][:, j]
            rbar = (r[:, None] + r[None, :]) / 2
            I = (r[:, None] - r[None, :]) ** 2 / (rbar * (1 - rbar))
            # Pair-specific reliability contrasts can be intransitive.
            ll = np.log(np.where(z, r, 1 - r))
            d = d + ((ll[:, None] - ll[None, :]) * I / (1 + I)).sum(2)
            info += I.sum(2)
        self.p = p
        self.top = ids
        self.proposal = (
            int(ids[coupled(d, info).argmax()]) if self.cycles else int(ids[0])
        )
        gain = ejs(p, a)
        self.curl = 0.0
        if self.cycles and self.seen:
            val, tri = max(
                (abs(d[i, j] + d[j, k] + d[k, i]), (i, j, k))
                for i, j, k in combinations(range(len(ids)), 3)
            )
            self.curl = float(val)
            subset = ids[list(tri)]
            # Mix the two EJS objectives in proportion to measured cycle strength.
            gain = (gain + val * ejs(p[subset] / p[subset].sum(), a[subset])) / (
                1 + val
            )
        self.verify = self.proposal != self.initial
        if self.verify:
            A, B = a[[self.initial, self.proposal]]
            gain = (A - B) ** 2 / np.maximum((A + B) * (2 - A - B), 1e-12)
            self.frozen = (A, B)
        for j, _ in self.seen:
            gain[j] = -np.inf
        self.next = int(gain.argmax())
        self.gain = float(gain[self.next])

    def buy(self, j, z):
        if (
            self.done
            or j != self.next
            or z not in (0, 1)
            or any(f == j for f, _ in self.seen)
        ):
            raise ValueError("unexpected purchase")
        self.seen.append((int(j), int(z)))
        if self.verify:
            # The new answer tests only the fixed proposal. Never recycle it to propose another.
            a, b = (v[j] if z else 1 - v[j] for v in self.frozen)
            self.score = float(np.log(b / a))
            self.done = True
        else:
            r = self.m.sub[:, j]
            self.log += np.log(r if z else 1 - r)
            self.offer()

    def final(self, tau):
        return self.proposal if self.done and self.score > tau else self.initial


def schedule(model, x, ask, budget, cycles=True):
    S = [Session(model, p, cycles) for p in model.priors(x)]
    heap = []

    def push(i, s):
        if not s.done and len(s.seen) < 22 and s.gain > 1e-12:
            heapq.heappush(heap, (-s.gain, i))

    for i, s in enumerate(S):
        push(i, s)
    trace = []
    while heap and len(trace) < budget:
        _, i = heapq.heappop(heap)
        s = S[i]
        j = s.next
        verify = s.verify
        z = int(ask(i, j))
        trace.append((i, j, z, verify))
        s.buy(j, z)
        push(i, s)
    return S, trace


def run(reverse, cycles):
    x, code, bits, ref, test = occupations(reverse)
    x = unit(x.astype(float))
    group = np.array([s[:5] for s in code])
    folds = {a: k % 4 for k, a in enumerate(sorted(set(group[ref])))}

    def replay(train, held, budget):
        m = Model(x[train], code[train], bits[train])
        s, tr = schedule(m, x[held], lambda i, j: bits[held[i], j], budget, cycles)
        return m, s, tr

    calibration = []
    for k in range(4):
        use = np.array([folds[g] == k for g in group[ref]])
        held = ref[use]
        m, s, _ = replay(ref[~use], held, round(705 * len(held) / len(test)))
        for i, a in zip(held, s, strict=True):
            calibration.append(
                (
                    group[i],
                    a.score if a.done else -np.inf,
                    a.done and m.classes[a.initial] == code[i][:2],
                )
            )
    tau = threshold(calibration)
    m, S, trace = replay(ref, test, 705)
    y = np.array([list(m.classes).index(code[i][:2]) for i in test])
    initial = np.array([s.initial for s in S])
    result = {}
    for key, t in [("support", 0.0), ("calibrated", tau)]:
        pred = np.array([s.final(t) for s in S])
        result[key] = dict(
            correct=sum(pred == y),
            harms=sum((initial == y) & (pred != y)),
            repairs=sum((initial != y) & (pred == y)),
            switches=sum(pred != initial),
        )
    result.update(
        initial=sum(initial == y),
        threshold=tau if np.isfinite(tau) else None,
        groups=len(folds),
        checks=len(trace),
        verified=sum(s.done for s in S),
        pending=sum(s.verify and not s.done for s in S),
        shortlist=sum(t in s.top for s, t in zip(S, y)),
        maxCurl=max(s.curl for s in S),
    )
    return result, trace


if __name__ == "__main__":
    scores = {}
    for name, rev in [("original", False), ("reverse", True)]:
        for cycles in (False, True):
            k = name + ("-coupled" if cycles else "-ejs")
            scores[k], trace = run(rev, cycles)
            save(k + ".json", trace)
    save("policy.json", scores)
