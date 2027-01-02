"""Opt-in Q66c source reader for quantified lists.

Only overt syntax licenses a shared field. Keep the spelling and offset of
every object, participant and clock. The pilot and Q66b readers stay frozen.
"""

import re

import q66_source as src
import q66b_reader as base
import q66c_bind as pilot

# Restrict the new list rules to a single, fully consumed transfer.
COUNT = r"(?:\d{1,9}|(?i:" + "|".join(base.NUM) + r"))"
ITEM = r"[a-z][a-z-]+"
UNIT = rf"{COUNT} +{ITEM}"
PERSON = base.NAME
SEP = r"(?:, +|,? +and +)"
LIST = rf"{UNIT}(?:{SEP}{UNIT}){{0,3}}"
NAMES = rf"{PERSON}(?:{SEP}{PERSON}){{0,3}}"
SHORT = rf"{COUNT} +and +{UNIT}"
TRANSFER = re.compile(
    rf" *(?P<lead>{PERSON} +(?:{base.VERBS}|did +not +{base.VERBS}) +)?"
    rf"(?P<objects>{SHORT}|{LIST}|{UNIT} +or +{UNIT})"
    rf"(?P<voice> +(?:were|was) +{base.VERBS})?"
    rf" +to +(?P<each>each +of +)?(?P<names>{NAMES})"
    rf"(?P<mode>,? +(?:respectively|each))?"
    rf"(?P<by>,? +by +{PERSON})? *[.]? *"
)
WARRANT = re.compile(
    r"^ *(?:[Tt]he +)?(?:records?|receipts?|ledger|audit|log|register|evidence)"
    r" +(?:shows?|showed|confirms?|confirmed|verified|established) +that +",
    re.IGNORECASE,
)
ITEM_MARK = re.compile(
    r"\b(?:dated|bearing the date|issued|printed|signed|written|stamped) +$",
    re.IGNORECASE,
)
# Do not infer a particular exchange from an inventory description.
STATIC = re.compile(
    r" *(?:the +)?(?:[\w-]+ +){1,3}and +(?:[\w-]+ +){1,3}(?:is|are|was|were) +(?:still +)?"
    r"(?:on display|in (?:stock|storage)|on hand|(?![a-z-]+(?:ed|en)\b)[a-z-]+)"
    r" *[.]? *| *(?:the +)?(?:[\w-]+ +){0,4}(?:lists?|contains?|holds?) +"
    rf"{LIST}(?: +(?:in|on) +[\w -]+)? *[.]? *",
    re.IGNORECASE,
)
RETRACTION = re.compile(
    r"\b(?:rumou?r|unconfirmed|unverified|hearsay|retract\w*|alleg\w*|"
    r"disputed|false|fictional|counterfactual|or so|mistaken|untrue|fabricated)\b",
    re.IGNORECASE,
)
GROUP = re.compile(
    rf"\bto +(?:either +|each +of +)?{PERSON},? +(?:or|and) +{PERSON}"
    r"(?= *(?:[.,;!?]|$|respectively\b|each\b|between\b|on\b|together\b))"
)
UNKNOWN = re.compile(rf" *{PERSON} +[a-z-]+ed +{LIST} +to +{PERSON} *[.]? *")


def _erase(chars, a, b):
    chars[a:b] = " " * (b - a)


def _mask(text, anchor):
    """Use only edge event clocks or directly modified item clocks."""
    chars = list(text)
    warrant = WARRANT.match(text)
    if warrant:
        _erase(chars, *warrant.span())
    clocks = base._clocks(text, anchor, 0)
    items = []
    for c in clocks:
        a, b = c["span"]
        marker = ITEM_MARK.search(text[:a])
        if marker:
            if c["role"] == "interval":
                return
            c["role"] = "item"
            items.append((marker.start(), c))
            _erase(chars, marker.start(), b)
        elif c["role"] != "event":
            return
        elif not "".join(chars[:a]).strip():
            _erase(chars, a, b)
            if text[b : b + 1] == ",":
                _erase(chars, b, b + 1)
        elif not text[b:].strip(" ."):
            _erase(chars, a, b)
        else:
            return
    event = [c for c in clocks if c["role"] == "event"]
    if len(event) > 1:
        return
    return "".join(chars), event, items, warrant


def _spans(m):
    units = list(pilot.OBJECT.finditer(m.string, *m.span("objects")))
    names = [u.span() for u in re.finditer(PERSON, m["names"])]
    names = [(a + m.start("names"), b + m.start("names")) for a, b in names]
    # The first count in "4 and 6 maps" inherits only the final noun.
    short = re.fullmatch(SHORT, m["objects"])
    if short:
        n = re.match(COUNT, m["objects"])
        count = m.start("objects")
        noun = units[-1].span("item")
        objects = [
            ((count, count + n.end()), noun),
            (units[-1].span("n"), noun),
        ]
    else:
        objects = [(u.span("n"), u.span("item")) for u in units]
    return objects, names, bool(short)


def _assign(m, objects, names, short):
    mode = (m["mode"] or "").strip(" ,")
    if m["each"] and mode:
        return
    if len({m.string[a:b] for a, b in names}) != len(names):
        return
    if len(names) > 1 and " and " not in m["names"]:
        return
    if " or " in m["objects"]:
        if not (m["lead"] and " did not " in m["lead"]):
            return
        if len(names) != 1 or m["each"] or mode:
            return
        return "negative-or", [(o, names[0]) for o in objects]
    if base.NEG.search(m.string):
        return
    if mode == "respectively":
        if len(objects) == len(names) >= 2:
            return mode, list(zip(objects, names, strict=True))
        return
    if short:
        return
    if len(objects) > 1 and " and " not in m["objects"]:
        return
    if len({m.string[a:b].removesuffix("s") for _, (a, b) in objects}) < len(objects):
        return
    if m["each"] or mode == "each":
        if len(names) >= 2:
            return "each", [(o, s) for s in names for o in objects]
    elif len(names) == 1 and len(objects) >= 2:
        return "shared", [(o, names[0]) for o in objects]


def _group(text, meta):
    if (
        base.PARTIAL.search(text)
        or base.QUOTE.search(text)
        or re.search(r"\b(?:tomorrow|next)\b", text, re.IGNORECASE)
    ):
        return
    cut = _mask(text, meta["anchor"])
    if not cut:
        return
    body, clocks, items, warrant = cut
    m = TRANSFER.fullmatch(body)
    if (
        not m
        or bool(m["lead"]) == bool(m["voice"])
        or bool(m["by"]) != bool(m["voice"])
    ):
        return
    objects, names, short = _spans(m)
    assignment = _assign(m, objects, names, short)
    if not assignment:
        return
    mode, pairs = assignment
    modifiers = {}
    for start, item_clock in items:
        owners = [
            noun
            for _, noun in objects
            if noun[1] <= start and not text[noun[1] : start].strip()
        ]
        if len(owners) != 1 or owners[0] in modifiers:
            return
        modifiers[owners[0]] = item_clock
    events = []
    for (count, noun), name in pairs:
        # Keep original offsets even when two quantities share one explicit noun.
        chars = list(body)
        _erase(chars, *m.span("objects"))
        _erase(
            chars,
            m.start("each") if m["each"] else m.start("names"),
            m.end("mode") if m["mode"] else m.end("names"),
        )
        if m["by"] and m["by"].startswith(","):
            chars[m.start("by")] = " "
        for a, b in (count, noun, name):
            chars[a:b] = body[a:b]
        trial = base.extract("".join(chars), **meta)
        if trial["withheld"] or len(trial["events"]) != 1:
            return
        e = trial["events"][0]
        f, links = e["frame"], e["links"]
        if (
            e["status"] != "asserted"
            or not f["count"]
            or f["negative"] != (mode == "negative-or")
        ):
            return
        if any(
            links.get(k) != list(span)
            for k, span in (("count", count), ("item", noun), ("recipient", name))
        ):
            return
        if any(text[slice(*links[k])] in pilot.UNBOUND for k in ("actor", "recipient")):
            return
        if events and any(links[k] != events[0]["links"][k] for k in ("actor", "verb")):
            return
        f["day"] = clocks[0]["day"] if clocks else None
        e["clocks"] = [*clocks] + ([modifiers[noun]] if noun in modifiers else [])
        e["binding"] = mode
        e["object_group"] = list(m.span("objects"))
        e["conjunct"] = [count[0], noun[1]]
        if warrant:
            e["warrant"] = list(warrant.span())
        try:
            if base.decode(base.encode(f)) != f:
                return
        except ValueError:
            return
        events.append(e)
    return events


def _read(text, meta):
    if (
        STATIC.fullmatch(text)
        and not base.NEG.search(text)
        and not base._unsafe(text)
        and not re.search(
            r"\b(?:to|from|by|sent|gave|sold|bought|lent|paid|got|wrote|brought|[a-z-]+ed)\b",
            text,
            re.IGNORECASE,
        )
    ):
        return {"events": [], "withheld": [], "deferred": False, "verified": False}
    events = _group(text, meta)
    if events:
        return {"events": events, "withheld": [], "deferred": False, "verified": False}
    trace = pilot.extract(text, **meta)
    if GROUP.search(text) or (not trace["events"] and UNKNOWN.fullmatch(text)):
        return {
            "events": [],
            "verified": False,
            "deferred": True,
            "withheld": [{"span": [0, len(text)], "reason": "unresolved assignment"}],
        }
    return trace


def extract(text, *, anchor=None, author=None, recipient=None):
    """Return every licensed occurrence and preserve the conflict/empty distinction."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty report")
    if anchor is not None:
        src.date.fromisoformat(anchor)
    meta = {"anchor": anchor, "author": author, "recipient": recipient}
    sentences = list(re.finditer(r"[^.!?;]+[.!?;]?", text))
    if len(sentences) <= 1:
        return _read(text, meta)
    # Avoid bypassing discourse-level scope or alias information by splitting.
    if RETRACTION.search(text) or base.QUOTE.search(text) or base.NAME_REF.search(text):
        return pilot.extract(text, **meta)
    if not any(_group(s[0], meta) for s in sentences):
        return pilot.extract(text, **meta)
    events, held = [], []
    for s in sentences:
        trace = _read(s[0], meta)

        start = s.start()

        def shift(span, offset=start):
            return [offset + n for n in span]

        for e in trace["events"]:
            for key in ("span", "context", "conjunct", "object_group", "warrant"):
                if key in e:
                    e[key] = shift(e[key])
            e["links"] = {k: shift(v) for k, v in e["links"].items()}
            e["clocks"] = [dict(c, span=shift(c["span"])) for c in e["clocks"]]
            events.append(e)
        held.extend(dict(h, span=shift(h["span"])) for h in trace["withheld"])
    frames = [e["frame"] for e in events]
    for e in events:
        if src.verdict(frames, e["frame"]) == "conflict":
            e["status"] = "conflict"
    return {
        "events": events,
        "withheld": held,
        "deferred": bool(held and not events),
        "verified": False,
    }
