"""Q41 model. The prediction API accepts vectors and optionally a single source sentence."""

import re
from itertools import combinations
import importlib
from collections import Counter

import numpy as np

data = importlib.import_module("relation-data")
VERBS = data.VERBS
N = len(VERBS)
TIE = 1e-7
COST = 0.05
WEEKDAYS = set("Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split())


def unit(x):
    n = np.linalg.norm(x, axis=-1, keepdims=True)
    return x / np.maximum(n, 1e-12)


def vector(x):
    x = np.asarray(x, float)
    if (
        x.shape != (1024,)
        or not np.isfinite(x).all()
        or not np.isfinite(np.linalg.norm(x))
        or not x.any()
    ):
        raise ValueError("need a finite nonzero BGE-M3 vector")
    return unit(x)


def read_bank(folder, key, texts):
    receipt = data.read(folder / (key + "-receipt.json"))
    raw = (
        b"".join((folder / f"{key}-{i}.f32").read_bytes() for i in (0, 1))
        if key == "test"
        else (folder / (key + ".f32")).read_bytes()
    )
    if (
        receipt.get("model") != "@cf/baai/bge-m3"
        or receipt.get("texts") != texts
        or receipt.get("shape") != [len(texts), 1024]
        or len(raw) != 4096 * len(texts)
        or data.digest(raw) != receipt.get("sha256")
    ):
        raise ValueError("unordered or corrupt embedding bank")
    return np.stack([vector(x) for x in np.frombuffer(raw, "<f4").reshape(-1, 1024)])


def inputs(split):
    if split == "q40":
        texts = data.read(data.HIST / "challenge-receipt.json")["texts"]
        x = read_bank(data.HIST, "challenge", texts)[25:]
        texts = texts[25:]
    else:
        texts = data.read(data.DATA / (split + "-receipt.json"))["texts"]
        x = read_bank(data.DATA, split, texts)
    names = data.roster(split)
    anchors = data.anchors(names)
    n = len(texts) - len(anchors)
    if n <= 0 or texts[n:] != anchors:
        raise ValueError("unexpected candidate order")
    return texts[:n], x[:n], names, x[n:]


def marker_bank():
    texts = data.read(data.DATA / "markers-receipt.json")["texts"]
    return dict(zip(texts, read_bank(data.DATA, "markers", texts), strict=True))


def roster(names):
    if (
        not isinstance(names, (list, tuple))
        or not 2 <= len(names) <= 32
        or not all(
            isinstance(s, str) and re.fullmatch("[A-Z][a-z]{1,39}", s) for s in names
        )
        or len(set(names)) != len(names)
        or set(names) & set(data.MARKERS)
    ):
        raise ValueError(
            "need 2–32 distinct title-case names outside the reserved markers"
        )
    return sorted(names)


def bind(text, names):
    """Resolve by exact roster span. Abstention guards are intentionally narrow."""
    names = roster(names)
    if (
        not isinstance(text, str)
        or len(text) > 320
        or not re.fullmatch(r"[A-Za-z][A-Za-z -]*[.]", text)
    ):
        raise ValueError("expected one simple statement")
    words = re.findall(r"[A-Za-z-]+", text)
    if any(
        w.capitalize() in data.MARKERS
        or w.lower()
        in {
            "never",
            "no",
            "not",
            "neither",
            "nor",
            "without",
            "maybe",
            "might",
            "if",
            "or",
            "could",
            "possibly",
            "may",
            "would",
            "allegedly",
            "unlikely",
        }
        for w in words
    ):
        raise ValueError("reserved marker, compound or uncertain assertion")
    hits = [w for w in words if w in names]
    if (
        len(hits) != 2
        or hits[0] == hits[1]
        or any(w[0].isupper() and w not in names and w not in WEEKDAYS for w in words)
        or any(w == "and" and i and words[i - 1] in names for i, w in enumerate(words))
    ):
        raise ValueError("expected exactly two distinct roster mentions")
    return tuple(sorted(hits))


def probes(text, pair):
    """Counterfactual slot assignment, never a second observation."""
    a, b = pair
    pattern = re.compile(r"\b(?:" + re.escape(a) + "|" + re.escape(b) + r")\b")
    return tuple(
        pattern.sub(lambda m: u if m[0] == a else v, text)
        for u, v in (data.MARKERS, data.MARKERS[::-1])
    )


def features(text, pair, bank):
    queries = probes(text, pair)
    u, v = (bank[t] for t in queries)
    order = (
        1
        if queries[0].index(data.MARKERS[0]) < queries[0].index(data.MARKERS[1])
        else -1
    )
    tokens = re.findall("[a-z-]+", queries[0].lower())
    tokens = ["@" if t in {"robin", "taylor"} else t for t in tokens]
    cues = Counter(tokens + [" ".join(z) for z in zip(tokens, tokens[1:])])
    return unit((u + v) / 2), unit((u - v) / 2), order, cues


def kernel_fit(x, y, penalty=0.2):
    return np.linalg.solve(x + penalty * np.eye(len(x)), y)


def triple(pair, index, margin):
    if index is None or abs(margin) <= TIE:
        return None
    a, b = pair if margin > 0 else pair[::-1]
    return [a, VERBS[index], b]


def best(scores):
    i = int(np.argmax(scores))
    return (
        i
        if len(scores) == 1 or scores[i] - np.partition(scores, -2)[-2] > TIE
        else None
    )


class Source:
    """Learn even predicate, odd direction and controls on unique masked forms."""

    def __init__(self, records, bank):
        seen = {}
        for text, a, verb, b in records:
            pair = tuple(sorted((a, b)))
            canonical = probes(text, (a, b))[0]
            if canonical in seen:
                if seen[canonical][1] != verb:
                    raise ValueError("conflicting reference pattern")
                continue
            seen[canonical] = (
                features(text, pair, bank),
                verb,
                1 if a == pair[0] else -1,
            )
        f, v, y = zip(*seen.values())
        s, d, o, c = zip(*f)
        self.s, self.d, self.o = map(np.array, (s, d, o))
        self.vocab = sorted(set().union(*c))
        self.c = np.stack([self.lex(z) for z in c])
        self.mean = self.s.mean(0)
        self.s = unit(self.s - self.mean)
        ks, kd, kl = self.kernels(self.s, self.d, self.o, self.c)
        labels = np.eye(N)[[VERBS.index(z) for z in v]]
        self.what = kernel_fit(ks, labels)
        self.odd = kernel_fit(kd, np.array(y))
        self.syntax = kernel_fit(kl, np.array(y))
        # Shuffle whether the first mention acts. Keep opposite examples opposite.
        shuffle = self.o * np.random.default_rng(34241).permutation(
            self.o * np.array(y)
        )
        self.both = kernel_fit(kd + kl, np.column_stack([y, shuffle]))

    def lex(self, counts):
        return unit(np.array([counts[w] for w in self.vocab], float))

    def kernels(self, s, d, o, c):
        ks = s @ self.s.T
        kd = (d @ self.d.T) * (1 + ks)
        kl = (o[..., None] * self.o) * (1 + c @ self.c.T + ks)
        return ks, kd, kl

    def infer(self, text, pair, bank):
        s, d, o, c = features(text, pair, bank)
        ks, kd, kl = self.kernels(unit(s - self.mean), d, np.asarray(o), self.lex(c))
        scores = ks @ self.what
        pred = best(scores)
        role, shuffled = (kd + kl) @ self.both
        margins = dict(
            marker=kd @ self.odd,
            local=kl @ self.syntax,
            combined=role,
            first=o,
            symmetric=0.0,
            reversed=-role,
            shuffle=shuffled,
        )
        return (
            {name: triple(pair, pred, m) for name, m in margins.items()},
            scores,
            margins,
        )


def project(x, a):
    # Pairs x verbs x two argument orders.
    z = (a @ x).reshape(-1, N, 2)
    return z, z.mean(2), (z[:, :, 0] - z[:, :, 1]) / 2


def even(s):
    return unit(s - s.mean(-1, keepdims=True))


def odd(s, d):
    # Interaction of action evidence with signed orientation.
    u = unit(d)
    return np.concatenate(
        (u, (even(s)[..., None] * u[..., None, :]).reshape(s.shape[:-1] + (-1,))),
        axis=-1,
    )


class Pooled:
    def __init__(self, records, x, names, anchors):
        pairs = list(combinations(roster(names), 2))
        training = []
        for (_, a, v, b), q in zip(records, x, strict=True):
            _, s, d = project(q, anchors)
            j = pairs.index(tuple(sorted([a, b])))
            training.append((s[j], d[j], VERBS.index(v), 1 if a < b else -1))
        s, d, v, y = map(np.asarray, zip(*training))
        u, w = even(s), odd(s, d)
        self.what = u.T @ kernel_fit(u @ u.T, np.eye(N)[v])
        self.role = w.T @ kernel_fit(w @ w.T, y)

    def infer(self, x, names, anchors, identified=None):
        pairs = list(combinations(roster(names), 2))
        z, s, d = project(x, anchors)
        k = best(z.ravel())
        near = None
        if k is not None:
            j, v, order = np.unravel_index(k, z.shape)
            near = triple(pairs[j], v, 1 - 2 * order)
        means = s.mean(1)
        j = best(means) if identified is None else pairs.index(identified)
        if j is None:
            return near, None, np.zeros(6), np.zeros(N)
        scores = even(s[j]) @ self.what
        direction = odd(s[j], d[j]) @ self.role
        first = best(scores)
        top = np.sort(scores)[-2:]
        uncertainty = np.array(
            [
                z.max(),
                s[j].max(),
                top[1],
                top[1] - top[0],
                abs(direction),
                np.linalg.norm(d[j]),
            ]
        )
        return near, triple(pairs[j], first, direction), uncertainty, scores


class Reader:
    def __init__(self):
        self.bank = marker_bank()
        texts, x, names, anchors = inputs("train")
        records = data.rows("train")
        if texts != [r[0] for r in records]:
            raise ValueError("training order")
        self.pooled = Pooled(records, x, names, anchors)
        self.source = Source(records, self.bank)
        self.fit_gate()

    def fit_gate(self):
        texts, x, names, anchors = inputs("dev")
        features, delta = [], []
        for q, (text, a, v, b), key in zip(x, data.rows("dev"), texts, strict=True):
            if key != text:
                raise ValueError("development order")
            _, prior, u, _ = self.pooled.infer(q, names, anchors)
            result = self.source.infer(text, bind(text, names), self.bank)[0][
                "combined"
            ]
            features.append(u)
            delta.append(int(result == [a, v, b]) - int(prior == [a, v, b]))
        x = np.stack(features)
        self.center = x.mean(0)
        self.scale = x.std(0).clip(1e-8)
        z = (x - self.center) / self.scale
        self.intercept = np.mean(delta)
        self.w = z.T @ kernel_fit(z @ z.T, delta - self.intercept, 10.0)

    def gain(self, u):
        return float(self.intercept + (u - self.center) / self.scale @ self.w)
