"""Application guard for the research interpreters, after the frozen audits.

One event per (subject, verb, count noun). Order-only observations may use
the order graph. Never change the key type when an unrelated clause appears.
"""

import re

from q54_constraints import clauses, constraints
from q54_scope import events, scoped


def normalize(t):
    t = " ".join(t.casefold().split())
    return re.sub(
        r"(^|[.;] | by | and | but | while | whereas )(?:a|an) ", r"\1the ", t
    )


def strict(p, h):
    if max(len(p), len(h)) > 4096:
        return None
    p, h = normalize(p), normalize(h)
    facts, query = events(p), events(h)
    if facts and query:
        keys = {k[2] for k, _, _ in [*facts, *query]}
        for word in sorted(keys):
            if word + "s" in keys and not word.endswith("s"):
                pattern = rf"(\d+ ){re.escape(word)}s\b"
                p, h = (re.sub(pattern, rf"\g<1>{word}", t) for t in (p, h))
        return scoped(p, h)
    a, b = clauses(p), clauses(h)
    if not a or not b or any(r[0] != "order" for r in [*a, *b]):
        return None
    return constraints(p, h)
