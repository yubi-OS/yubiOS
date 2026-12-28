"""Single asserted transfer in a limited syntax, with exact source replay.

The experimental lexicon is explicit. An extracted assertion is neither proof
of its truth nor permission to apply an occurrence limit. Never feed the frames
alone into an event ledger that needs time, site or recorded provenance.
"""

import re
from dataclasses import dataclass
from hashlib import sha256

# This lexicon is known to the source parser, outside the Q55 model.
VERBS = {
    "allot": "allotted",
    "assign": "assigned",
    "award": "awarded",
    "carry": "carried",
    "deliver": "delivered",
    "dispatch": "dispatched",
    "donate": "donated",
    "forward": "forwarded",
    "grant": "granted",
    "hand": "handed",
    "issue": "issued",
    "offer": "offered",
    "pass": "passed",
    "return": "returned",
    "ship": "shipped",
    "supply": "supplied",
    "transfer": "transferred",
    "transport": "transported",
}
ROOT = {past: base for base, past in VERBS.items()}
NUMBERS = dict(
    zip(
        [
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
        ],
        range(2, 13),
        strict=True,
    )
)
SUBJECT = r"(?P<a>[A-Z][a-z]+|he|she|they)"
OBJECT = r"(?P<b>[A-Z][a-z]+|him|her|them)"
COUNT = r"[Ee]xactly (?P<n>[a-z]+|[1-9][0-9]?) (?P<item>[a-z]+s)"
TRANSFER = r"(?P<did>did not )?(?P<v>[a-z]+)"
PAST = r"(?P<v>[a-z]+)"
BY = r"by (?P<a>[A-Z][a-z]+|him|her|them)"
RULES = (
    rf"{SUBJECT} {TRANSFER} {COUNT} to {OBJECT}",
    rf"{SUBJECT} {TRANSFER} {OBJECT} {COUNT}",
    rf"{COUNT} were {PAST} to {OBJECT} {BY}",
    rf"{COUNT} were {PAST} {BY} to {OBJECT}",
    rf"(?P<b>[A-Z][a-z]+|he|she|they) was (?P<aux>not )?{PAST} {COUNT} {BY}",
    rf"[Ii]t was {OBJECT} to whom {SUBJECT} {TRANSFER} {COUNT}",
)
# Only explicitly neutral context may be set aside. Never take the last
# sentence of a general passage as though earlier assertions did not exist.
BACKGROUND = re.compile(
    r"(?P<person>[A-Z][a-z]+) (?:was on duty|(?:ran|chaired|managed) the [a-z]+)"
)
MACHINE = re.compile(
    r"The (?:printer|terminal|scanner) (?:did not work|was not online)"
)
TIME = re.compile(r"(?:After|At|Before|During) (?:the )?[a-z]+, ")
PRONOUN = {"he", "she", "they", "him", "her", "them"}
RESERVED = PRONOUN | {
    "it",
    "we",
    "i",
    "you",
    "us",
    "me",
    "someone",
    "nobody",
    "everybody",
    "who",
    "this",
    "that",
    "the",
    "a",
    "an",
}
DENIAL = re.compile(r"[Ii]t is not the case that ")


@dataclass(frozen=True)
class Reading:
    source_id: str
    frame: dict
    span: tuple[int, int]
    antecedent: tuple[int, int] | None
    mention_order: tuple[str, str]


def _resolve(token, person):
    if token.lower() in PRONOUN:
        return person
    if token.lower() in RESERVED:
        return None
    return token


def read(text):
    """Return the claimed frame and zero-based, half-open character offsets."""
    if not isinstance(text, str) or not text.endswith(".") or len(text) > 320:
        return None
    sentences = text[:-1].split(". ")
    person = antecedent = None
    if len(sentences) == 2:
        ref = BACKGROUND.fullmatch(sentences[0])
        if ref:
            person = ref["person"]
            if person.lower() in RESERVED:
                return None
            antecedent = ref.span("person")
        elif not MACHINE.fullmatch(sentences[0]):
            return None
    elif len(sentences) != 1:
        return None
    body = sentences[-1]
    start = len(text) - len(body) - 1
    prefix = TIME.match(body)
    if prefix:
        body = body[prefix.end() :]
    outer = DENIAL.match(body)
    if outer:
        body = body[outer.end() :]
    body = body.replace("didn't ", "did not ").replace("wasn't ", "was not ")
    for pattern in RULES:
        match = re.fullmatch(pattern, body)
        if not match:
            continue
        d = match.groupdict()
        verbal = d.get("did") or d.get("aux")
        if outer and verbal:
            return None
        verb = d["v"] if d.get("did") else ROOT.get(d["v"])
        n = int(d["n"]) if d["n"].isdigit() else NUMBERS.get(d["n"])
        pronouns = sum(d[k].lower() in PRONOUN for k in ("a", "b"))
        if pronouns != int(person is not None):
            return None
        a, b = (_resolve(d[k], person) for k in ("a", "b"))
        if not (a and b and a != b and verb in VERBS and n and n > 1):
            return None
        frame = {
            "actor": a,
            "recipient": b,
            "verb": verb,
            "count": n,
            "item": d["item"],
            "negative": bool(outer or verbal),
        }
        order = (a, b) if match.start("a") < match.start("b") else (b, a)
        return Reading(
            sha256(text.encode()).hexdigest(),
            frame,
            (start, len(text)),
            antecedent,
            order,
        )
    return None


def verify(text, reading):
    """Check the exact assertion and offsets against the caller's supplied text."""
    if not isinstance(reading, Reading) or type(reading.frame) is not dict:
        return False
    fresh = read(text)
    return (
        fresh is not None
        and fresh == reading
        and all(type(fresh.frame[k]) is type(v) for k, v in reading.frame.items())
    )
