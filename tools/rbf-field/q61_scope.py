"""Post-lock scope experiment. Never alter the primary detector or its menus.

Fit a supplemental acceptance filter on synthetic local contexts. Hold the
proposed spans fixed. Test left context against left plus right with the
same examples. The independent holdout is read only by the evaluator.
"""

import hashlib
import itertools
import re
from collections import Counter

import numpy as np
import q61_boundary as detector

# Each underscore is one complete candidate, including any local denial.
POSITIVE = (
    "_.",
    "The record confirms that _.",
    "The witness verified that _.",
    "It was confirmed that _.",
    "The audit proved that _.",
    "In fact, _.",
    "The ledger states that _.",
    "Yesterday _.",
    "In the end _.",
    "The report that _ was verified.",
    "The account that _ was confirmed.",
    "The statement that _ was true.",
    "We know that _.",
    "We confirmed that _.",
    "The log shows that _.",
    "It is certain that _.",
    "The claim that _ is accurate.",
    "_ according to the transcript.",
    "_ before dinner.",
    "_ on Friday.",
    "Following a check, _.",
    "Yes, _.",
    "Although the forecast was uncertain, _.",
)
NEGATIVE = (
    "The clerk proposed that _.",
    "It is possible that _.",
    "Suppose _.",
    "If _, the totals would change.",
    "Unless _, wait.",
    "There is a rumor that _.",
    "The allegation that _ remains unverified.",
    "The claim that _ is unconfirmed.",
    "The report that _ was never verified.",
    "The statement that _ was false.",
    "The report that _ was disputed.",
    "That _ is only a possibility.",
    "We doubt that _.",
    "We cannot confirm that _.",
    "Nobody knows whether _.",
    "I wonder if _.",
    "Did _?",
    "Was _?",
    "Is it true that _?",
    "Do we know whether _?",
    "Has anyone confirmed that _?",
    "_?",
    "The plan was that _.",
    "Imagine _.",
    "We heard that _.",
    "They suggested that _.",
    "The account that _ was denied.",
    "The claim that _ is uncertain.",
    "There is no evidence that _.",
    "It is unknown whether _.",
    "The claim that _ is only a rumor.",
    "Might _?",
    "Were _?",
    "They asked whether _.",
    "A draft suggests that _.",
    "We could not verify that _.",
)


def context(text, span, right):
    """Omit all internal words, so a transfer denial is never a rejection cue."""
    a, b = span
    left = re.split(r"[.!?;]|\b(?:but|yet|while|whereas)\b", text[:a].lower())[-1]
    tail = re.split(r"(?<=[.!?;])|,|\b(?:but|yet|while|whereas)\b", text[b:].lower())[0]
    x = {"bias"}
    for name, words in (
        ("l", re.findall(r"[a-z]+", left)[-7:]),
        ("r", re.findall(r"[a-z]+|\?", tail)[:7] if right else []),
    ):
        x.update(name + " " + w for w in words)
        x.update(name + " " + u + " " + v for u, v in itertools.pairwise(words))
    return x


def fit(right):
    examples = []
    for sign, patterns in ((1, POSITIVE), (-1, NEGATIVE)):
        for s in patterns:
            start = s.index("_")
            examples.append((context(s, (start, start + 1), right), sign))
    names = sorted(set().union(*(x for x, _ in examples)))
    design = [[int(k in features) for k in names] for features, _ in examples]
    weights = detector._logistic(design, [label for _, label in examples])
    return dict(zip(names, weights, strict=True))


def accept(model, text, span, right):
    features = context(text, span, right)
    return sum(w for k, w in model.items() if k in features) > 0


def filter_spans(models, text):
    first, left, both = models
    base = detector.spans(first, text)
    return {
        "learned": base,
        "left": [s for s in base if accept(left, text, s, False)],
        "both": [s for s in base if accept(both, text, s, True)],
    }


def train():
    return detector.fit(), fit(False), fit(True)


def receipt(models):
    return {
        "base": detector.receipt(models[0])["weights_sha256"],
        "training": [len(POSITIVE), len(NEGATIVE)],
        "models": [
            {
                "features": len(head),
                "sha256": hashlib.sha256(
                    ("\n".join(head)).encode()
                    + np.array(list(head.values()), dtype="<f8").tobytes()
                ).hexdigest(),
            }
            for head in models[1:]
        ],
    }


def evaluate(rows):
    models = train()
    counts = {m: Counter() for m in ("learned", "left", "both")}
    predictions = {}
    for r in rows:
        expected = [tuple(p) for p in r["spans"]]
        if r["id"] in predictions or any(
            not 0 <= a < b <= len(r["text"]) for a, b in expected
        ):
            raise ValueError("scope fixture")
        outputs = filter_spans(models, r["text"])
        predictions[r["id"]] = outputs
        for name, spans in outputs.items():
            hits = len(set(expected) & set(spans))
            counts[name].update(
                reports=1,
                exact=int(spans == expected),
                gold=len(expected),
                detected=len(spans),
                true=hits,
                missed=len(expected) - hits,
                extra=len(spans) - hits,
                empty=int(not expected),
                false_alarm=int(bool(spans) and not expected),
                matched_positive=int(bool(expected) and expected == spans),
            )
    return {"fit": receipt(models), "counts": counts, "predictions": predictions}
