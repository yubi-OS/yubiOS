"""Q62b source check. Limit relation evidence to phrases about events.

This diagnostic is independent of the lever used for selecting verbs.
Reference examples and cue vocabulary were extended after the primary loss.
The three identities are possibilities about descriptions, not truth values.
"""

import re
from collections import Counter

import numpy as np
from q53_data import HERE, load
from q62_context import REFERENCES, fit, infer
from q62_reference import ROOT

LABELS = ("same", "distinct", "unknown")
NOUN = r"(?:event|transaction|exchange|transfer|delivery|occasion|incident|action|occurrence|handover|shipment|act|payment|sale|loan|dispatch|deal|gift)s?\b"
TOKEN = re.compile(
    r"\b(?:same|single|one|identical|that very|original|different|separate|distinct|second|new|another|independent|later|unrelated|two|additional)\s+(?:and the same |individual |actual |underlying |physical |specific |recorded |other |separate |distinct )?"
    + NOUN
)
UNCERTAIN = re.compile(
    r"\b(unclear|uncertain|unknown|unresolved|ambiguous|unsure|possibly|perhaps|whether|cannot tell|could be|might be|not known|no way|no evidence|not clear|not established|undetermined|no indication|unidentified|not necessarily|no confirmation|may refer)\b"
)
EXTRA = {
    "same": (
        "a single transfer",
        "one incident",
        "one underlying event",
        "an identical exchange",
        "the same physical transfer",
        "one transaction mentioned twice",
        "both refer to one transfer",
        "a single payment",
        "the original exchange",
    ),
    "distinct": (
        "two exchanges",
        "two transfers",
        "a separate transaction",
        "separate transactions",
        "different transfers",
        "distinct incidents",
        "one additional loan",
        "independent events",
        "two distinct deliveries",
        "new event",
    ),
    "unknown": (
        "a transfer",
        "two statements",
        "a different record",
        "a second copy",
        "the same sender",
        "an identical report",
        "a single witness",
        "the first statement",
        "two notes",
        "another account",
        "a later report",
    ),
}


def features(t):
    t = t.lower()
    phrases = TOKEN.findall(t)
    keys = {"bias"}
    for phrase in phrases:
        cue = phrase.split()[0]
        keys.add(cue)
        if "separate" in phrase or "distinct" in phrase:
            keys.add("separate")
    return keys


def relation_model():
    rows = [
        (features(t), i)
        for i, label in enumerate(LABELS)
        for t in REFERENCES[label] + EXTRA[label]
    ]
    cols = sorted(set.union(*(x for x, _ in rows)))
    x = np.array([[int(w in f) for w in cols] for f, _ in rows])
    y = np.eye(3)[[i for _, i in rows]]
    return cols, np.linalg.solve(x.T @ x + 0.25 * np.eye(len(cols)), x.T @ y)


def relation(model, text, mentions):
    if len(mentions) != 2:
        return "none"
    (_, b), (c, _) = [m["span"] for m in mentions]
    a, d = mentions[0]["span"][0], mentions[1]["span"][1]
    raw = " ".join([text[:a], text[b:c], text[d:]]).lower()
    raw = re.sub(r"\bdeliveries\b", "delivery", raw)
    if UNCERTAIN.search(raw) or re.search(
        r"\b(not|never|no)\s+(?:the\s+)?(?:same|one|two|distinct|separate|different)\b",
        raw,
    ):
        return "unknown"
    f = features(raw)
    cols, coef = model
    if not (f & set(cols)) - {"bias"}:
        return "unknown"
    return LABELS[int(np.argmax([int(k in f) for k in cols] @ coef))]


def evaluate():
    shared = fit()
    specific = relation_model()
    result = {}
    for name, rows in (
        ("primary", load(ROOT / "reports.json")),
        ("challenge", load(HERE / "q62_challenge.json")),
        ("links", load(HERE / "q62_links.json")),
    ):
        counts = Counter()
        groups = {}
        for r in rows:
            target = r["identity"]
            if target == "none":
                continue
            out = infer(shared, r["text"])
            a = out["identity"]
            b = relation(specific, r["text"], out["mentions"])
            counts["pairs"] += 1
            counts["repaired"] += b == target != a
            counts["lost"] += a == target != b
            for reader, decision in (("joint", a), ("local", b)):
                counts[reader + "_correct"] += target == decision
                counts[reader + "_" + target + "->" + decision] += 1
                if name == "links":
                    groups.setdefault((r["block"], reader), []).append(
                        target == decision
                    )
        if name == "links":
            if len(groups) != 32 or not all(len(g) == 3 for g in groups.values()):
                raise ValueError("triplets")
            for (_, reader), values in groups.items():
                counts[reader + "_triplets"] += all(values)
        result[name] = dict(counts)
    return result
