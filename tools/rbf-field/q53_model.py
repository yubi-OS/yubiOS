"""SSM Q53. Single pair inference in NumPy. No annotations, task IDs or alternatives."""

import itertools
import re

import numpy as np
from scipy.special import softmax

LABELS = ("supported", "contradicted", "unknown")
ARMS = ("cosine", "claim", "vector", "text", "hybrid")
NEG = {
    "not",
    "no",
    "none",
    "neither",
    "nobody",
    "nowhere",
    "without",
    "never",
    "nothing",
    "cannot",
    "hardly",
    "nor",
}
AUX = {
    "a",
    "an",
    "the",
    "be",
    "is",
    "are",
    "was",
    "were",
    "been",
    "being",
    "has",
    "have",
    "had",
    "do",
    "did",
    "does",
    "there",
    "of",
    "by",
    "to",
}
UNIVERSAL = {"all", "every", "each", "both", "always", "only", "everyone", "everybody"}
WEAK = {
    "some",
    "any",
    "few",
    "many",
    "may",
    "might",
    "can",
    "could",
    "if",
    "whether",
    "or",
    "sometimes",
    "possibly",
    "perhaps",
}
QUANT = {
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "twenty",
    "hundred",
    "thousand",
    "first",
    "second",
    "third",
    "single",
    "pair",
    "several",
    "half",
    "double",
}
# General lexical contrasts. A mismatch is a feature, never verification.
OPPOSITE = [
    s.split("/")
    for s in [
        "before/after",
        "earlier/later",
        "up/down",
        "above/below",
        "under/over",
        "more/less",
        "first/last",
        "left/right",
        "ahead/behind",
        "north/south",
        "east/west",
        "inside/outside",
        "indoors/outdoors",
        "increase/decrease",
        "larger/smaller",
        "higher/lower",
        "faster/slower",
        "open/closed",
        "empty/full",
        "win/lose",
        "accept/reject",
        "same/different",
        "positive/negative",
        "true/false",
        "on/off",
        "start/stop",
        "entering/leaving",
        "sitting/standing",
        "sleeping/awake",
        "old/young",
    ]
]


def words(s):
    if not isinstance(s, str) or not s.strip():
        raise ValueError("nonempty passage and claim required")
    return re.findall(r"[^\W_]+", s.casefold().replace("’", "'").replace("n't", " not"))


def stem(s):
    if s.endswith("ies") and len(s) > 4:
        return s[:-3] + "y"
    for suffix in ("ing", "ed", "es", "s"):
        if len(s) >= len(suffix) + 3 and s.endswith(suffix):
            a = s[: -len(suffix)]
            if suffix == "s" and s.endswith(("ss", "is", "us")):
                return s
            if suffix in ("ing", "ed") and a[-1] == a[-2]:
                a = a[:-1]
            return a
    return s


def div(n, d):
    return n / max(1, d)


def overlaps(a, b):
    n = len(a & b)
    return [
        div(n, len(a)),
        div(n, len(b)),
        div(n, len(a | b)),
        np.log1p(len(b - a)),
        np.log1p(len(a - b)),
    ]


def grams(a):
    return set(itertools.pairwise(a))


def cues(p, h):
    a, b = words(p), words(h)
    x, y = set(a), set(b)
    u = [stem(s) for s in a if s not in NEG | AUX]
    v = [stem(s) for s in b if s not in NEG | AUX]
    r, s = set(u), set(v)
    q, t = ({k for k in z if k.isdigit() or k in QUANT} for z in [x, y])
    before = [u.index(k) for k in dict.fromkeys(v) if k in r]
    inv = sum(i > j for i, j in itertools.pairwise(before))
    opposed = any(
        (i in x - y and j in y - x) or (i in y - x and j in x - y) for i, j in OPPOSITE
    )
    f = [
        len(a) / 20,
        len(b) / 20,
        np.log((1 + len(a)) / (1 + len(b))),
        x == y,
        r == s,
        r <= s,
        s <= r,
        a == b,
        inv > 0,
        div(inv, len(before) - 1),
        len(before) > 1 and before[0] > before[-1],
        bool(q and t and q != t),
        bool(t - q),
        opposed,
    ]
    for keys in [NEG, UNIVERSAL, WEAK, {"and", "or", "but"}, {"by"}]:
        left, right = bool(x & keys), bool(y & keys)
        f.extend([left, right, left != right])
    f += (
        overlaps(x, y)
        + overlaps(r, s)
        + overlaps(grams(a), grams(b))
        + overlaps(grams(u), grams(v))
    )
    f += overlaps(
        {w[i : i + 3] for w in r for i in range(len(w) - 2)},
        {w[i : i + 3] for w in s for i in range(len(w) - 2)},
    )
    return f


def unit(x):
    x = np.asarray(x, dtype=np.float64)
    n = np.linalg.norm(x, axis=1, keepdims=True)
    if (
        x.ndim != 2
        or x.shape[1] != 1024
        or not np.isfinite(x).all()
        or np.any(n <= 1e-8)
    ):
        raise ValueError("expected nonzero finite BGE-M3 vectors")
    return (x / n).astype(np.float32)


def features(p, h, a, b):
    """A fixed, inductive map. No batch normalization or fitting on the query."""
    if not (len(p) == len(h) == len(a) == len(b)):
        raise ValueError("pair lengths")
    x, y = unit(a), unit(b)
    d = y - x
    size = np.linalg.norm(d, axis=1, keepdims=True)
    cos = (x * y).sum(1, keepdims=True).clip(-1, 1)
    radial = np.exp(-(((cos - np.linspace(0.1, 1, 13, dtype=np.float32)) / 0.072) ** 2))
    text = np.array([cues(u, v) for u, v in zip(p, h, strict=True)], dtype=np.float32)
    # Preserve an oriented displacement, its length and a symmetric product.
    return {
        "claim": y,
        "contrast": np.column_stack([d / size.clip(1e-6), abs(d), x * y]),
        "cosine": np.column_stack([cos, radial, size]),
        "text": text,
    }


def design(f, arm):
    if arm == "claim":
        return f["claim"], None
    z = f["contrast"] if arm in ("hybrid", "vector") else None
    if arm == "text":
        return None, f["text"]
    if arm == "hybrid":
        return z, np.column_stack([f["cosine"], f["text"]])
    if arm in ("cosine", "vector"):
        return z, f["cosine"]
    raise ValueError(arm)


def standard(x, mu, sd):
    # Suppress feature columns that were constant during fitting.
    return np.where(sd > 1e-6, np.clip((x - mu) / sd, -5, 5), 0.0)


def forward(f, w, arm="hybrid"):
    z, t = design(f, arm)
    blocks = []
    if z is not None:
        a = standard(z, w["zm"], w["zs"])
        blocks.append(np.tanh(a @ w["wz"] + w["bz"]))
    if t is not None:
        blocks.append(standard(t, w["tm"], w["ts"]))
    y = np.column_stack(blocks)
    a = np.tanh(y @ w["w1"] + w["b1"])
    return (a @ w["w2"] + w["b2"]).astype(float)


def predictions(f, w, arm="hybrid"):
    q = forward(f, w, arm)
    return softmax(q[:, :3] / float(w["temperature"]), axis=1), np.clip(
        q[:, 3] + 3, 1, 5
    )


def load_weights(file):
    with np.load(file, allow_pickle=False) as f:
        w = dict(f)
    if not all(np.isfinite(v).all() for v in w.values()) or not (
        0 < float(w["temperature"]) and 0 <= float(w["cut"]) <= 1.01
    ):
        raise ValueError("weights")
    return w


def judge(passage, claim, p, h, w):
    f = features([passage], [claim], [p], [h])
    prob, sim = predictions(f, w)
    best = int(prob[0].argmax())
    selected = bool(prob[0, best] >= float(w["cut"]))
    return {
        "decision": LABELS[best] if selected else "abstain",
        "prediction": LABELS[best],
        "probabilities": dict(zip(LABELS, prob[0].tolist(), strict=True)),
        "relatedness": float(sim[0]),
        "verified": False,
    }
