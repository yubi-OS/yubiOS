"""Opt-in counts by event. A reading is conditional on one total per event key.

Each simple past or present transitive predicate denotes an independent
measurement. Opaque verbs are matched literally. No temporal, causal,
synonym or conservation inference between their totals is assumed.
"""

import re

from q53_model import LABELS
from q54_constraints import NOUN, NUM, constraints, interval

EVENT = rf"(?:the )?(?P<subject>{NOUN}) (?P<verb>[a-z]+) {NUM} (?P<object>{NOUN})"
PASSIVE = rf"{NUM} (?P<object>{NOUN}) (?:were|was|are|is) (?P<verb>[a-z]+) by (?:the )?(?P<subject>{NOUN})"
IRREGULAR = {
    "ate",
    "bought",
    "brought",
    "built",
    "chose",
    "cut",
    "drew",
    "drove",
    "fed",
    "found",
    "gave",
    "got",
    "grew",
    "had",
    "held",
    "kept",
    "led",
    "left",
    "lent",
    "lost",
    "made",
    "met",
    "paid",
    "put",
    "read",
    "ran",
    "saw",
    "sent",
    "set",
    "shipped",
    "sold",
    "spent",
    "split",
    "took",
    "taught",
    "threw",
    "won",
    "wrote",
}
EXCLUDE = {
    "is",
    "was",
    "does",
    "and",
    "or",
    "if",
    "not",
    "no",
    "didn't",
    "never",
    "estimates",
    "estimated",
    "expects",
    "expected",
    "plans",
    "planned",
    "wants",
    "wanted",
    "hopes",
    "hoped",
}


def event(s):
    # An inclusive suffix can be attached to an explicit range only.
    s = re.sub(r"\b(no less|not less) than\b", "at least", s)
    s = re.sub(r"\b(no greater|not greater) than\b", "at most", s)
    s = re.sub(r"\b(?:up to|a maximum of)\b", "at most", s)
    s = re.sub(r"\ba minimum of\b", "at least", s)
    suffix = re.search(r",? (?:inclusive|in total|altogether|in all)$", s)
    if suffix:
        if "inclusive" in suffix[0] and not re.search(r"\b(between|from)\b", s):
            return None
        s = s[: suffix.start()]
    for pattern in (EVENT, PASSIVE):
        m = re.fullmatch(pattern, s)
        if not m:
            continue
        verb = m["verb"]
        if verb in EXCLUDE or not (verb.endswith(("ed", "s")) or verb in IRREGULAR):
            return None
        val = interval(m)
        if val is None:
            return None
        return ((m["subject"], verb, m["object"]), *val)
    return None


def events(t):
    clauses = re.split(
        r"[.;] |,? (?:but|while|whereas) ",
        " ".join(t.casefold().split()).removesuffix("."),
    )
    out = []
    for clause in clauses:
        atom = event(clause)
        if atom is None:
            # Avoid splitting the "and" inside a closed interval.
            cuts = []
            for m in re.finditer(r",? and ", clause):
                a, b = event(clause[: m.start()]), event(clause[m.end() :])
                if a and b:
                    cuts.append((a, b))
            if len(cuts) != 1:
                return None
            out.extend(cuts[0])
        else:
            out.append(atom)
    return out


def scoped(p, h):
    if max(len(p), len(h)) > 4096:
        return None
    facts, query = events(p), events(h)
    if not facts or not query or len(query) != 1:
        return constraints(p, h)
    target, u, v = query[0]
    if v is not None and u > v:
        return None
    bounds = {}
    for k, a, b in facts:
        lo, hi = bounds.get(k, (0, None))
        lo = max(a, lo)
        hi = b if hi is None else hi if b is None else min(hi, b)
        if hi is not None and hi < lo:
            return None
        bounds[k] = (lo, hi)
    lo, hi = bounds.get(target, (0, None))
    # Search endpoints of every constant-truth region for the target count.
    witnesses = {}
    for n in sorted({lo, u, *([v + 1] if v is not None else [])}):
        if n >= lo and (hi is None or n <= hi):
            verdict = n >= u and (v is None or n <= v)
            witnesses.setdefault("true" if verdict else "false", n)
    answer = 2 if len(witnesses) == 2 else int("false" in witnesses)
    return {
        "prediction": LABELS[answer],
        "premises": facts,
        "trace": {
            "event": target,
            "intersection": [lo, hi],
            "query": [u, v],
            "witnesses": witnesses,
        },
        "verified": False,
    }
