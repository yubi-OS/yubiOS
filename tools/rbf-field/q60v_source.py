"""Strict source control for Q60 mixed registers, independent of the renderer.

Each clock identifies an attributed assertion. A proposed action contributes
no transfer fact. An unsupported clause invalidates the entire report.
"""

import re

from q55_frames import ITEMS, NUMBERS, PEOPLE

PAST = {
    "sent": "send",
    "lent": "lend",
    "sold": "sell",
    "gave": "give",
    "mailed": "mail",
    "showed": "show",
}
PARTICIPLE = {
    "sent": "send",
    "lent": "lend",
    "sold": "sell",
    "given": "give",
    "mailed": "mail",
    "shown": "show",
}
COUNTS = {str(n): n for n in NUMBERS}
ACTIVE = re.compile(
    r"([A-Z][a-z]+) (did not )?([a-z]+) ([0-9]+) ([a-z]+) to ([A-Z][a-z]+)"
)
PASSIVE = re.compile(
    r"([0-9]+) ([a-z]+) were (not )?([a-z]+) to ([A-Z][a-z]+) by ([A-Z][a-z]+)"
)
PROPOSAL = re.compile(r"(not )?to ([a-z]+) the same ([a-z]+)")


def _fact(body):
    if m := ACTIVE.fullmatch(body):
        a, neg, word, n, item, b = m.groups()
        verb = word if neg else PAST.get(word)
    elif m := PASSIVE.fullmatch(body):
        n, item, neg, word, b, a = m.groups()
        verb = PARTICIPLE.get(word)
    else:
        return None
    if (
        a == b
        or a not in PEOPLE
        or b not in PEOPLE
        or verb not in PAST.values()
        or n not in COUNTS
        or item not in ITEMS
    ):
        return None
    return {
        "actor": a,
        "recipient": b,
        "verb": verb,
        "count": COUNTS[n],
        "item": item,
        "negative": bool(neg),
    }


def _parse(text):
    if (
        not isinstance(text, str)
        or len(text) > 256
        or not text.startswith("The ")
        or not text.endswith(".")
    ):
        return None
    clauses = text[4:-1].split(", while the ")
    facts, sentences, proposal = {}, {}, None
    for clause in clauses:
        core, has_plan, tail = clause.partition(", despite a proposal ")
        clock, sep, body = core.partition(" register records that ")
        if not sep or clock not in ("morning", "evening") or clock in facts:
            return None
        fact = _fact(body)
        if fact is None:
            return None
        if has_plan:
            p = PROPOSAL.fullmatch(tail)
            if (
                len(clauses) != 1
                or clock != "morning"
                or not p
                or p[2] not in PAST.values()
                or p[2] == fact["verb"]
                or p[3] != fact["item"]
            ):
                return None
            proposal = {"verb": p[2], "negative": bool(p[1])}
        facts[clock] = fact
        sentences[clock] = f"The {core}."
    return facts, sentences, proposal


def read(text):
    """Return the six asserted fields per clock, or None on unsupported input."""
    result = _parse(text)
    return result[0] if result else None


def split(text):
    """Restore each standalone assertion, keeping its original wording."""
    result = _parse(text)
    return result[1] if result else None


def plan(text):
    """Return only proposal predicate and sign, if present in a valid report."""
    result = _parse(text)
    return result[2] if result else None
