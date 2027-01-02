"""Experimental day-qualified transfer reader. No query labels or test templates.

Calendar scope stays with each occurrence. Source copies are distinct from
closed-menu vector predictions. All decisions are unverified.
"""

import argparse
import calendar
import json
import re
from datetime import date, timedelta
from pathlib import Path

from q55_frames import PAST
from q55b_generate import PART

# A bounded transfer vocabulary. Outside Q55 a licensed surface needs an overt
# quantified object, two argument positions and a transfer-like construction.
BASE = set(PAST) | {
    "transfer",
    "remit",
    "pay",
    "forward",
    "post",
    "ship",
    "supply",
    "donate",
    "deliver",
    "dispatch",
    "despatch",
    "issue",
    "hand",
    "pass",
    "allocate",
    "award",
    "courier",
    "convey",
    "return",
    "write",
    "transmit",
    "submit",
    "distribute",
    "provide",
    "consign",
    "grant",
    "wire",
    "present",
    "offer",
    "send",
    "entrust",
    "carry",
}
IRREGULAR = {
    **PAST,
    **PART,
    "pay": "paid",
    "write": "written",
    "transfer": "transferred",
    "ship": "shipped",
    "submit": "submitted",
    "carry": "carried",
    "pass on": "passed on",
    "hand over": "handed over",
}
BASE.update(IRREGULAR)
PARTS = {v: IRREGULAR.get(v, v.removesuffix("e") + "ed") for v in BASE}
ROOT = (
    {v: k for k, v in PARTS.items()}
    | {v: k for k, v in PAST.items()}
    | {"wrote": "write"}
)
NOMINAL = {
    "delivery": "deliver",
    "donation": "donate",
    "shipment": "ship",
    "payment": "pay",
    "transmission": "transmit",
    "sale": "sell",
    "loan": "lend",
    "gift": "give",
    "handover": "hand over",
    "dispatch": "dispatch",
    "transfer": "transfer",
    "forwarding": "forward",
    "distribution": "distribute",
    "allocation": "allocate",
}
NUM = [
    "zero",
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
]
NAME = r"[A-ZÀ-Þ][\w’'\-]*"
QTY = (
    r"(?:(?:the|those|all|exactly) +)?(?P<n>\d+|"
    + "|".join(NUM)
    + r") +(?P<obj>[a-z][a-z\-]+)"
)
VERB = (
    "(?:"
    + "|".join(map(re.escape, sorted(set(ROOT) | BASE, key=lambda s: (-len(s), s))))
    + ")"
)
ACTION = (
    r"(?P<aux>(?:(?:did|does|has|have|had|hasn't|hadn't|didn't|not|never|actually|personally|also|later|already|just|then|really|finally) +)*)(?P<v>"
    + VERB
    + r")"
)
TO = r" +to +(?P<b>" + NAME + r")"
BY = r" +by +(?P<a>" + NAME + r")"
NOUN = r"(?P<nom>" + "|".join(NOMINAL) + r") +of +"
PATTERNS = [
    rf"(?P<a>{NAME})(?:'s|’s| (?:made|completed|recorded) (?:a|the)) +{NOUN}{QTY}{TO}",
    rf"{NOUN}{QTY} +from +(?P<a>{NAME}){TO}",
    rf"{NOUN}{QTY}{BY}{TO}",
    rf"(?P<a>{NAME}) +{ACTION} +{QTY}{TO}",
    rf"(?P<a>{NAME}) +{ACTION} +(?P<b>{NAME}) +{QTY}",
    rf"[Tt]o +(?P<b>{NAME}) *,? +(?P<a>{NAME}) +{ACTION} +{QTY}",
    rf"{QTY} +(?:was|were|had been|have been) +{ACTION}{TO}{BY}",
    rf"{QTY} +(?:was|were|had been|have been) +{ACTION}{BY}{TO}",
    rf"(?P<b>{NAME}) +(?:was|had been|has been) +{ACTION} +{QTY}{BY}",
    rf"(?P<b>{NAME}) +(?P<aux>(?:(?:did|not|never|had|has) +)*)(?P<v>received?|got) +{QTY} +from +(?P<a>{NAME})",
]
RULES = [re.compile(r"(?<![\w'-])" + pat + r"(?![\w'-])") for pat in PATTERNS]
MONTHS = {s.lower(): i for i, s in enumerate(calendar.month_name) if i}
DAYS = [d.lower() for d in calendar.day_name]
TIME = re.compile(
    r"\b(?:on +)?(\d{4}-\d\d-\d\d|(?:\d{1,2} +(?:"
    + "|".join(MONTHS)
    + r")|(?:"
    + "|".join(MONTHS)
    + r") +\d{1,2})(?:,? +\d{4})?|today|yesterday|tomorrow|this morning|last night|the previous day|(?:last |next )?(?:"
    + "|".join(DAYS)
    + r"))\b(?: +(morning|evening|afternoon))?",
    re.IGNORECASE,
)
UNSAFE = re.compile(
    r"\b(?:if|unless|might|may|could|should|would|will|whether|suppose|supposed|possibly|"
    r"probably|perhaps|allegedly|reportedly|apparently|unverified|unconfirmed|rumou?rs?|"
    r"claims?|claimed|says?|said|hearsay|told|alleged|reports?|reported|speculat\w+|"
    r"denies|denied|denial|doubts?|wonder\w*|questions?|asks?|asked|hope\w*|"
    r"intend\w*|plans?|planned|expected|propos\w*|requests?|requests?ed|draft|"
    r"aimed|promis\w*|unsure|unclear|uncertain|counterfactual|hypothetical|"
    r"unsubstantiated|believ\w*|no evidence|no proof|not (?:certain|true|confirmed|clear|directly|only|personally)|"
    r"failed to|cannot|without|false|fictional|suspect\w*)\b",
    re.IGNORECASE,
)
CONFIRM = re.compile(
    r"\b(?:confirmed|confirm|confirms|verified|established|proves?|proved|shows?|showed|documented) +(?:that +)?",
    re.IGNORECASE,
)
FIELDS = ("actor", "recipient", "verb", "count", "item", "negative", "day")
UNKNOWN = "unknown"


def resolve(token, anchor=None):
    """Only explicit document context can resolve a relative expression."""
    s = token.lower().replace(",", "")
    if anchor:
        ref = date.fromisoformat(anchor)
    else:
        ref = None
    if s in (
        "today",
        "yesterday",
        "tomorrow",
        "this morning",
        "last night",
        "the previous day",
    ):
        if not ref:
            return UNKNOWN
        return (
            ref
            + timedelta(days={"today": 0, "this morning": 0, "tomorrow": 1}.get(s, -1))
        ).isoformat()
    words = s.split()
    if words[-1] in DAYS:
        # A bare weekday does not specify which week.
        if not ref or len(words) == 1:
            return UNKNOWN
        sign = 1 if words[0] == "next" else -1
        shift = sign * (DAYS.index(words[1]) - ref.weekday()) % 7 or 7
        return (ref + timedelta(days=sign * shift)).isoformat()
    try:
        if "-" in s:
            return date.fromisoformat(s).isoformat()
        if len(words) == 2 and not ref:
            return UNKNOWN
        year = int(words[2]) if len(words) > 2 else ref.year
        month, day = (words[1], words[0]) if words[0].isdigit() else words[:2]
        return date(year, MONTHS[month], int(day)).isoformat()
    except (ValueError, KeyError):
        return UNKNOWN


def chunks(text, limit=4096):
    """Bounded contiguous segments. Never discard the tail of a long report."""
    start = 0
    while start < len(text):
        end = min(start + limit, len(text))
        if end < len(text):
            stops = list(re.finditer(r"[.!?;]\s+", text[start:end]))
            if stops:
                end = start + stops[-1].end()
        yield start, text[start:end]
        start = end


def clauses(text):
    for offset, part in chunks(text):
        for s in re.finditer(r"[^.!?;]+[.!?;]?", part):
            sentence = s[0]
            if "?" in sentence or re.match(
                r"\s*(?:did|has|had|was|were|do|does)\s", sentence, re.IGNORECASE
            ):
                continue
            # A scope operator can govern both conjuncts. Do not license the
            # second half of a conditional or a coordinated reported clause.
            pieces = re.split(
                r"\b(?:whereas|while|but|yet|although|however|and then|and|then)\b",
                sentence,
                flags=re.IGNORECASE,
            )
            i = 0
            inherited = False
            for piece in pieces:
                if not piece.strip():
                    continue
                pos = sentence.index(piece, i)
                connector = sentence[i:pos].strip().lower()
                i = pos + len(piece)
                if connector not in ("and", "and then", "then"):
                    inherited = False
                if inherited:
                    continue
                inherited = bool(UNSAFE.search(piece))
                yield offset + s.start() + pos, piece


def day_of(clause, anchor):
    times = list(TIME.finditer(clause))
    if not times:
        return None
    values = {resolve(x[1], anchor) for x in times}
    return values.pop() if len(values) == 1 else UNKNOWN


def prepare(piece):
    """Select the complement of an affirmative warrant before attaching time."""
    if re.search(
        r"\b(?:not|never|didn't|couldn't|no)\b.{0,30}\b(?:confirm\w*|verif\w*|prove\w*|establish\w*|show\w*)\b",
        piece,
        re.IGNORECASE,
    ):
        return None
    match = CONFIRM.search(piece)
    if match and not UNSAFE.search(piece[: match.start()]):
        return match.end(), piece[match.end() :]
    if UNSAFE.search(piece) or re.search(
        r"\bnot +(on|by|until|in|to)\b", piece, re.IGNORECASE
    ):
        return None
    return 0, piece


def mentioned(piece, anchor):
    # Replace temporal adjuncts by blanks so offsets still refer to the source.
    masked = TIME.sub(lambda m: " " * len(m[0]), piece)
    masked = re.sub(r", *the [a-z ]{1,35},", lambda m: " " * len(m[0]), masked)
    if UNSAFE.search(masked) or re.search(
        r"\b(?:unless|assuming|if|or)\b", masked, re.IGNORECASE
    ):
        return
    matches = []
    for rule in RULES:
        matches.extend(rule.finditer(masked))
    for m in sorted(matches, key=lambda m: (m.start(), -len(m[0]))):
        g = m.groupdict()
        aux = (g.get("aux") or "").strip()
        v = g.get("v")
        if not v:
            verb = NOMINAL[g["nom"]]
        elif v in ("receive", "received", "got"):
            verb = "receive"
        elif v in ROOT:
            verb = ROOT[v]
        elif v in BASE and re.search(r"\b(?:did|does|didn't)\b", aux):
            verb = v
        else:
            continue
        if g["a"] == g["b"] or g["a"] in ("The", "On", "To", "By", "If"):
            continue
        n = g["n"]
        negative = bool(re.search(r"\b(?:not|never|\w+n't)\b", aux))
        if re.search(r"\b(?:no|not|never)\b", masked[: m.start()], re.IGNORECASE):
            continue
        yield (
            {
                "actor": g["a"],
                "recipient": g["b"],
                "verb": verb,
                "count": int(n) if n.isdigit() else NUM.index(n),
                "item": g["obj"],
                "negative": negative,
                "day": day_of(piece, anchor),
            },
            m.span(),
        )
        return


def correspondence(piece, anchor, author, recipient, telegram=False):
    """Explicit letter grammar, including reversed grammatical subject on receipt."""
    # Exclude discussions of making a statement or intending to send one.
    if UNSAFE.search(piece) or re.search(
        r"\b(?:please|pray|kindly|please|desire|wish|expect|want|intend|instruction)\b",
        piece,
        re.IGNORECASE,
    ):
        return
    who = r"(?:I|We|we|You|you|[A-Z][a-z]+)"
    action = r"(?:received?|got|sent|send|gave|give|paid|pay|enclos(?:e|ed)|inclos(?:e|ed)|forward(?:ed)?|mail(?:ed)?|transmit(?:ted)?|delivered|lent|return(?:ed)?|handed)"
    # Permit dated objects without mistaking the date on the object for transfer time.
    m = re.search(
        rf"\b(?P<who>{who})\s+(?P<aux>(?:(?:have|had|has|am|never|not|did|just|now|also|herewith|already|yesterday|today)\s+)*)"
        rf"(?P<verb>{action})\b(?P<tail>[^!?;]{{1,160}})",
        piece,
    )
    received = re.search(
        r"\b(?P<poss>[Yy]our|[Yy]ours)\b(?P<item>.{0,65}?)\b(?:is |was |has been )?(?P<verb>received)\b",
        piece,
    )
    if not m and not received:
        return

    def entity(name):
        return {
            "i": author,
            "me": author,
            "you": recipient,
            "us": "we",
            "we": "we",
        }.get(name.lower(), name)

    if m:
        word = m["verb"]
        tail = m["tail"]
        subject = entity(m["who"])
        negative = bool(re.search(r"\b(?:never|not)\b", m["aux"]))
        date_part = piece[: m.end("verb")]
        target = re.match(r"\s+(you|me|us|[A-Z][a-z]+)\b", tail)
        if word in ("receive", "received", "got"):
            b = subject
            sender = re.search(r"\bfrom +([A-Z][a-z]+|you|me|us)\b", tail)
            a = (
                entity(sender[1])
                if sender
                else recipient
                if re.search(r"\byours?\b", tail)
                else None
            )
        else:
            target = target or re.search(r"\bto +([A-Z][a-z]+|you|me|us)\b", tail)
            a = subject
            b = (
                entity(target[1])
                if target
                else recipient
                if word.startswith(("inclos", "enclos"))
                else None
            )
        span = m.span("verb")
    else:
        word = "received"
        a, b = recipient, author
        tail = received["poss"] + received["item"]
        negative = False
        date_part = piece[received.start("verb") :]
        span = received.span("verb")
    if not (a and b) or a == b:
        return
    noun = re.search(
        r"\b(letters?|telegrams?|de?spatch(?:es)?|dispatch(?:es)?|messages?|copies|copy|notes?|orders?|books?|parcels?|papers?|manuscripts?|pounds?|dollars?|checks?|money|photographs?|documents?|maps?|cards?|tickets?|reports?|packets?|accounts?|drafts?|invoices?|receipts?|presents?|clothes|box(?:es)?|news)\b|\$|\bMS\b",
        tail,
        re.IGNORECASE,
    )
    if noun:
        obj = noun[0].lower()
        obj = {
            "copies": "copy",
            "boxes": "box",
            "dispatch": "despatch",
            "dispatches": "despatch",
            "despatches": "despatch",
            "ms": "manuscript",
            "$": "dollars",
            "news": "news",
            "clothes": "clothes",
            "dollars": "dollars",
        }.get(obj, obj.removesuffix("s"))
    elif re.search(r"\byours\b", tail, re.IGNORECASE):
        obj = "despatch" if telegram else "letter"
    else:
        return
    num = re.search(
        r"(?:\$|\b)(\d+|"
        + "|".join(NUM)
        + r")\s+(?:[a-z]+ ){0,1}"
        + re.escape(obj.rstrip("s"))
        + r"s?\b",
        tail,
        re.IGNORECASE,
    )
    count = None
    if num:
        num = num[1].lower()
        count = int(num) if num.isdigit() else NUM.index(num)
    verb = {
        "got": "receive",
        "received": "receive",
        "inclose": "enclose",
        "inclosed": "enclose",
        "enclosed": "enclose",
    }.get(word, ROOT.get(word, word))
    day = day_of(date_part, anchor)
    if day is None and re.search(r"\b(just|herewith)\b", date_part, re.IGNORECASE):
        day = anchor or UNKNOWN
    yield (
        {
            "actor": a,
            "recipient": b,
            "verb": verb,
            "count": count,
            "item": obj,
            "negative": negative,
            "day": day,
        },
        span,
    )


def core(f):
    return tuple(f[k] for k in FIELDS[:5])


def verdict(facts, query):
    """A day-specific denial does not refute an undated existential."""
    values = set()
    for f in facts:
        if core(f) != core(query):
            continue
        x, y = f["day"], query["day"]
        if UNKNOWN in (x, y):
            continue
        if x == y or (x is None and f["negative"]) or (y is None and not f["negative"]):
            values.add(f["negative"] == query["negative"])
    if len(values) > 1:
        return "conflict"
    if not values:
        return "unresolved"
    return "supported" if True in values else "contradicted"


def extract(text, *, anchor=None, author=None, recipient=None):
    if anchor is not None:
        date.fromisoformat(anchor)
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty report")
    events = []
    for start, raw in clauses(text):
        selection = prepare(raw)
        if selection is None:
            continue
        n, piece = selection
        start += n
        if (
            not author
            and re.search(
                r"\b(?:morning|afternoon|evening|night)\b", piece, re.IGNORECASE
            )
            and re.search(r"\b(?:not|never)\b", piece, re.IGNORECASE)
        ):
            # A partial-day denial cannot become a whole-day denial.
            continue
        if author:
            matches = correspondence(
                piece, anchor, author, recipient, "telegram" in text[:200].lower()
            )
        else:
            matches = mentioned(piece, anchor)
        for frame, (a, b) in matches:
            events.append(
                {
                    "frame": frame,
                    "span": [start + a, start + b],
                    "context": [start, start + len(piece)],
                    "owner": author,
                    "status": "asserted",
                    "verified": False,
                }
            )
    # Retain conflicting witnesses, including evidence for a positive
    # occurrence inside a period that was denied. Neither is a confirmation.
    evidence = [e["frame"] for e in events]
    for e in events:
        if verdict(evidence, e["frame"]) == "conflict":
            e["status"] = "conflict"
    return {"events": events, "verified": False}


def asserted(result):
    return [e["frame"] for e in result["events"] if e["status"] == "asserted"]


def render(f):
    """One constrained passive sentence. Preserve lemma, number and unresolved time."""
    time = {None: "", "unknown": " on an unresolved day"}.get(
        f["day"], " on " + str(f["day"])
    )
    obj = f["item"]
    q = f["count"]
    subject = f"{q} {obj}" if q is not None else f"The {obj}"
    aux = "were" if q is not None and q != 1 else "was"
    part = {**PARTS, "receive": "received", "enclose": "enclosed"}.get(f["verb"])
    if not part:
        raise ValueError("unsupported predicate")
    sign = " not" if f["negative"] else ""
    a, b = f["actor"], f["recipient"]
    relation = f"by {b} from {a}" if f["verb"] == "receive" else f"to {b} by {a}"
    return f"{subject} {aux}{sign} {part} {relation}{time}."


def parse_return(sentence):
    """Read text only. Never recover a missing field from the originating frame."""
    m = re.fullmatch(
        r"(The|\d+) ([\w-]+) (was|were)( not)? ([a-z]+(?: over| on)?) (?:by (.+?) from (.+?)|to (.+?) by (.+?))(?: on (an unresolved day|\d{4}-\d\d-\d\d))?\.",
        sentence,
    )
    if not m:
        raise ValueError("outside canonical rendering")
    verb = {**ROOT, "received": "receive", "enclosed": "enclose"}.get(m[5])
    if not verb or (verb == "receive") != bool(m[6]):
        raise ValueError("invalid passive roles")
    return {
        "actor": m[7] or m[9],
        "recipient": m[6] or m[8],
        "verb": verb,
        "count": None if m[1] == "The" else int(m[1]),
        "item": m[2],
        "negative": bool(m[4]),
        "day": UNKNOWN if m[10] == "an unresolved day" else m[10],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--anchor")
    parser.add_argument("--author")
    parser.add_argument("--recipient")
    parser.add_argument("--claim", type=Path, help="Qualified frame as JSON")
    args = parser.parse_args()
    result = extract(
        args.report.read_bytes().decode("utf-8"),
        anchor=args.anchor,
        author=args.author,
        recipient=args.recipient,
    )
    result["passive"] = [render(f) for f in asserted(result)]
    if args.claim:
        evidence = [e["frame"] for e in result["events"]]
        result["decision"] = verdict(evidence, json.loads(args.claim.read_text()))
    print(json.dumps(result, ensure_ascii=False))
