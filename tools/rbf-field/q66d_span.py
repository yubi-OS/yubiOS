"""Experimental transfer roles from dependency arcs. No access to reference labels.

ARG0 is the sender, ARG1 the object and ARG2 the recipient for send-like
predicates. Reverse surface participants for receive. Preserve evidence even
when a clock is unresolved. The parser and the study never verify a claim.
"""

import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from itertools import product

from q66d_span_parse import ARCS, PARSER, key, parse, pipeline

VERBS = {
    "send",
    "give",
    "mail",
    "ship",
    "lend",
    "sell",
    "show",
    "deliver",
    "fax",
    "forward",
    "overnight",
    "enclose",
    "transmit",
    "communicate",
    "lay",
    "place",
    "receive",
    "hand",
    "dispatch",
    "return",
}
CUE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|(?:one|two|three|\d+) days? ago|today|yesterday|tomorrow|now|herewith)\b",
    re.IGNORECASE,
)
OFFSET = {"yesterday": -1, "tomorrow": 1, "today": 0, "now": 0, "herewith": 0}
NUM = dict(
    zip(
        [
            "one",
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
        range(1, 13),
        strict=True,
    )
)
UNSURE = re.compile(
    r'\b(?:if|unless|could|may|might|would|should|will|must|reportedly|allegedly|perhaps|supposedly|proposed|cancelled|retracted|rumor|either)\b|[?“”"]',
    re.IGNORECASE,
)
ITEM_DATE = re.compile(
    r"\b(?:dated|printed|stamped|signed|written|issued|bearing the date)\s*$",
    re.IGNORECASE,
)


def alternatives(phrase, anchor):
    """A contradictory anchor remains unresolved, even with one invalid option."""
    cue = phrase.lower()
    if "/" in cue:
        m, d, y = map(int, cue.split("/"))
        days = []
        for a, b in ((m, d), (d, m)):
            try:
                days.append(date(y, a, b).isoformat())
            except ValueError:
                pass
        return sorted(set(days)) or ["unknown"]
    if "-" in cue:
        try:
            return [date.fromisoformat(cue).isoformat()]
        except ValueError:
            return ["unknown"]
    shift = OFFSET.get(cue)
    if shift is None:
        n = cue.split()[0]
        shift = -int(NUM.get(n, n))
    days = set()
    for a in anchor if isinstance(anchor, list) else [anchor]:
        try:
            days.add((date.fromisoformat(a) + timedelta(days=shift)).isoformat())
        except (ValueError, TypeError, OverflowError):
            days.add("unknown")
    return sorted(days) or ["unknown"]


def clocks(text, start, end, anchor):
    refs = []
    possible = set()
    for m in CUE.finditer(text, start, end):
        role = "item" if ITEM_DATE.search(text[start : m.start()]) else "event"
        if re.search(
            r"\b(?:from|until|since|after|before|between|by)\s*$",
            text[start : m.start()],
            re.IGNORECASE,
        ):
            role = "interval"
        choices = alternatives(m[0], anchor)
        refs.append(
            {
                "phrase": m[0],
                "span": list(m.span()),
                "role": role,
                "alternatives": choices,
            }
        )
        if role == "event":
            possible.update(choices)
        if role == "interval":
            possible.add("unknown")
    return (
        next(iter(possible)) if len(possible) == 1 else "unknown" if possible else None
    ), refs


@dataclass(frozen=True)
class Token:
    i: int
    text: str
    start: int
    end: int
    lemma: str
    pos: str
    dep: str
    head: int
    sent: int

    @property
    def span(self):
        return [self.start, self.end]


@lru_cache(maxsize=1)
def cache():
    data = json.loads(ARCS.read_text())
    if data["parser"] != PARSER:
        raise ValueError("wrong parser")
    return data["documents"]


@lru_cache(maxsize=1)
def live():
    try:
        return pipeline()
    except (ImportError, OSError) as err:
        raise RuntimeError(
            "New input needs the optional spaCy environment in SPAN.md"
        ) from err


def lemma(surface, pos):
    """Normalize the local surface. The cached graph stores no token text."""
    word = surface.lower()
    if pos == "VERB":
        forms = {
            "sent": "send",
            "gave": "give",
            "given": "give",
            "lent": "lend",
            "sold": "sell",
            "shown": "show",
            "laid": "lay",
            "shipped": "ship",
            "shipping": "ship",
        }
        if word in forms:
            return forms[word]
        for base in VERBS | {"confirm", "establish", "verify", "arrive"}:
            if word in {
                base + "s",
                base + "ed",
                base + "d",
                base + "ing",
                base.removesuffix("e") + "ing",
                base.removesuffix("y") + "ied",
            }:
                return base
    if pos == "NOUN" and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokens(text):
    rows = cache().get(key(text))
    if rows is None:
        rows = parse(live(), text)
    return [
        Token(i, text[a:b], a, b, lemma(text[a:b], fields[0]), *fields)
        for i, (a, b, *fields) in enumerate(rows)
    ]


class Defer(Exception):
    """A known gap in the evidence prevents a local commitment."""


def one(seq, reason):
    values = list(seq)
    if len(values) != 1:
        raise Defer(reason)
    return values[0]


def number(t):
    return (
        int(t.text)
        if t.text.isdigit() and len(t.text) < 10
        else NUM.get(t.text.lower())
    )


class Reader:
    def __init__(self, text, anchor, author, recipient):
        self.text, self.anchor = text, anchor
        self.header = {"author": author, "recipient": recipient}
        self.t = tokens(text)
        self.children = [[] for _ in self.t]
        for x in self.t:
            if x.i != x.head:
                self.children[x.head].append(x)

    def children_of(self, x, *deps):
        return [y for y in self.children[x.i] if y.dep in deps]

    def series(self, x):
        yield x
        for y in self.children_of(x, "conj"):
            if y.pos not in ("VERB", "AUX"):
                yield from self.series(y)

    def person(self, x):
        pron = x.text.lower()
        evidence = {"span": x.span}
        if pron in ("i", "me", "you"):
            h = "recipient" if pron == "you" else "author"
            name = self.header[h]
            if not isinstance(name, str) or not name.strip():
                raise Defer("missing or ambiguous header")
            return name, dict(evidence, header=h)
        if pron in ("she", "he"):
            if not x.sent:
                raise Defer("no antecedent")
            preceding = self.t[self.t[x.sent - 1].sent : x.sent]
            if any(y.pos == "PRON" or y.text in '“”"?' for y in preceding):
                raise Defer("ambiguous antecedent")
            prev = one(
                (y for y in preceding if y.pos == "PROPN" and y.dep != "compound"),
                "ambiguous antecedent",
            )
            if prev.dep != "nsubj":
                raise Defer("unsupported antecedent")
            name, ref = self.person(prev)
            return name, dict(evidence, antecedent=ref["span"])
        if x.pos != "PROPN":
            raise Defer("unnamed participant")
        first = min(
            [x.i] + [y.i for y in self.children_of(x, "compound") if y.pos == "PROPN"]
        )
        span = [self.t[first].start, x.end]
        return self.text[slice(*span)], {"span": span}

    def argument(self, x):
        amount = self.children_of(x, "nummod")
        if not amount:
            return x.lemma.lower(), None, {"span": x.span}, None
        n = one(amount, "conflicting counts")
        if number(n) is None or self.children_of(n, "conj", "advmod"):
            raise Defer("ambiguous count")
        return x.text.lower(), number(n), {"span": x.span}, {"span": n.span}

    def read(self, v, chunk):
        sent = self.t[v.sent :]
        right = next((x.i for x in sent if x.sent != v.sent), len(self.t))
        sent = self.t[v.sent : right]
        whole = self.text[sent[0].start : sent[-1].end]
        if (
            UNSURE.search(whole)
            or re.match(r"^Had\b", whole)
            or any(x.text.lower() in {"’ll", "'ll"} for x in sent)
        ):
            raise Defer("nonassertive context")
        root = self.t[v.head] if v.dep == "conj" else v
        nominal = v.lemma == "shipment"
        if nominal:
            if (
                v.dep != "nsubj"
                or self.t[v.head].lemma != "arrive"
                or self.children_of(self.t[v.head], "neg")
            ):
                raise Defer("unconfirmed nominal")
        elif root.dep != "ROOT":
            parent = self.t[root.head]
            if (
                root.dep != "ccomp"
                or parent.dep != "ROOT"
                or parent.lemma not in {"confirm", "show", "establish", "verify"}
                or self.children_of(parent, "neg")
                or not any(
                    x.lemma in {"record", "ledger", "receipt", "audit", "register"}
                    for x in self.children_of(parent, "nsubj")
                )
            ):
                raise Defer("unlicensed embedding")
        passive = bool(self.children_of(v, "auxpass"))
        reverse = v.lemma == "receive"
        neg = self.children_of(v, "neg")
        if len(neg) > 1 or any(
            x.text.lower() in {"never", "not", "n't"} and x not in neg for x in chunk
        ):
            raise Defer("uncertain scope")
        verb = "ship" if nominal else v.lemma
        if verb in ("lay", "place") and not any(
            x.text.lower() == "before" for x in chunk
        ):
            raise Defer("nontransfer use")

        def prep(preps):
            # No receiver from a preceding adjunct or a relative clause.
            return [
                x
                for x in chunk
                if x.text.lower() in preps
                and x.dep in ("prep", "agent", "dative")
                and (
                    x.head == v.i
                    or (
                        x.i > v.i
                        and self.t[x.head].pos == "NUM"
                        and any(
                            m.start() <= self.t[x.head].start < m.end()
                            for m in CUE.finditer(self.text, chunk[0].start, x.start)
                        )
                    )
                    or (
                        x.i > v.i
                        and self.t[x.head].dep in {"pobj", "dobj", "conj", "nsubjpass"}
                    )
                )
            ]

        def pobj(x):
            return one(self.children_of(x, "pobj"), "missing prepositional object")

        if passive or nominal:
            actor = pobj(one(prep({"from"} if nominal else {"by"}), "ambiguous agent"))
        else:
            actor = one(
                self.children_of(v, "nsubj") or self.children_of(root, "nsubj"),
                "ambiguous subject",
            )
        if self.children_of(actor, "conj"):
            raise Defer("joint subject")
        sender = self.person(actor)
        if nominal:
            obj = pobj(one(prep({"of"}), "ambiguous shipment"))
        else:
            candidates = self.children_of(v, "nsubjpass" if passive else "dobj")
            # A date can be tokenized into several numbers with an extraneous
            # direct-object arc. Only discard numbers inside the actual date.
            dates = list(CUE.finditer(self.text, chunk[0].start, chunk[-1].end))
            candidates = [
                x
                for x in candidates
                if not any(m.start() <= x.start < m.end() for m in dates)
            ]
            if not candidates and verb in {"lay", "place"}:
                candidates = self.children_of(v, "npadvmod")
            obj = one(candidates, "missing object")
        objects = list(self.series(obj))
        objects.extend(
            x
            for x in self.children_of(v, "conj")
            if x.pos == "NOUN" and self.children_of(x, "nummod")
        )
        if any(x.pos not in ("NOUN", "PROPN") for x in objects):
            raise Defer("unsupported object")
        args = [self.argument(x) for x in objects]
        markers = prep(
            {"from"}
            if reverse
            else {"to", "before"}
            if verb in ("lay", "place")
            else {"to"}
        )
        participants = []
        for marker in markers:
            x = pobj(marker)
            if (
                x.dep == "pobj"
                and x.text.lower() != "each"
                and any(y.text.lower() == "each" for y in self.children_of(x, "det"))
            ):
                raise Defer("unresolved collective")
            if x.text.lower() == "each":
                x = pobj(one(self.children_of(x, "prep"), "unresolved each"))
            participants.extend(self.person(y) for y in self.series(x))
        if not markers:
            participants = [
                self.person(y) for y in self.children_of(v, "dative") if y.pos != "ADP"
            ]
            if (
                not participants
                and actor.text == "I"
                and verb in {"send", "transmit", "communicate", "enclose"}
                and isinstance(self.header["recipient"], str)
            ):
                participants = [
                    (self.header["recipient"], {"header": "recipient", "span": v.span})
                ]
        if not participants or len({p[0] for p in participants}) != len(participants):
            raise Defer("ambiguous recipient")
        time, refs = clocks(self.text, chunk[0].start, chunk[-1].end, self.anchor)
        mode = [x for x in chunk if x.text.lower() in {"respectively", "each"}]
        if len(mode) > 1:
            raise Defer("multiple allocation cues")
        how = mode[0].text.lower() if mode else "shared"
        if any(
            x.text.lower() == "or" and not any(c["span"][1] <= x.start for c in refs)
            for x in chunk
        ):
            raise Defer("disjunction")
        if neg and (len(args) > 1 or len(participants) > 1):
            raise Defer("wide negation")
        if how == "respectively" or len(markers) > 1:
            if len(args) != len(participants) or len(args) < 2:
                raise Defer("unmatched list")
            if len(markers) > 1:
                if (
                    mode
                    or not all(
                        x.end <= m.start < y.start
                        for x, m, y in zip(objects, markers, objects[1:])
                    )
                    or objects[-1].end > markers[-1].start
                ):
                    raise Defer("unbound recipient")
                how = "local"
            links = zip(args, participants, strict=True)
        elif len(participants) == 1 or how == "each":
            links = product(args, participants)
        else:
            raise Defer("ambiguous distribution")
        results = []
        for (item, count, item_ev, num_ev), participant in links:
            a, b = (participant, sender) if reverse else (sender, participant)
            if a[0] == b[0]:
                raise Defer("possible alias")
            frame = {
                "actor": a[0],
                "recipient": b[0],
                "verb": verb,
                "item": item,
                "count": count,
                "negative": bool(neg),
                "day": time,
            }
            evidence = {
                "actor": a[1],
                "recipient": b[1],
                "verb": {"span": v.span},
                "item": item_ev,
                "count": num_ev,
                "negative": [x.span for x in neg],
                "day": refs,
                "anchor": self.anchor,
                "allocation": how,
                "cues": [x.span for x in mode + markers],
            }
            results.append(
                {
                    "frame": frame,
                    "span": v.span,
                    "context": [chunk[0].start, chunk[-1].end],
                    "evidence": evidence,
                    "status": "asserted",
                    "verified": False,
                }
            )
        return results

    def extract(self):
        events, held = [], []
        verbs = [
            x
            for x in self.t
            if (x.lemma in VERBS and x.pos == "VERB") or x.lemma == "shipment"
        ]
        for v in verbs:
            group = [x for x in verbs if x.sent == v.sent]
            cuts = [
                x.i + 1
                for x in self.t
                if x.sent == v.sent
                and x.dep == "cc"
                and any(y.i < x.i for y in group)
                and any(y.i > x.i for y in group)
            ]
            left = max([v.sent] + [n for n in cuts if n <= v.i])
            end = min([len(self.t)] + [n for n in cuts if n > v.i])
            chunk = [x for x in self.t[left:end] if x.sent == v.sent]
            try:
                events.extend(self.read(v, chunk))
            except Defer as e:
                held.append({"span": v.span, "reason": str(e)})
        for e in events:
            if any(
                {**e["frame"], "negative": not e["frame"]["negative"]} == other["frame"]
                for other in events
            ):
                e["status"] = "conflict"
        return {
            "events": events,
            "withheld": held,
            "deferred": bool(held and not events),
            "verified": False,
        }


def extract(text, *, anchor=None, author=None, recipient=None):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty report")
    return Reader(text, anchor, author, recipient).extract()


def cautious(text, **meta):
    """Post-hoc safety check. A new retrospective qualification or a shared
    predicate spanning multiple separately dated items requires review.
    Keep the original claim trace under withheld for auditing.
    """
    result = extract(text, **meta)
    retract = re.search(
        r"\b(?:rumou?r|retract\w*|allegation|unconfirmed|hearsay|disputed)\b",
        text,
        re.IGNORECASE,
    )
    kept = []
    for event in result["events"]:
        refs = event["evidence"]["day"]
        dated_items = sum(ref["role"] == "event" for ref in refs) > 1 and re.search(
            r"\band\s+\d+\s+\w+", text[slice(*event["context"])], re.IGNORECASE
        )
        if retract or dated_items:
            result["withheld"].append(
                {
                    "span": event["span"],
                    "reason": "discourse qualification" if retract else "unbound days",
                    "candidate": event,
                }
            )
        else:
            kept.append(event)
    result.update(events=kept, deferred=bool(result["withheld"] and not kept))
    return result
