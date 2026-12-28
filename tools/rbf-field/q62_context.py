"""Q62 source reader. All outputs are proposals, never verified premises.

The proposal grammar knows the Q55b vocabulary and four POS orders. It does
not provide field values to the selector. Scope is the commitment of the
writer, independent of the polarity expressed *inside* the proposed span.
The relation concerns the two described events, even if one is hypothetical.
We learn a balanced joint classifier over the Cartesian product of two
commitments and one relation. Core words are masked except for modality.
No agreement of names, payload or polarity can establish event identity.

Limits: English cue vocabulary, two nonnested mentions, simple clause breaks.
A reference to the same report is not necessarily a reference to the same
event. Do not use these outputs to verify a transfer or apply exclusion.
"""

import hashlib
import itertools
import random
import re

import numpy as np
from q61_boundary import TAG, TOKEN

SEED = 62071
RIDGE = 2.0
# Each underscore stands for a complete mention. These are training contexts.
TRAIN = {
    "asserted": (
        "_",
        "We know that _",
        "It was verified that _",
        "The evidence shows that _",
        "The record confirms that _",
        "The clerk confirmed that _",
        "The witness established that _",
        "The account that _ was verified",
        "The statement that _ was confirmed",
        "In fact, _",
        "The claim that _ is true",
        "The log records that _",
        "The ledger states that _",
        "The files prove that _",
        "According to the verified transcript, _",
        "Yesterday, _",
        "_ as confirmed by the clerk",
        "The audit documents that _",
        "The minutes show that _",
        "It is certain that _",
        "We checked that _",
        "The evidence that _ was conclusive",
    ),
    "planned": (
        "They planned that _",
        "The proposal was that _",
        "The plan is that _",
        "They proposed that _",
        "They intend that _",
        "They scheduled it so that _",
        "Their intention was that _",
        "A proposed arrangement was that _",
        "It is intended that _",
        "The suggestion that _ is on the agenda",
        "The draft calls for _",
        "_ was only planned",
        "_ was their goal",
        "The schedule says _",
        "The proposed plan says _",
        "The plan called for _",
    ),
    "hypothetical": (
        "Suppose _",
        "Imagine that _",
        "Assume _",
        "What if _",
        "If _, we could leave",
        "Unless _, stay",
        "Provided that _",
        "It is possible that _",
        "The possibility that _ remains open",
        "In a hypothetical case, _",
        "Perhaps _",
        "Maybe _",
        "It is conceivable that _",
        "The scenario assumes that _",
        "That _ is just a possibility",
        "The condition was that _",
        "The conjecture is that _",
        "For example, suppose _",
        "If _",
        "In theory, _",
        "Possibly _",
        "They speculated that _",
    ),
    "reported": (
        "It is said that _",
        "The courier reported that _",
        "We heard that _",
        "It was alleged that _",
        "A rumor says that _",
        "The allegation that _ remains unverified",
        "They claim that _",
        "A witness claimed that _",
        "The account that _ is unconfirmed",
        "_ according to a rumor",
        "The report that _ was not confirmed",
        "They say _",
        "The rumor that _ is unverified",
        "The report that _ was never verified",
        "Reportedly, _",
        "A source said that _",
        "An unverified statement says _",
        "Hearsay suggests that _",
        "They whispered that _",
        "Allegedly _",
        "There are rumors that _",
        "We were told that _",
        "The report says _",
        "The account that _ was never confirmed",
        "The story goes that _",
    ),
    "questioned": (
        "_?",
        "Did _?",
        "Was _?",
        "Were _?",
        "Is it true that _?",
        "We asked if _",
        "They wondered whether _",
        "The question is whether _",
        "Can anyone confirm that _?",
        "Who knows whether _?",
        "She asked whether _",
        "Is it confirmed that _?",
        "Does the record show that _?",
        "The inquiry asks if _",
        "Is it verified that _?",
        "They questioned whether _",
        "We wonder whether _",
        "Is it the case that _?",
        "Tell me whether _",
    ),
    "unknown": (
        "We cannot tell whether _",
        "It is unknown whether _",
        "They doubted that _",
        "The claim that _ was rejected",
        "There is no evidence that _",
        "The allegation that _ was false",
        "It is unclear whether _",
        "We could not verify that _",
        "They denied that _",
        "The claim that _ was disputed",
        "It is uncertain whether _",
        "They did not confirm that _",
        "We doubt that _",
        "The statement that _ is false",
        "We have no proof that _",
    ),
}
REFERENCES = {
    "same": (
        "the same transfer",
        "the identical transaction",
        "the same event again",
        "another mention of the same event",
        "the very same incident",
        "a duplicate of the earlier entry",
        "the original transfer",
        "the very same exchange",
        "the same one",
        "that same delivery",
        "a restatement of the first event",
        "a retelling of the transfer",
        "this same transaction",
        "a duplicate description",
        "the same event",
        "one event described twice",
        "one and the same event",
        "the same occasion",
    ),
    "distinct": (
        "a separate event",
        "another transfer",
        "a different transaction",
        "a second incident",
        "a new delivery",
        "a distinct transfer",
        "a later event",
        "on another occasion",
        "two separate transactions",
        "an unrelated event",
        "in a different exchange",
        "another event",
        "two distinct transfers",
        "a second transfer",
        "a separate occasion",
        "again",
        "a repeat transfer",
        "a subsequent delivery",
        "a different event",
        "once more",
    ),
    "unknown": (
        "",
        "the transaction",
        "the transfer",
        "an event",
        "no link was given",
        "a second account",
        "another witness",
        "the same courier",
        "the same parties",
        "another report",
        "the same item",
        "the same account",
        "a separate note",
        "the next statement",
        "a different witness",
        "a new entry",
        "the same people",
        "possibly the same event",
        "it is unclear if it was a separate event",
        "whether the transfers were the same is unknown",
        "no event identifier",
    ),
}
BREAK = re.compile(
    r"(?<=[.!?;])|\b(?:but|whereas|while|yet|and then|and)\b", re.IGNORECASE
)
MODAL = {
    "might": "perhaps",
    "could": "perhaps",
    "would": "suppose",
    "may": "perhaps",
    "plans": "plan",
    "intends": "intention",
    "will": "planned",
    "allegedly": "allegedly",
    "reportedly": "reportedly",
    "possibly": "possibly",
    "supposedly": "allegedly",
}
# Closed POS templates. Allow an adverb, intervening auxiliaries and modals.
CORE = re.compile(r"(?:P[AX]{0,6}V(?:NIA?P|PNI)|NI[AX]{0,6}VAPAP)")
TYPES = {"person": "P", "verb": "V", "item": "I", "number": "N", "aux": "A"}


def _propose(text):
    tokens = list(TOKEN.finditer(text))
    words = [m.group().lower() for m in tokens]
    tags = "".join(TYPES.get(TAG.get(w), "X" if w.isalpha() else ".") for w in words)
    out = []
    for m in CORE.finditer(tags):
        i, j = m.span()
        a, b = tokens[i].start(), tokens[j - 1].end()
        if BREAK.search(text[a:b]):
            continue
        mid = " ".join(MODAL[w] for w in words[i:j] if w in MODAL)
        out.append((a, b, mid))
        if len(out) > 2:
            return []
    return out


def _words(s):
    words = re.findall(r"[a-z]+|\?", s.lower().replace("rumour", "rumor"))
    return [re.sub(r"(?:ing|ed|es|s)$", "", w) if len(w) > 5 else w for w in words]


def _features(s):
    words = _words(s)
    return set(words) | {" ".join(pair) for pair in itertools.pairwise(words)}


def _columns(a, b, r):
    return {k + ":" + x for k, f in zip("abr", (a, b, r)) for x in f} | {"intercept"}


# Remove explicit event references from commitment features only. A new
# reference does not by itself put the clause into the hypothetical mood.
REF = re.compile(
    r"\b(?:(?:for|in|about|regarding|on|of|as|concerning)\s+)?"
    r"(?:(?:the|that|this|a|an|one|yet|very)\s+)*"
    r"(?:same|identical|distinct|separate|second|new|another|different|later|original)"
    r"\s+(?:event|transaction|transfer|delivery|occasion|exchange|incident)\b",
    re.IGNORECASE,
)


def _status(s):
    # Distinguish embedded negation of a verification cue from a local denial.
    left, right = REF.sub(" ", s).split("_", 1)
    f = _features(left) | _features(right)
    f.update("after " + w for w in _words(right))
    if "?" in right:
        f.update({"?", "question mark"})
    if not f:
        f.add("bare")
    return f


def _sample(single):
    rng = random.Random(SEED)
    states = (
        [(y, "", "") for y in TRAIN]
        if single
        else list(itertools.product(TRAIN, TRAIN, REFERENCES))
    )
    # Independent draws, including conflicting accounts about one event.
    for y, z, r in states:
        for _ in range(128 if single else 32):
            a = _status(rng.choice(TRAIN[y]))
            b = _status(rng.choice(TRAIN[z])) if z else set()
            link = rng.choice(REFERENCES[r]) if r else ""
            if link and rng.random() < 0.5:
                b |= _features(REF.sub(" ", link))
            yield _columns(a, b, _features(link)), (y, z, r)


def _fit(single):
    examples = list(_sample(single))
    states = sorted({s for _, s in examples})
    columns = sorted(set.union(*(x for x, _ in examples)))
    vocab = {k: i for i, k in enumerate(columns)}
    x = np.zeros((len(examples), len(columns)))
    y = np.zeros((len(examples), len(states)))
    for i, (f, label) in enumerate(examples):
        x[i, [vocab[k] for k in f]] = 1
        y[i] = [
            sum(a == b for a, b in zip(candidate, label)) + (candidate == label)
            for candidate in states
        ]
    # One multivariate ridge regression over joint states. Target utility
    # counts matching components plus one bonus for an exact tuple.
    w = np.linalg.solve(x.T @ x + RIDGE * np.eye(x.shape[1]), x.T @ y)
    return {"vocab": vocab, "states": states, "weights": w, "examples": len(x)}


def fit():
    return {1: _fit(True), 2: _fit(False)}


def receipt(model):
    return {
        "seed": SEED,
        "ridge": RIDGE,
        "heads": [
            {
                "rows": m["examples"],
                "columns": len(m["vocab"]),
                "states": len(m["states"]),
                "sha256": hashlib.sha256(
                    m["weights"].astype("<f8").tobytes()
                ).hexdigest(),
            }
            for m in model.values()
        ],
    }


def infer(model, text):
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("expected nonempty source of at most 4096 characters")
    core = _propose(text)
    n = len(core)
    if not n:
        return {"mentions": [], "identity": "none"}
    m = model[n]
    features = []
    residual = []
    for i, (a, b, mid) in enumerate(core):
        start = core[i - 1][1] if i else 0
        end = core[i + 1][0] if i + 1 < n else len(text)
        left = BREAK.split(text[start:a])[-1]
        right = BREAK.split(text[b:end])[0]
        features.append(
            _status(left.replace("_", " ") + " " + mid + "_" + right.replace("_", " "))
        )
        residual.append(text[start:a])
    residual.append(text[core[-1][1] :])
    link = _features(" ".join(residual)) if n == 2 else set()
    # Identical fields alone supply no affirmative identity evidence.
    cues = {
        "same",
        "identical",
        "duplicate",
        "original",
        "restatement",
        "retelling",
        "twice",
        "separate",
        "another",
        "different",
        "second",
        "new",
        "distinct",
        "later",
        "unrelated",
        "again",
        "repeat",
        "subsequent",
        "once",
    }
    unlinked = not set(_words(" ".join(sorted(cues)))).intersection(link)
    cols = _columns(features[0], features[1] if n == 2 else set(), link)
    ids = sorted(m["vocab"][k] for k in cols if k in m["vocab"])
    scores = m["weights"][ids].sum(0)
    # Constrain the joint search rather than overriding the relation afterward.
    for j, (first, second, relation) in enumerate(m["states"]):
        if unlinked and relation in ("same", "distinct"):
            scores[j] = -np.inf
        for k, scope in enumerate((first, second)[:n]):
            if scope != "unknown" and not any(
                "ab"[k] + ":" + f in m["vocab"] for f in features[k]
            ):
                scores[j] = -np.inf
    y, z, r = m["states"][int(scores.argmax())]
    return {
        "mentions": [
            {"span": [a, b], "scope": s} for (a, b, _), s in zip(core, (y, z))
        ],
        "identity": r or "none",
    }
