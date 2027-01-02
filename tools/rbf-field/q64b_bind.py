"""Q64b source-only transfer proposals. Never evidence of event identity.

Closed vocabulary, deterministic candidate grammar, three learned binary decisions.
The token offsets refer to the unchanged source. Unknown roles are not filled by an
embedding or another report. Coordination can share an explicit active subject
within the same sentence. Arbitrary coreference and nested clauses remain outside
this grammar.
"""

import hashlib
import json
import random
import re

import numpy as np
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55b_generate import PART, WORDS
from q62_context import TRAIN

SEED = 6434201
RIDGE = 1.0
NAMES = {name.lower(): name for name in PEOPLE}
COUNTS = dict(zip(WORDS, NUMBERS)) | {str(i): i for i in NUMBERS}
VERBS = {w: v for v in PAST for w in (v, PAST[v], PART[v])}
TOKEN = re.compile(r"\w+(?:['’]\w+)?|[^\w\s]")
STOP = {".", ";", "!", "?"}
JOIN = {
    "but",
    "while",
    "yet",
    "whereas",
    "and",
    "then",
    "nor",
    "although",
    "before",
    "after",
    "though",
}
QUOTES = {'"', "“", "”", "‘", "’", "'"}
# Additional development contexts. Target polarity is crossed with each one.
EXTRA = {
    "asserted": (
        "At the counter, _",
        "After a delay, _",
        "Finally, _",
        "The signed register establishes that _",
        "We never lost the form, but _",
        "No delay occurred when _",
        "In spite of the delay, _",
        "_ but no receipt was filed",
        "_ even though no one signed",
        "For the record, _",
        "The report confirms that _",
        "No one disputed that _",
        "The board never met, but _",
    ),
    "defer": (
        "There was no confirmation that _",
        "Nothing establishes that _",
        "The clerk never confirmed that _",
        "We didn't establish that _",
        "The audit failed to prove that _",
        "The assertion that _ remains in doubt",
        "The witness denies that _",
        "They hoped that _",
        "A rumor alleges that _",
        "It remains to be seen whether _",
        "They wish that _",
        "According to an unconfirmed rumor, _",
        "The archivist has not authenticated the statement that _",
        "The story that _ is just hearsay",
        "Nobody verified that _",
        "Without proof that _, we cannot close",
        "They speculated that _",
        "The clerk said that _",
        "If _, the record will be updated",
    ),
}


def _training():
    rng = random.Random(SEED)
    for state, contexts in [*TRAIN.items(), *EXTRA.items()]:
        for context in contexts:
            for form in range(8):
                for neg in (False, True):
                    a, b = rng.sample(PEOPLE, 2)
                    v = rng.choice(tuple(PAST))
                    payload = f"{rng.choice(NUMBERS)} {rng.choice(ITEMS)}"
                    past = rng.choice([PAST[v], "had " + PART[v], "quickly " + PAST[v]])
                    if neg:
                        past = rng.choice(
                            [
                                "did not " + v,
                                "never " + PAST[v],
                                "didn't " + v,
                                "had not " + PART[v],
                            ]
                        )
                    part = (rng.choice(["not ", "never "]) if neg else "") + PART[v]
                    clause = [
                        f"{a} {past} {payload} to {b}",
                        f"{a} {past} {b} {payload}",
                        f"{b} was {part} {payload} by {a}",
                        f"{payload} were {part} to {b} by {a}",
                        f"{payload} were {part} by {a} to {b}",
                        f"To {b}, {a} {past} {payload}",
                        f"{payload} that {a} {past} {b}",
                        f"{a}, in the courtyard, {past} {payload} to {b}",
                    ][form]
                    yield context.replace("_", clause), a, neg, state == "asserted"


def train_texts():
    return [r[0] for r in _training()]


def _tokens(text):
    tokens = list(TOKEN.finditer(text))
    return tokens, [t.group().lower().replace("’", "'") for t in tokens]


def _predicates(words):
    for i, w in enumerate(words):
        if w not in VERBS:
            continue
        # "show that..." can introduce the actual transfer.
        if VERBS[w] == "show" and words[i + 1 : i + 2] in (["that"], ["whether"]):
            continue
        yield i


def _windows(words):
    """Keep adjacent predicates apart, retaining shared clause punctuation."""
    start = 0
    for end in range(len(words) + 1):
        if end < len(words) and words[end] not in STOP:
            continue
        ps = list(_predicates(words[start:end]))
        ps = [i + start for i in ps]
        left = start
        for k, p in enumerate(ps):
            if k + 1 < len(ps):
                nex = ps[k + 1]
                cuts = [j for j in range(p + 1, nex) if words[j] in JOIN]
                if not cuts:
                    cuts = [j for j in range(p + 1, nex) if words[j] in {",", "—", ":"}]
                right = cuts[-1] if cuts else nex
            else:
                right = end
            yield start, left, p, right, end
            left = right
        start = end + 1


def _arguments(words, left, p, right, shared):
    people = [i for i in range(left, right) if words[i] in NAMES]
    payloads = [
        (i, i + 1)
        for i in range(left, right - 1)
        if words[i] in COUNTS and words[i + 1] in ITEMS
    ]
    if len(payloads) != 1:
        return
    n, t = payloads[0]
    if (
        len(people) == 1
        and people[0] > p
        and shared is not None
        and words[left] in {"and", "but", "then", "yet"}
        # Require an omitted subject instead of guessing a new name or pronoun.
        and all(
            w in JOIN
            or w
            in {"also", "did", "not", "didn't", "never", "later", "subsequently", ","}
            for w in words[left:p]
        )
    ):
        people.insert(0, shared)
    if len(people) != 2:
        return
    i, j = people
    if words[i] == words[j] or min(abs(i - p), abs(j - p)) > 16 or abs(n - p) > 16:
        return
    return i, j, n, t


def _features(words, left, p, right, args):
    i, j, n, t = args
    first = max(left, min(i, j, n, p))
    last = max(i, j, t, p)
    # Trim an introductory adjunct or an independent trailing sentence fragment.
    intro = words[left:first]
    end = words[last + 1 : right]
    begin = max(
        (k + 1 for k, w in enumerate(intro) if w in JOIN or w in {",", "—"}), default=0
    )
    # Keep a leading evidential adverb even when separated by a comma.
    adjunct = intro[:begin]
    intro = intro[begin:]
    if set(adjunct) & {
        "reportedly",
        "unverified",
        "allegedly",
        "supposedly",
        "rumor",
        "rumour",
        "unconfirmed",
        "maybe",
        "perhaps",
        "hypothetically",
        "possibly",
        "if",
        "unless",
    }:
        intro = adjunct + intro
    stop = next(
        (k for k, w in enumerate(end) if w in JOIN or w in {",", "—"}), len(end)
    )
    end = end[:stop]
    head = words[first:p]
    # The local sign belongs to the finite verb chain. Ignore a parenthetical.
    if head.count(",") >= 2:
        head = head[head.index(",") + 1 :]
        head = head[head.index(",") + 1 :]
    head = head[-6:]

    def mark(k):
        return (
            words[k - 1]
            if k > left and words[k - 1] in ("by", "to", "for", "from")
            else "_"
        )

    roles = {
        "1=" + mark(i),
        "2=" + mark(j),
        "sequence="
        + "".join(s for _, s in sorted([(i, "p"), (j, "p"), (n, "n"), (p, "v")])),
        "passive="
        + str(bool(set(head) & {"was", "were", "been", "being", "wasn't", "weren't"})),
        "paired=" + mark(i) + mark(j),
    }
    # Position matters. Negated confirmation and negated action can coexist.
    signs = set()
    for region, lexemes in [("prefix", intro), ("chain", head), ("suffix", end)]:
        for k, w in enumerate(lexemes):
            cue = "contraction" if w.endswith("n't") else w
            if cue == "not" and lexemes[k + 1 : k + 2] == ["only"]:
                continue
            if cue in {"never", "not", "contraction"}:
                signs.add(region + "=" + cue)
    if words[left] == "nor" or re.search(
        r"\b(?:never|at no (?:time|point)|under no circumstances) did$|\b(?:it is|it was) false that$",
        " ".join(intro),
    ):
        signs.add("chain=not")
    prefix = " ".join(intro + head)
    tail = " ".join(end)
    # Modal cues and negation of verification are distinct from local polarity.
    scope = set()
    if intro[-1:] == ["had"] and "," in words[last + 1 : right]:
        scope.add("conditional")
    suffix = " ".join(words[last + 1 : right])
    if re.search(
        r"\b(?:according to|so) (?:an? |the )?(?:rumou?r|unverified|hearsay|story|claim|allegation|they say)",
        suffix,
    ):
        scope.add("attributed")
    if re.search(
        r"\b(?:was|is|remains?|has been) (?:never |not )?(?:unconfirmed|disputed|unverified|unsubstantiated|in doubt)\b",
        suffix,
    ):
        scope.add("doubt")
    cues = {
        "conditional": r"\b(if|unless|would|could|might|may|possibly|perhaps|maybe|whether|suppose|assuming|imagine|assume|hypothetical\w*|possibility|conceivable|provided|scenario|speculated|theory|condition|conjecture|possible)\b",
        "intent": r"\b(plans?|plann(?:ed|ing)|proposals?|propos\w+|wishes|wish|hopes?|hoped|intent\w*|intend\w*|suggest\w+|draft|schedul\w+|goal|will|shall|should|must|going to|expected to|supposed to)\b",
        "attributed": r"\b(hearsay|heard|rumou?rs?|alleg\w+|say|said|they say|reportedly|reported|unverified|unconfirmed|unsubstantiated|story|whisper\w*|told|claim(?:ed|s)|supposedly|report says)\b",
        "doubt": r"\b(no (?:proof|evidence|confirmation|record|indication|assurance|reason to believe)|unknown|unclear|uncertain|denied|denies|doubt\w*|rejected|disputed|question\w*|untrue|unproven|uncorroborated|cannot|unable to|failed to|without proof|nobody|nothing|refused to)\b",
        "negated_check": r"(?:\bnot|\bnever|n't) (?:\w+ ){0,2}(?:confirm|verif|establish|prov|show that|record|certif|know|clear|true|certain|demonstrat|substantiate|authenticate|check|conclude)\w*\b",
    }
    for label, pattern in cues.items():
        if re.search(pattern, prefix + " " + tail):
            scope.add(label)
    if "?" in tail:
        scope.add("question")
    if set(words[left:right]) & {
        "allegedly",
        "reportedly",
        "supposedly",
        "purportedly",
    }:
        scope.add("attributed")
    if "false" in end:
        scope.add("doubt")
    if sum(w in QUOTES for w in words[:p]) % 2:
        scope.add("quote")
    # Bare active infinitives are unsafe except for emphatic did or negation.
    if (
        words[p] in PAST
        and not set(head + intro[-1:]) & {"did", "didn't"}
        and words[left] != "nor"
    ):
        scope.add("infinitive")
    return roles, signs, scope


def _fit(examples):
    columns = sorted(set.union(*(f for f, y in examples)) | {"bias"})
    x = np.array(
        [[1.0 if c == "bias" or c in f else 0.0 for c in columns] for f, y in examples]
    )
    y = np.array([1.0 if y else -1.0 for f, y in examples])
    weights = np.linalg.solve(x.T @ x + RIDGE * np.eye(len(columns)), x.T @ y)
    return dict(zip(columns, map(float, weights)))


def fit():
    rows = list(_training())
    roles, signs, scopes = [], [], []
    for text, a, neg, asserted in rows:
        _, words = _tokens(text)
        p = next(_predicates(words))
        args = _arguments(words, 0, p, len(words), None)
        if not args:
            raise ValueError("training grammar drift")
        r, s, c = _features(words, 0, p, len(words), args)
        roles.append((r, NAMES[words[args[0]]] == a))
        signs.append((s, neg))
        scopes.append((c, asserted))
    return {
        "rows": len(rows),
        "training_sha256": hashlib.sha256(
            json.dumps(rows, separators=(",", ":")).encode()
        ).hexdigest(),
        "role": _fit(roles),
        "sign": _fit(signs),
        "scope": _fit(scopes),
    }


def receipt(model):
    return {**model, "seed": SEED, "ridge": RIDGE}


def _score(head, features):
    return head["bias"] + sum(head.get(k, 0.0) for k in sorted(features))


def infer(model, text):
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("expected a nonempty source of at most 4096 characters")
    tokens, words = _tokens(text)
    out = []
    prev = None
    deferred = None
    for start, left, p, right, end in _windows(words):
        share = prev[1] if prev and prev[0] == start else None
        prev = None
        args = _arguments(words, left, p, right, share)
        if not args:
            out.append(
                {
                    "span": [tokens[left].start(), tokens[right - 1].end()],
                    "scope": "defer",
                    "frame": None,
                }
            )
            continue
        i, j, n, t = args
        roles, signs, scope = _features(words, left, p, right, args)
        actor, recipient = (i, j) if _score(model["role"], roles) > 0 else (j, i)
        frame = {
            "actor": NAMES[words[actor]],
            "recipient": NAMES[words[recipient]],
            "verb": VERBS[words[p]],
            "count": COUNTS[words[n]],
            "item": words[t],
            "negative": _score(model["sign"], signs) > 0,
        }
        unsafe = bool(scope & {"quote", "infinitive"}) or words[end : end + 1] == ["?"]
        # Reject uncertain counts and accidental name pairs around an unknown actor.
        if re.search(
            r"\b(?:more than|less than|fewer than|at least|at most|around|about|roughly|approximately|almost|up to|over|under|or|between \w+ and)$",
            " ".join(words[max(left, n - 3) : n]),
        ):
            unsafe = True
        if i > p and "by" not in words[p + 1 : right]:
            unsafe = True
        if deferred == start and words[left] in {"and", "then", "nor"}:
            # A single reported assertion can cover multiple coordinated events.
            unsafe = True
        asserted = not unsafe and _score(model["scope"], scope) > 0
        deferred = None if asserted else start
        if asserted and actor < p and actor == i:
            prev = (start, actor)
        a = min(i, j, n, p)
        if words[left] == "nor" or ("chain=not" in signs and "not" not in words[a:p]):
            a = min(a, left)
        b = max(i, j, t, p)
        out.append(
            {
                "span": [tokens[a].start(), tokens[b].end()],
                "scope": "asserted" if asserted else "defer",
                "frame": frame,
            }
        )
    return out
