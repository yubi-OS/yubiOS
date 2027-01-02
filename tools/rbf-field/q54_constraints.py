"""A partial, explicit English fragment. Return None when no safe parse is available.

Assumptions: one snapshot, repeated single nouns denote the same objects,
counts refer to a fixed inventory, named events occur once, order is strict.
The verdict is relative to this reading, never an assertion of source truth.
"""

import re
from collections import defaultdict, deque

from q53_model import LABELS

QUAL = r"(?:at least|at most|more than|fewer than|less than|no more than|no fewer than|no less than|not more than|not fewer than|over|under|exactly|only|precisely|a total of|between|from)"
NUM = rf"(?:(?P<qual>{QUAL}) )?(?P<low>[0-9]+)(?: (?:to|and) (?P<high>[0-9]+))?"
NOUN = r"[a-z][a-z'-]*"
ITEM = rf"(?:the )?({NOUN})"
HOLD = r"(?:holds?|held|contains?|contained|has|have|had|carries|carried|stores?|stored|includes?|included|houses?|housed|owns?|owned|keeps?|kept|counts?|counted|lists?|listed)"
LINK = r"(?:is|was|stands|stood|sits|sat|lies|lay|stays|remains|appears|appeared|is placed|was placed|is located|was located|is positioned|is situated)"
ACT = r"(?:happens?|happened|occurs?|occurred|comes?|came|goes|went|starts?|started|begins?|began|takes? place|took place|is scheduled|was scheduled|finishe[sd]|ends?|ended|arrives?|arrived|is|was|runs?|ran)"
DIR = r"(?:north|south|east|west|(?:the )?left|(?:the )?right)"
REVERSE = {"after", "later than", "follows", "followed", "right", "east", "north"}
AXIS = {
    "east": "longitude",
    "west": "longitude",
    "left": "horizontal",
    "right": "horizontal",
    "north": "latitude",
    "south": "latitude",
}


def interval(m):
    q = m["qual"]
    n = int(m["low"])
    if m["high"] is not None:
        if q not in ("between", "from"):
            return None
        return n, int(m["high"])
    if q in ("between", "from"):
        return None
    if q in ("more than", "over"):
        return n + 1, None
    if q in ("at least", "no fewer than", "no less than", "not fewer than"):
        return n, None
    if q in ("fewer than", "less than", "under"):
        return 0, n - 1
    if q in ("at most", "no more than", "not more than"):
        return 0, n
    return n, n


def parse(text):
    """Consume a whole atomic clause. There is no substring extraction."""
    item = rf"(?P<item>{NOUN})"
    owner = rf"(?:the |a |an )?(?P<owner>{NOUN})"
    loc = rf"(?:in|on|at|inside) {owner}"
    for pattern in [
        rf"{owner} {HOLD} {NUM} {item}",
        rf"(?:there (?:are|is|were|was) )?{NUM} {item} (?:(?:are|is|were|was|sit|stand|remain|lie|are kept|were kept|are stored) )?{loc}",
        rf"{loc},? (?:there )?(?:are|is|were|was) {NUM} {item}",
        rf"there (?:are|is|were|was) {NUM} {item}",
        rf"(?:the )?(?:number|count) of {item} {loc} (?:is|was) {NUM}",
    ]:
        m = re.fullmatch(pattern, text)
        if m:
            val = interval(m)
            if val is None:
                return None
            return (
                "count",
                (m.groupdict().get("owner"), m["item"].removesuffix("s")),
                *val,
            )
    for pattern in [
        rf"{ITEM} (?:{LINK} )?(?:directly |somewhere |due )?(?:to )?({DIR}) of {ITEM}",
        rf"{ITEM} (?:{ACT} )?(?:strictly |sometime )?(before|after|earlier than|later than|precedes|preceded|follows|followed) {ITEM}",
    ]:
        m = re.fullmatch(pattern, text)
        if m:
            a, d, b = m.groups()
            d = d.removeprefix("the ")
            if d in REVERSE:
                a, b = b, a
            return ("order", AXIS.get(d, "sequence"), a, b)
    return None


def clauses(text):
    t = " ".join(text.lower().split()).removesuffix(".")
    out = []
    for part in re.split(r"[.;] |,? (?:but|while|whereas) ", t):
        v = parse(part)
        if v is not None:
            out.append(v)
        else:
            # Split joined facts only if both sides parse in full.
            cuts = []
            for m in re.finditer(r",? and ", part):
                a, b = parse(part[: m.start()]), parse(part[m.end() :])
                if a is not None and b is not None:
                    cuts.append((a, b))
            if len(cuts) != 1:
                return None
            out.extend(cuts[0])
    return out


def path(edges, a, b):
    todo = deque([[a]])
    seen = {a}
    while todo:
        trace = todo.popleft()
        for target in sorted(edges.get(trace[-1], ())):
            if target == b:
                return [*trace, b]
            if target not in seen:
                todo.append([*trace, target])
                seen.add(target)
    return None


def constraints(p, h):
    if max(len(p), len(h)) > 4096:
        return None
    facts = clauses(p)
    query = clauses(h)
    if not facts or not query or len(query) != 1:
        return None
    kind, k, u, v = query[0]
    limits = {}
    graphs = defaultdict(lambda: defaultdict(set))
    for typ, axis, a, b in facts:
        if typ == "count":
            lo, hi = limits.get(axis, (0, None))
            lo = max(lo, a)
            hi = hi if b is None else b if hi is None else min(hi, b)
            if hi is not None and hi < lo:
                return None
            limits[axis] = lo, hi
        else:
            graph = graphs[axis]
            if a == b or path(graph, b, a):
                return None
            graph[a].add(b)
    if kind == "count":
        if v is not None and v < u:
            return None
        lo, hi = limits.get(k, (0, None))
        support = lo >= u and (v is None or (hi is not None and hi <= v))
        conflict = (hi is not None and hi < u) or (v is not None and v < lo)
        trace = {"intersection": [lo, hi], "query": [u, v], "inventory": k}
    else:
        if u == v:
            return None
        support = path(graphs[k], u, v)
        conflict = path(graphs[k], v, u)
        trace = {"axis": k, "query": [u, v], "forward": support, "reverse": conflict}
    return {
        "prediction": LABELS[0 if support else 1 if conflict else 2],
        "premises": facts,
        "trace": trace,
        "verified": False,
    }
