"""Learn clause boundaries and assertion status from synthetic source reports.

These are proposals for a bounded transfer vocabulary. Neither score verifies
a premise. The model predicts offsets without consulting a fact parser, the
embedding bank or the other versions of an observation.
"""

import hashlib
import random
import re
from collections import Counter

import numpy as np
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55b_generate import PART, WORDS, phrase

SEED = 61041
PENALTY = 1.0
STEPS = 12
LIMIT = 14
ASSERT = (
    "The clerk confirmed that ",
    "It is recorded that ",
    "By noon, ",
    "A note says ",
    "",
)
HYPOTHETICAL = (
    "The clerk proposed that ",
    "They suggested that ",
    "If ",
    "Suppose ",
    "The plan was that ",
)
JOIN = ("; then ", " and ", ". Later, ", ", whereas ")
STYLES = ("active", "passive", "dative", "recipient")
TOKEN = re.compile(r"\w+|[^\w\s]")
LEXICON = {
    "person": PEOPLE,
    "number": (*WORDS, *map(str, NUMBERS)),
    "item": ITEMS,
    "verb": (*PAST, *PAST.values(), *PART.values()),
    "aux": ("did", "not", "was", "were", "to", "by", "might"),
}
TAG = {w.lower(): tag for tag, words in LEXICON.items() for w in words}
# Learn cue weights from the words in the training carriers. No evaluation lexicon.
CUES = tuple(
    sorted(
        {
            w.lower()
            for p in (*ASSERT, *HYPOTHETICAL)
            for w in TOKEN.findall(p)
            if w.isalpha()
        }
    )
)


def _samples():
    rng = random.Random(SEED)
    for names in (PEOPLE[:8], PEOPLE[8:]):
        for i in range(512):
            report, gold = "", {}
            for k in range(1 + i % 2):
                if k:
                    report += rng.choice(JOIN)
                a, b = rng.sample(names, 2)
                f = {
                    "actor": a,
                    "recipient": b,
                    "verb": rng.choice(tuple(PAST)),
                    "count": rng.choice(NUMBERS),
                    "item": rng.choice(ITEMS),
                    "negative": bool(rng.getrandbits(1)),
                }
                clause = phrase(f, rng.choice(STYLES), rng.random() < 0.2)[:-1]
                mode = rng.randrange(10)
                if mode < 2:
                    # Incomplete records are hard negatives for the boundary fit.
                    report += rng.choice(
                        (
                            f"{a} counted {f['count']} {f['item']} for {b}",
                            f"{a} met {b}",
                            f"{a} sent {f['count']} {f['item']}",
                            f"{a} sent tickets to {b}",
                            f"{a} {f['count']} {f['item']} to {b}",
                            f"{a} sent {f['count']} to {b}",
                        )
                    )
                    continue
                if mode == 2:
                    clause = f"{a} might {f['verb']} {f['count']} {f['item']} to {b}"
                report += (
                    rng.choice(ASSERT if mode >= 6 else HYPOTHETICAL)
                    if mode != 2
                    else ""
                )
                start = len(report)
                report += clause
                gold[start, len(report)] = mode >= 6
            yield report + ".", gold


def _windows(text):
    """Broad endpoint pruning, without matching internal order or a template."""
    tokens = list(TOKEN.finditer(text))
    words = [t.group().lower() for t in tokens]
    tags = [TAG.get(w, "other") for w in words]
    for i, tag in enumerate(tags):
        if tag not in ("person", "number"):
            continue
        for j in range(i + 2, min(i + LIMIT, len(tags))):
            if tags[j] not in ("person", "item"):
                continue
            sizes = Counter(tags[i : j + 1])
            # A categorical histogram lets the fit learn the required counts.
            x = [1, tag == "number", tags[j] == "item"]
            for key in ("person", "number", "verb", "item", "other"):
                x.extend(min(sizes[key], 3) == n for n in range(4))
            context = words[max(0, i - 3) : i]
            z = [1, "might" in words[i : j + 1], *(w in context for w in CUES)]
            yield (tokens[i].start(), tokens[j].end()), x, z


def _logistic(features, outcomes):
    """Newton steps on summed logistic loss and an L2 penalty including bias."""
    yz = np.asarray(features, dtype=np.float64) * np.asarray(outcomes)[:, None]
    w = np.zeros(yz.shape[1])
    for _ in range(STEPS):
        p = 1 / (1 + np.exp(yz @ w))
        grad = PENALTY * w - yz.T @ p
        curvature = yz.T @ ((p * (1 - p))[:, None] * yz)
        w -= np.linalg.solve(curvature + PENALTY * np.eye(w.size), grad)
    return w


def fit():
    """Train the second head on complete examples, including hypothetical ones."""
    boundary, complete, scope, asserted = [], [], [], []
    fingerprint = hashlib.sha256()
    for report, gold in _samples():
        fingerprint.update((repr((report, sorted(gold.items()))) + "\n").encode())
        found = 0
        for ix, x, z in _windows(report):
            boundary.append(x)
            complete.append(1.0 if ix in gold else -1.0)
            if ix in gold:
                found += 1
                scope.append(z)
                asserted.append(1.0 if gold[ix] else -1.0)
        if found != len(gold):
            raise ValueError("reference span outside candidate space")
    return {
        "boundary": _logistic(boundary, complete),
        "scope": _logistic(scope, asserted),
        "windows": len(boundary),
        "complete": len(scope),
        "assertions": asserted.count(1.0),
        "reference_sha256": fingerprint.hexdigest(),
    }


def receipt(model):
    result = {k: v for k, v in model.items() if k not in ("boundary", "scope")}
    return dict(
        result,
        reports=1024,
        seed=SEED,
        max_tokens=LIMIT,
        logistic_l2=PENALTY,
        newton_steps=STEPS,
        threshold=0,
        max_events=2,
        cue_words=list(CUES),
        weights_sha256=hashlib.sha256(
            np.concatenate((model["boundary"], model["scope"])).astype("<f8").tobytes()
        ).hexdigest(),
    )


def spans(model, text):
    """Return at most two nonoverlapping source slices in surface order."""
    if not isinstance(text, str) or len(text) > 4096:
        return []
    ranked = []
    for ix, x, z in _windows(text):
        score = min(model["boundary"] @ x, model["scope"] @ z)
        if score > 0:
            ranked.append((-score, ix))
    chosen = []
    for _, (a, b) in sorted(ranked):
        if all(b <= c or d <= a for c, d in chosen):
            chosen.append((a, b))
            if len(chosen) == 2:
                break
    return sorted(chosen)
