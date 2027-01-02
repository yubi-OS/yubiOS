"""Post-trial source correction. Keep the original reader for registered replay.

Use --letters for metadata-aware correspondence. No clocks or reference claims
are inferred from file names. Output is diagnostic and always unverified.
"""

import argparse
import json
import re
from pathlib import Path

import q66_source as first

# A deverbal noun alone does not commit the speaker to the event.
NOUN = re.compile(
    r"\b(?P<noun>"
    + "|".join(first.NOMINAL)
    + r"|passing on|handing over|sending|lending|mailing) of "
    + first.QTY
    + r" from (?P<a>"
    + first.NAME
    + r") to (?P<b>"
    + first.NAME
    + r")"
    + r" +(?P<sign>(?:did +not|didn't|never|has not|had not|was not|wasn't|was never|has|had|was|did) +)?"
    r"(?P<completion>occurred|occur|taken place|took place|take place|happened|happen|completed|made|confirmed|recorded|executed)\b"
)
BLOCK = re.compile(
    r"\b(?:intend\w*|schedul\w*|order to|aim\w*|wishes|hope[ds]?|consider\w*|possible|might|whether|expected|hypothetical|would|planned|planning|potential|proposed|rumou?r\w*|intention\w*|reportedly|should|suppos\w*|believ\w*|speculat\w*|unsure|perhaps|if|denies|denied|doubts?|could|never confirmed|pending|uncertain|asked|ask|wonder\w*)\b",
    re.IGNORECASE,
)


def transfers(piece, anchor):
    if BLOCK.search(piece) or first.UNSAFE.search(piece):
        return
    if re.search(
        r"\b(?:morning|afternoon|evening|night)\b", piece, re.IGNORECASE
    ) and re.search(r"\b(?:not|never|didn't)\b", piece, re.IGNORECASE):
        return
    # Quantified 'show' is a transfer. A complement-introducing 'show' is a warrant.
    if re.search(r"\bshow(?:ed|n)?\b", piece) and not re.search(
        r"\bshow(?:ed|s)? +that\b", piece
    ):
        yield from first.mentioned(piece, anchor)
        return
    noun = NOUN.search(first.TIME.sub(lambda m: " " * len(m[0]), piece))
    if noun:
        name = noun["noun"]
        verb = {
            **first.NOMINAL,
            "passing on": "pass on",
            "handing over": "hand over",
            "sending": "send",
            "lending": "lend",
            "mailing": "mail",
        }[name]
        n = noun["n"]
        negative = bool(re.search(r"not|never|n't", noun["sign"] or ""))
        if noun["a"] != noun["b"]:
            yield (
                {
                    "actor": noun["a"],
                    "recipient": noun["b"],
                    "count": int(n) if n.isdigit() else first.NUM.index(n),
                    "item": noun["obj"],
                    "verb": verb,
                    "negative": negative,
                    "day": first.day_of(piece, anchor),
                },
                noun.span(),
            )
        return
    # Other nominal contexts (requests, intentions, mentions) are not licensed.
    if re.search(r"\b(?:" + "|".join(first.NOMINAL) + r") of\b", piece, re.IGNORECASE):
        return
    cut = first.prepare(piece)
    if cut:
        offset, body = cut
        for f, (a, b) in first.mentioned(body, anchor):
            yield f, (a + offset, b + offset)


OBJECT = re.compile(
    r"\b(despatch(?:es)?|dispatch(?:es)?|letters?|copies|copy|documents?|packets?|memorials?|petitions?|manuscripts?|accounts?|sheets?|resolutions?|telegrams?|notes?|reports?|drafts?|addresses|address|messages?|papers?|books?|orders?|news|parcels?|boxes|box|checks?|money|dollars?|gifts?|invoices?|presents?|venison|word|MS)\b",
    re.IGNORECASE,
)
CUES = re.compile(
    r"\b(?:herewith|just|now|this morning|today|to-day|yesterday|tomorrow|the previous day|last night|night before last)\b",
    re.IGNORECASE,
)


def correspondence(piece, anchor, author, recipient, telegram):
    """Identify the owner of a receipt and the speaker of a covering letter."""
    if (
        first.UNSAFE.search(piece)
        or BLOCK.search(piece)
        or re.search(
            r"\b(?:please|do not|pray|wish|will|shall|request|to send|to forward|unable|instruction|wish|hope|oblige me)\b",
            piece,
            re.IGNORECASE,
        )
    ):
        return
    masked = re.sub(r"\s", " ", piece)

    # Date on the contents is different from the time of arrival.
    def when(context):
        cues = list(CUES.finditer(context))
        if not cues:
            return None
        word = cues[-1][0].lower()
        if word == "night before last":
            y = first.resolve("yesterday", anchor)
            return first.resolve("yesterday", y) if y != first.UNKNOWN else y
        return first.resolve(
            {
                "herewith": "today",
                "just": "today",
                "now": "today",
                "to-day": "today",
            }.get(word, word),
            anchor,
        )

    def emit(a, b, v, context, trig, where):
        if not (a and b) or a == b:
            return
        noun = OBJECT.search(context)
        if noun:
            obj = noun[0].lower()
            item = {
                "dispatch": "despatch",
                "despatches": "despatch",
                "dispatches": "despatch",
                "ms": "manuscript",
                "copies": "copy",
                "addresses": "address",
                "dollars": "dollars",
                "boxes": "box",
                "news": "news",
                "address": "address",
            }.get(obj, obj.removesuffix("s"))
            before = context[: noun.start()]
            number = re.search(
                r"\b(\d+|" + "|".join(first.NUM) + r") +(?:one-pound +)?$", before
            )
            n = number[1] if number else None
            count = (int(n) if n.isdigit() else first.NUM.index(n)) if n else None
        elif re.search(r"\byours\b", context, re.IGNORECASE):
            item, count = ("despatch" if telegram else "letter"), None
        else:
            return
        if re.search(r"\b(?:never|not|no|didn't)\b", masked, re.IGNORECASE):
            return
        yield (
            {
                "actor": a,
                "recipient": b,
                "verb": v,
                "item": item,
                "count": count,
                "day": when(where),
                "negative": False,
            },
            trig,
        )

    receipt = re.search(r"\b(received|receive|got|arrived|came)\b", masked)
    if receipt:
        pre, post = masked[: receipt.start()], masked[receipt.end() :]
        active = bool(
            re.search(
                r"\b(?:I|we|We) (?:(?:have|had|just|this morning|also|yesterday) +)*$",
                pre,
            )
        )
        body = post if active else pre
        sender = re.search(r"\bfrom +([A-Z][a-z]+|you)\b", body)
        a = sender[1] if sender else None
        if a == "you" or re.search(r"\byours?\b", body, re.IGNORECASE):
            a = recipient
        if not a and re.search(r"\byou (?:have )?sent me\b", post):
            a = recipient
        b = "we" if re.search(r"\b[Ww]e\b", pre) and active else author
        if active or re.search(r"\byours?\b|\bfrom +[A-Z]", pre, re.IGNORECASE):
            cue = re.search(
                r"(?:(?:just|now|was|is|been|have|had|this morning|yesterday) +)*$", pre
            )[0]
            where = cue + " " + (post if not active else "")
            verb = {"got": "get", "came": "come", "arrived": "arrive"}.get(
                receipt[1], "receive"
            )
            yield from emit(a, b, verb, body, receipt.span(), where)
            return

    cover = re.search(
        r"\b(?P<v>transmitted|transmit|sent|sending|send|forwarded|forward|enclosed|inclosed|enclose|inclose|gave|give|mailed|mail|lent|lend|paid|pay)\b",
        masked,
    )
    if cover:
        pre, post = masked[: cover.start()], masked[cover.end() :]
        v = cover["v"]
        verb = {
            "transmitted": "transmit",
            "sending": "send",
            "inclose": "enclose",
            "enclosed": "enclose",
            "inclosed": "enclose",
        }.get(v, first.ROOT.get(v, v))
        subject = re.search(
            r"\b(I|We|we|You|you|[A-Z][a-z]+) +(?:(?:have|had|has|just|also|now|herewith|this morning|yesterday|the pleasure of|been) +)*$",
            pre,
        )
        if subject:
            a = {"I": author, "We": "we", "you": recipient, "You": recipient}.get(
                subject[1], subject[1]
            )
            goal = re.search(r"(?:^ +|\bto +)(you|me|us|[A-Z][a-z]+)\b", post)
            b = (
                {"you": recipient, "me": author, "us": "we"}.get(goal[1], goal[1])
                if goal
                else None
            )
            if b is None and (verb == "enclose" or "herewith" in pre):
                b = recipient
            yield from emit(a, b, verb, post, cover.span(), subject[0])
        elif "herewith" in pre:
            yield from emit(author, recipient, verb, pre, cover.span(), "herewith")
        elif re.search(r"\b(?:obliged to|thank) you for $", pre):
            yield from emit(recipient, author, verb, post, cover.span(), "")
        return
    yield from first.correspondence(piece, anchor, author, recipient, telegram)


def extract(text, *, anchor=None, author=None, recipient=None):
    events = []
    if anchor:
        first.date.fromisoformat(anchor)
    for off, clause in first.clauses(text):
        if author:
            items = correspondence(
                clause, anchor, author, recipient, "telegram" in text[:200].lower()
            )
        else:
            items = transfers(clause, anchor)
        for f, (a, b) in items:
            events.append(
                {
                    "frame": f,
                    "span": [a + off, b + off],
                    "owner": author,
                    "status": "asserted",
                    "verified": False,
                }
            )
    evidence = [e["frame"] for e in events]
    for e in events:
        if first.verdict(evidence, e["frame"]) == "conflict":
            e["status"] = "conflict"
    return {"events": events, "verified": False}


def encode(f):
    if f["verb"] in ("come", "arrive", "get"):
        if f["negative"]:
            raise ValueError("negative arrival is outside the correspondence grammar")
        # Arrival predicates have an object subject and are not passivized.
        stamp = {None: "", first.UNKNOWN: " on an unresolved day"}.get(
            f["day"], " on " + str(f["day"])
        )
        past = {"come": "came", "arrive": "arrived", "get": "got"}[f["verb"]]
        obj = f["item"]
        return (
            f"{f['recipient']} {past} {f['count'] if f['count'] is not None else 'a'} {obj} from {f['actor']}{stamp}."
            if past == "got"
            else f"{f['count'] if f['count'] is not None else 'The'} {obj} {past} from {f['actor']} to {f['recipient']}{stamp}."
        )
    return first.render(f)


def decode(text):
    m = re.fullmatch(
        r"(?:(?P<to>.+) got (?P<q>a|\d+) (?P<it>[\w-]+) from (?P<fr>.+?)|(?P<c>The|\d+) (?P<i>[\w-]+) (?P<verb>came|arrived) from (?P<a>.+?) to (?P<b>.+?))(?: on (?P<day>an unresolved day|\d{4}-\d\d-\d\d))?\.",
        text,
    )
    if not m:
        return first.parse_return(text)
    n = m["q"] or m["c"]
    return {
        "actor": m["a"] or m["fr"],
        "recipient": m["b"] or m["to"],
        "item": m["i"] or m["it"],
        "negative": False,
        "verb": {None: "get", "came": "come", "arrived": "arrive"}[m["verb"]],
        "count": int(n) if n.isdigit() else None,
        "day": first.UNKNOWN if m["day"] == "an unresolved day" else m["day"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--anchor")
    parser.add_argument("--author")
    parser.add_argument("--recipient")
    parser.add_argument("--claim", type=Path)
    args = parser.parse_args()
    output = extract(
        args.report.read_bytes().decode(),
        anchor=args.anchor,
        author=args.author,
        recipient=args.recipient,
    )
    output["readback"] = [encode(f) for f in first.asserted(output)]
    if args.claim:
        output["decision"] = first.verdict(
            [e["frame"] for e in output["events"]], json.loads(args.claim.read_text())
        )
    print(json.dumps(output, ensure_ascii=False))
