"""Source-only occurrence permissions. No held-out facts, scene or partner inputs."""

import math
import re
from itertools import combinations

import numpy as np
from scipy.special import expit
from ssm_cross_panel import read_fields

PENALTY = 0.5
COUNT_WORDS = {"two", "three", "four", "five"}
GROUP_TERMS = ("bias", "different_actor", "different_total", "empty_intersection")


def _actor_features(row, text):
    """Compare anonymous left and right contexts, independent of name indexing."""
    people = [x.lower() for x in row["people"]]
    if len(people) != 2 or len(set(people)) != 2:
        raise ValueError("need two distinct names")
    stations = {x.lower() for x in row["stations"]}
    s = re.sub(r"\b" + re.escape(row["verb"].lower()) + r"\b", " VERB ", text.lower())
    tokens = re.findall(r"VERB|[a-z0-9]+", s)
    a, b = (tokens.index(k) for k in people)
    words = [
        "NAME"
        if t in people
        else "SITE"
        if t in stations
        else "N"
        if t.isdigit() or t in COUNT_WORDS
        else t
        for t in tokens
    ]

    def cues(pos, other):
        w = ["^", "^", *words, "$", "$"]
        out = {"first"} if pos < other else set()
        if "VERB" in words and pos < words.index("VERB"):
            out.add("precedes_predicate")
        out.update(
            (
                "prev:" + w[pos + 1],
                "next:" + w[pos + 3],
                "left:" + " ".join(w[pos : pos + 2]),
                "right:" + " ".join(w[pos + 3 : pos + 5]),
            )
        )
        return out

    x, y = cues(a, b), cues(b, a)
    return {k: int(k in x) - int(k in y) for k in x ^ y}


def _learn(rows, labels, intercept=False):
    """Newton iterations for summed binary log loss and fixed ridge penalty."""
    x, y = np.asarray(rows, float), np.asarray(labels, float)
    if len(x) == 0 or len(set(y)) != 2:
        raise ValueError("need both classes")
    w = np.zeros(x.shape[1])
    reg = PENALTY * np.eye(len(w))
    if intercept:
        reg[0, 0] = 0
    for _ in range(80):
        p = expit(x @ w)
        h = (x.T * (p * (1 - p))) @ x + reg
        delta = np.linalg.solve(h, x.T @ (p - y) + reg @ w)
        w -= delta
        if np.linalg.norm(delta) < 1e-10:
            return w.tolist()
    raise ArithmeticError("fit failed")


def _groups(actors, fields):
    for k in range(2, len(fields) + 1):
        for ids in combinations(range(len(fields)), k):
            places = set.intersection(*(set(fields[i][1]) for i in ids))
            yield (
                sum(1 << i for i in ids),
                [
                    1,
                    int(len({actors[i] for i in ids}) > 1),
                    int(len({fields[i][0] for i in ids}) > 1),
                    int(not places),
                ],
            )


def _target(facts, mask):
    """Permission label from the reference reports' common possible witnesses."""
    witnesses = [
        {(y, q, s) for s in stations}
        for i, (y, q, stations) in enumerate(facts)
        if mask & (1 << i)
    ]
    return int(bool(set.intersection(*witnesses)))


def train(rows):
    """Fit sender sign and group permission using only the development split."""
    cues = []
    y = []
    groups = []
    target = []
    for r in rows:
        if r["split"] != "train":
            raise ValueError("training split required")
        fields = []
        actors = []
        for text, (a, _, _) in zip(r["lines"], r["facts"], strict=True):
            fields.append(read_fields(r, text))
            cues.append(_actor_features(r, text))
            actors.append(a)
            y.append(1 - a)
        for mask, x in _groups(actors, fields):
            groups.append(x)
            target.append(_target(r["facts"], mask))
    cols = sorted({key for c in cues for key in c})
    values = _learn([[c.get(k, 0) for k in cols] for c in cues], y)
    coef = _learn(groups, target, intercept=True)
    return {
        "actor": dict(zip(cols, values, strict=True)),
        "group": dict(zip(GROUP_TERMS, coef, strict=True)),
        "mentions": len(y),
        "subsets": len(target),
        "positive_subsets": sum(target),
    }


def infer(row, model):
    """Positive margin selects the first participant. A zero is a first-slot tie."""
    margins = []
    fields = []
    for line in row["lines"]:
        fields.append(read_fields(row, line))
        x = _actor_features(row, line)
        margins.append(math.fsum(x.get(k, 0) * v for k, v in model["actor"].items()))
    actor = [int(m < 0) for m in margins]
    weights = [model["group"][k] for k in GROUP_TERMS]
    scores = {
        mask: sum(a * b for a, b in zip(x, weights, strict=True))
        for mask, x in _groups(actor, fields)
    }
    return {"actor": actor, "margin": margins, "groups": scores}
