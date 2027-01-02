"""Experimental Q66b source channel. No query, vector or comparison label.

Use explicit grammatical slots for bindings. A small supervised clock linker
decides whether a timestamp belongs to a transfer, an item or its warrant.
A copied name or predicate never establishes identity or verifies an event.
"""

import re
from functools import lru_cache

import numpy as np
import q66_revision as rev
import q66_source as src

# A bounded lexicon, including corrections to the original regular inflector.
# Keep the Q66 code, prior surfaces and passive vocabulary unchanged on disk.
EXTRA = {
    "transmit": "transmitted",
    "supply": "supplied",
    "remit": "remitted",
    "relay": "relayed",
    "route": "routed",
    "redirect": "redirected",
    "cede": "ceded",
    "bequeath": "bequeathed",
    "surrender": "surrendered",
    "furnish": "furnished",
    "deed": "deeded",
    "gift": "gifted",
    "pass along": "passed along",
    "hand out": "handed out",
    "hand back": "handed back",
    "hand off": "handed off",
    "release": "released",
    "divert": "diverted",
    "delegate": "delegated",
    "assign": "assigned",
    "disburse": "disbursed",
    "reimburse": "reimbursed",
    "reissue": "reissued",
    "redistribute": "redistributed",
    "resend": "resent",
    "allot": "allotted",
    "dispense": "dispensed",
    "loan": "loaned",
    "resell": "resold",
    "fax": "faxed",
    "email": "emailed",
    "text": "texted",
    "entrust": "entrusted",
    "exhibit": "exhibited",
    "display": "displayed",
    "expose": "exposed",
    "transport": "transported",
    "ferry": "ferried",
    "bring": "brought",
    "send back": "sent back",
    "send on": "sent on",
    "carry over": "carried over",
}
PARTS = {**src.PARTS, **EXTRA, "receive": "received", "enclose": "enclosed"}
PAST = (
    {p: v for v, p in PARTS.items()}
    | {p: v for v, p in src.PAST.items()}
    | {
        "wrote": "write",
        "got": "receive",
    }
)
VERBS = (
    "(?:"
    + "|".join(
        map(re.escape, sorted(set(PAST) | set(PARTS), key=lambda s: (-len(s), s)))
    )
    + ")"
)
NUM = src.NUM + [
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
]
NAME = r"(?:" + src.NAME + r"|you|me|us|we)"


def blank(m):
    return " " * len(m[0])


def _rule(pattern):
    """Compile the same grammatical slots for every admitted inflection."""
    return re.compile(
        r"(?<![\w'-])"
        + pattern.replace(src.NAME, NAME)
        .replace(src.VERB, VERBS)
        .replace("|twelve)", "|" + "|".join(NUM[12:]) + ")")
        .replace(r"\d+", r"\d{1,9}")
        .replace("were|had been", "were|wasn't|weren't|had been")
        .replace("was|had been", "was|wasn't|had been")
        .replace("actually|", "actually|themselves|")
        + r"(?![\w'-])"
    )


RULES = [_rule(p) for p in src.PATTERNS[3:]] + [
    _rule(
        src.QTY
        + r" +(?:was|were) +(?P<aux>(?:not +)?)(?P<v>received) +by +(?P<b>"
        + src.NAME
        + r") +from +(?P<a>"
        + src.NAME
        + r")"
    )
]
NOUNS = src.NOMINAL | {
    "passing on": "pass on",
    "handing over": "hand over",
    "sending": "send",
    "lending": "lend",
    "mailing": "mail",
    "showing": "show",
    "presentation": "present",
    "remittance": "remit",
    "assignment": "assign",
    "disbursement": "disburse",
    "consignment": "consign",
    "submission": "submit",
    "return": "return",
}
NOUN = _rule(
    r"(?P<noun>"
    + "|".join(NOUNS)
    + r") +of +"
    + src.QTY
    + r" +(?:from|by) +(?P<a>"
    + src.NAME
    + r")"
    + src.TO
    + r" +(?P<aux>(?:(?:did|not|didn't|never|has|had|been|was|wasn't|actually|finally) +)*)"
    + r"(?P<done>occurred|occur|taken place|took place|take place|happened|happen|completed|made|executed)"
)
# A warrant requires a complement. In "did not show Pat two maps" the
# verb is the occurrence itself, even when the report contains a date.
WARRANT = re.compile(
    r"\b(?:confirm(?:ed|s)?|verif(?:ies|y|ied)|establish(?:ed|es)?|prov(?:ed|es|e)|"
    r"show(?:ed|s|n)?|document(?:ed|s)?|demonstrat(?:e|ed|es)) +that\b",
    re.IGNORECASE,
)
NEG = re.compile(r"\b(?:never|no|not|none|neither|nothing|\w+n['’]t)\b", re.IGNORECASE)
SCOPE = re.compile(
    r"\b(?:alleg\w*|purport\w*|hearsay|wrote that|assert\w*|insist\w*|"
    r"want\w*|wish\w*|promise\w*|perhaps|question\w*|suggest\w*|understand\w*|"
    r"seem\w*|appear\w*|imagine\w*|think\w*|thought|uncorroborated|"
    r"misleading|mistakenly|falsely|notwithstanding|whether|assuming|or|"
    r"according to|not yet|not until|not on|not to|not necessarily|not even|"
    r"not actually|cannot|fails? to|unable|yet to|pretend\w*|is it true|"
    r"insufficient evidence|no longer|disputed|retracted|unproven|not the case)\b",
    re.IGNORECASE,
)
QUESTION = re.compile(
    r"^\s*(?:did|does|do|was|were|has|had|have|is|are)\s", re.IGNORECASE
)
CONNECTOR = re.compile(
    r"\b(?:and then|and|but|whereas|while|although|however|then|yet)\b", re.IGNORECASE
)
PARTIAL = re.compile(
    r"\b(?:morning|afternoon|evening|night|noon|midnight|dawn|dusk|am|pm|\d{1,2}:\d\d)\b",
    re.IGNORECASE,
)
INTERVAL = re.compile(
    r"\b(?:before|after|by|since|during|until|around|about|between|through|as of|prior to|from)\s*$",
    re.IGNORECASE,
)
POSSIBLE = re.compile(
    r"\b(?:"
    + VERBS
    + "|"
    + "|".join(NOUNS)
    + r"|received?|came|arrived|enclosed?|sending)\b",
    re.IGNORECASE,
)
BAD_NAME = {
    "The",
    "A",
    "An",
    "On",
    "At",
    "By",
    "If",
    "To",
    "In",
    "They",
    "She",
    "He",
    "It",
    "Her",
    "His",
    "Their",
    "Them",
    "Him",
    "Its",
    "This",
    "That",
    "Those",
    "These",
    "We",
    "Have",
    "Had",
    "There",
    "Yesterday",
    "Today",
    "Tomorrow",
    "Who",
}
ID = re.compile(
    r"\b(?:ref(?:erence)?|record|entry|document|file|case|id|receipt|invoice|ticket|order|serial|report|number|lot) +(?:no +|id +|#)?\d+\b",
    re.IGNORECASE,
)
QUOTE = re.compile(r"""["“”]|\s['‘]|['’](?:\s|[.!?]|$)""")
NAME_REF = re.compile(
    r"\b(" + src.NAME + r") +\((?:(?:aka|also known as) +)?(" + src.NAME + r")\)"
)
# Contrasts written before the new panels. One timestamp per example.
_CLOCK_TRAIN = (
    ("On @, Kai sent two maps to Arun", True),
    ("Kai sent two maps to Arun on @", True),
    ("Kai sent two maps to Arun @", True),
    ("Kai @ sent two maps to Arun", True),
    ("The audit confirmed that on @ Kai sent two maps to Arun", True),
    ("Two maps were sent on @ to Arun by Kai", True),
    ("The transfer occurred on @", True),
    ("Kai sent maps dated @ to Arun", False),
    ("Kai sent maps bearing the date @ to Arun", False),
    ("Kai sent a letter of @ to Arun", False),
    ("Kai sent paperwork issued on @ to Arun", False),
    ("The audit on @ showed that Kai sent maps to Arun", False),
    ("On @ the audit verified that Kai sent maps to Arun", False),
    ("Kai sent two maps to Arun, confirmed on @", False),
)


def _features(before, after, stamp):
    """Order, lexical attachment, complement boundary and preposition."""
    left = before.lower().strip()
    return [
        1,
        int(
            bool(
                re.search(
                    r"\b(?:dated|bearing the date|of|issued|written|prepared|printed|posted|labelled|marked|signed|published|created|confirmed|verified|reported|recorded|logged|filed|documented|reviewed|stamped|as at)$",
                    left,
                )
            )
        ),
        int(bool(WARRANT.search(after))),
        int(not left),
        int(stamp.lower().startswith("on ")),
    ]


@lru_cache(maxsize=1)
def clock_weights():
    """Ridge on fixed development contrasts, targets -1/+1, decision at 0."""
    x, y = [], []
    for sentence, target in _CLOCK_TRAIN:
        stamp = re.search(r"(?:on +)?@", sentence, re.IGNORECASE)
        x.append(
            _features(sentence[: stamp.start()], sentence[stamp.end() :], stamp[0])
        )
        y.append(1 if target else -1)
    x = np.array(x, float)
    return tuple(
        map(float, np.linalg.solve(x.T @ x + 0.1 * np.eye(x.shape[1]), x.T @ y))
    )


def _clocks(piece, anchor, off):
    links = []
    for m in src.TIME.finditer(piece):
        before = piece[: m.start()]
        score = float(
            np.dot(clock_weights(), _features(before, piece[m.end() :], m[0]))
        )
        try:
            day = src.resolve(m[1], anchor)
        except OverflowError:
            day = src.UNKNOWN
        role = (
            "other"
            if score <= 0
            else "interval"
            if INTERVAL.search(before)
            else "event"
        )
        links.append(
            {
                "role": role,
                "span": [off + m.start(), off + m.end()],
                "day": day,
                "score": round(score, 7),
            }
        )
    return links


def _mask(piece):
    body = src.TIME.sub(blank, piece)
    # Remove the remaining modifier preposition while retaining source offsets.
    body = re.sub(
        r"\b(?:dated|of|issued|written|bearing the date|stamped|printed)(?= {6,})",
        blank,
        body,
        flags=re.IGNORECASE,
    )
    body = ID.sub(blank, body)
    return re.sub(r", *the [a-z ]{1,35},", blank, body)


def _unsafe(piece):
    # A dated report introducing a warrant and a quantified paper
    # shipment are noun uses. Leave reporting predicates untouched.
    piece = re.sub(
        r"\breports?(?= +(?:shows?|showed|confirmed|verified|documented) +that\b)",
        blank,
        piece,
        flags=re.IGNORECASE,
    )
    piece = re.sub(
        r"\b(?:\d+|" + "|".join(NUM) + r") +(?:reports?|drafts?|plans?)\b",
        blank,
        piece,
        flags=re.IGNORECASE,
    )
    # Capitalized May/Will can be names. Exempt only grammatical name
    # positions, never a modal followed by an infinitive.
    piece = re.sub(
        r"\b(?:Will|May)(?= +(?:did|had|has|was|"
        + "|".join(map(re.escape, sorted(PAST)))
        + r")\b)|(?<=\()(?:May|Will)(?=\))|(?<=to )(?:May|Will)\b|(?<=by )(?:May|Will)\b",
        blank,
        piece,
    )
    return any(r.search(piece) for r in (src.UNSAFE, rev.BLOCK, SCOPE))


def _person(word, author, recipient, aliases):
    word = {
        "I": author,
        "me": author,
        "you": recipient,
        "You": recipient,
        "We": "we",
        "us": "we",
    }.get(word, word)
    return aliases.get(word, word) if word not in BAD_NAME else None


def _match(piece, off, author, recipient, aliases, previous):
    """Return one bound occurrence, with pointers to its explicit evidence."""
    prefix = ""
    if previous and re.match(
        r"^\s*(?:did(?:n't)? |had |has |never |" + VERBS + r"\b)", piece
    ):
        # Auxiliary or verb coordination. Inherit only an overt active actor.
        prefix = "Subject "
    shared_verb = (
        previous
        and not previous["frame"]["negative"]
        and re.match(r"^\s*" + src.QTY + r" +to\b", piece)
    )
    if shared_verb:
        prefix = "Subject did " + previous["frame"]["verb"] + " "
    body = prefix + piece
    start = off - len(prefix)
    matches = [
        (m, i) for i, rule in enumerate([*RULES, NOUN]) for m in rule.finditer(body)
    ]
    if not matches:
        return
    m, i = min(matches, key=lambda x: (x[0].start(), -len(x[0][0])))
    if (
        NEG.search(body[: m.start()])
        or NEG.search(body[m.end() :])
        or re.search(r"\b(?:to|should|did)\s*$", body[: m.start()], re.IGNORECASE)
    ):
        return
    if any(other.start() >= m.end() for other, _ in matches):
        return
    if re.search(
        r"\b(?:no|neither|an?|the|at least|at most|approximately|only|about|under|over|fewer than|more than)\s*$",
        body[: m.start()],
        re.IGNORECASE,
    ) and i != len(RULES):
        return
    nominal = i == len(RULES)
    neg = bool(NEG.search(m[0]))
    if nominal:
        verb = NOUNS[m["noun"]]
        if m["done"] in ("occur", "happen", "take place") and "did" not in m["aux"]:
            return
    else:
        v = m["v"]
        if i < 6 and v in ("receive", "received", "get", "got"):
            return
        verb = PAST.get(v)
        if not verb and "did" in m["aux"]:
            verb = v
        if not verb:
            return
    a = _person(m["a"], author, recipient, aliases)
    b = _person(m["b"], author, recipient, aliases)

    def span(key):
        return [start + m.start(key), start + m.end(key)]

    links = {
        "actor": span("a"),
        "recipient": span("b"),
        "verb": span("noun" if nominal else "v"),
        "count": span("n"),
        "item": span("obj"),
    }
    inherited = prefix and m.start() == 0
    if inherited:
        a, links["actor"] = previous["frame"]["actor"], previous["links"]["actor"]
    if inherited and shared_verb:
        links["verb"] = previous["links"]["verb"]
    if not a or not b or a == b:
        return
    n = m["n"]
    f = {
        "actor": a,
        "recipient": b,
        "verb": verb,
        "negative": neg,
        "item": m["obj"],
        "count": int(n) if n.isdigit() else NUM.index(n),
    }
    return f, [max(off, start + m.start()), start + m.end()], links, i in (0, 1)


def _clauses(text):
    for m in re.finditer(r"[^.!?;]+[.!?;]?", text):
        sentence = m[0]
        block = bool(
            "?" in sentence or QUESTION.search(sentence) or QUOTE.search(sentence)
        )
        inherited = False
        pos, conjunction = 0, ""
        for boundary in [*CONNECTOR.finditer(sentence), None]:
            end = boundary.start() if boundary else len(sentence)
            clause = sentence[pos:end]
            mask = _mask(clause)
            uncertain = bool(
                _unsafe(mask)
                or (
                    WARRANT.search(mask)
                    and NEG.search(mask[: WARRANT.search(mask).start()])
                )
            )
            shared = conjunction in ("and", "and then", "then")
            inherited = uncertain or (shared and inherited)
            if clause.strip():
                yield m.start() + pos, clause, mask, shared, block or inherited
            if boundary:
                pos, conjunction = boundary.end(), boundary[0].lower()


def extract(text, *, anchor=None, author=None, recipient=None):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty report")
    if anchor is not None:
        src.date.fromisoformat(anchor)
    events, withheld = [], []
    aliases = {}
    previous = lead = None
    for off, piece, mask, shared, blocked in _clauses(text):
        parent = previous if shared else None
        if not shared:
            lead = None
        previous = None
        if not POSSIBLE.search(piece) and not re.search(src.QTY + src.TO, piece):
            continue
        context = [off, off + len(piece)]

        def hold(reason, context=context):
            withheld.append({"span": context, "reason": reason})

        if blocked:
            hold("scope")
            continue
        for ref in NAME_REF.finditer(mask):
            key = ref[2]
            aliases[key] = ref[1] if aliases.get(key, ref[1]) == ref[1] else None
        mask = NAME_REF.sub(lambda m: m[1] + " " * (len(m[0]) - len(m[1])), mask)
        clocks = _clocks(piece, anchor, off)
        if any(c["role"] == "interval" for c in clocks):
            hold("interval")
            continue
        local = [c for c in clocks if c["role"] == "event"]
        if shared and not local and lead:
            local = [lead]
            clocks = [*clocks, lead]
        days = {c["day"] for c in local}
        if len(days) > 1:
            hold("competing days")
            continue
        warrant = WARRANT.search(mask)
        if warrant:
            mask = " " * warrant.end() + mask[warrant.end() :]
        result = _match(mask, off, author, recipient, aliases, parent)
        if result:
            f, span, links, active = result
            f["day"] = next(iter(days), None)
        elif (
            author
            and not NEG.search(mask)
            and not warrant
            and not re.search(r"\b(?:by +[A-Z]|Have|Had|Will|Please|If)\b", mask)
        ):
            # Narrow correspondence fallback. Never infer a speaker from a name.
            item = next(
                rev.correspondence(
                    piece, anchor, author, recipient, "telegram" in text[:200].lower()
                ),
                None,
            )
            if not item:
                hold("unbound correspondence")
                continue
            f, (a, b) = item
            span = [off + a, off + b]
            if clocks:
                f["day"] = next(iter(days), None)
            links, active = {"verb": span}, False
        else:
            hold("unbound occurrence")
            continue
        if f["negative"] and (
            PARTIAL.search(piece)
            or (lead and lead in local and PARTIAL.search(text[slice(*lead["span"])]))
        ):
            hold("partial denial")
            continue
        if local and local[0]["span"][1] <= span[0] and not shared:
            lead = local[0]
        event = {
            "frame": f,
            "span": span,
            "context": context,
            "owner": author,
            "status": "asserted",
            "verified": False,
            "links": links,
            "clocks": clocks,
        }
        events.append(event)
        if active:
            previous = event
    evidence = [e["frame"] for e in events]
    for e in events:
        if src.verdict(evidence, e["frame"]) == "conflict":
            e["status"] = "conflict"
    return {
        "events": events,
        "verified": False,
        "withheld": withheld,
        "deferred": bool(withheld and not events),
    }


def encode(frame):
    """Return passive language with an explicit unresolved-day marker."""
    if frame["verb"] not in EXTRA:
        return rev.encode(frame)
    # Reuse the passive syntax, substituting the corrected participle.
    return src.render({**frame, "verb": "send"}).replace(
        " sent to ", " " + PARTS[frame["verb"]] + " to ", 1
    )


def decode(text):
    """Only the delivered text is available to this receiver."""
    for v, p in EXTRA.items():
        marker = f" {p} to "
        if marker in text:
            f = src.parse_return(text.replace(marker, " sent to ", 1))
            f["verb"] = v
            if encode(f) != text:
                raise ValueError("noncanonical rendering")
            return f
    return rev.decode(text)
