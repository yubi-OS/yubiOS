"""Opt-in Q65d diagnostic for the object of a warrant.

Keep the frozen mention parser and local reference window. The old warrant
decision is replaced, never combined with this one. Only an exhaustively
parsed complement can update an attributed proposition. An assertion here
remains a proposal, not independent verification of an event.
"""

import re
from typing import NamedTuple

import q64b_bind as base
import q65_source
import q65b_source
import q65c_source
import q65d_source as frozen

fit = frozen.fit
train_texts = frozen.train_texts


def receipt(model):
    return {**frozen.receipt(model), "reader": "q65d-complement"}


class Evidence(NamedTuple):
    sign: int
    kind: str
    head: str
    speaker: str | None
    reference: str


# Parse agent, finite evidence verb and its entire object. In particular,
# "I plan to verify" and "the ledger might confirm" have no licensed bridge.
_AGENT = re.compile(
    r"^(?:(?:later|then|afterwards|subsequently|finally|however|independently|personally) (?:, )?)*"
    r"(?:(?P<person>i|we)|(?:the |an? |our |my )?"
    r"(?:(?:new|signed|official|original|independent|dated|complete|subsequent|final|"
    r"security|archived|audited|video|dispatch|shipping|sales|postal|transaction) )*"
    r"(?:records?|receipts?|footage|logs?|audit|register|ledger|manifest|documentation|"
    r"invoice|video|recording|camera|transcript|evidence)) "
)
# A completed first-person inspection may precede a second, explicit
# warrant. Exclude speech, open clauses and unknown intervening agents.
_PREPARATION = re.compile(
    r"^(?:personally )?(?:"
    r"(?:checked|inspected|reviewed|audited|saw|watched|witnessed|observed) "
    r"(?:the |that |this |every )?(?:(?:entire|original|postal|shipping|signed|loan|official) )*"
    r"(?:receipts?|records?|forms?|manifest|dispatch|round|tour|transaction|presentation|logs?|ledger)"
    r"(?: during the \w+)?(?: myself)?|"
    r"kept (?:the |all )?\w+ \w+ (?:in my (?:custody|possession)|under lock and key)"
    r"(?: throughout| the whole time)?|"
    r"was (?:there|present|standing beside them)|"
    r"saw all \w+ go into the post(?: myself)?) and (?:i |we )?"
)
_MODIFIERS = re.compile(
    r"^(?:(?:personally|directly|independently|later|now|explicitly|also|subsequently|"
    r"finally|indeed|conclusively|positively|definitively|myself|ourselves|have|has|can) )*"
)
_ADJUNCT = re.compile(
    r"(?: (?:myself|ourselves|firsthand|personally|directly|independently|in person|"
    r"from (?:my |our )?(?:own )?(?:personal |direct |firsthand )?(?:observations?|experience)|"
    r"(?:in|against|from|using) the (?:original |signed |official )?(?:logs?|ledger|records?|receipts?|register|footage)))+$"
)
# Parse a truth predicate separately from the matrix verb. An established
# falsehood and a failure to establish truth have different meanings.
_TRUTH = re.compile(
    r" (?:is|was|proved to be) (true|correct|accurate|right|false|incorrect|untrue|wrong)$"
)
_CLAIM = re.compile(
    r"(?:(?:the |this |that |his |her |their |its )?(?:(?P<speaker>\w+)'s )?"
    r"(?:(?:whole|entire|exact|original|same|full|first|second|former|latter|last|third) )*"
    r"(?P<head>assertion|account|testimony|statement|story|claim|report|denial|"
    r"recollection|suspicion|memory|version|one))"
)
_EVENT = re.compile(
    r"(?:this |that |the |every )?(?:(?:whole|entire|same|exact|first|second|former|latter|last|third) )*"
    r"(?P<head>transaction|transfer|event|exchange|handover|dispatch|delivery|mailing|"
    r"sale|presentation|loan|gift|shipment|incident)"
)
# A restriction is accepted only if its entire payload can be checked against
# the candidate. Unknown names, items or counts cannot act as wildcards.
_NAMES = "|".join(map(re.escape, base.NAMES))
_ITEMS = "|".join(map(re.escape, base.ITEMS))
_COUNTS = "|".join(map(re.escape, base.COUNTS))
_RESTRICTIONS = re.compile(
    rf"(?: (?:about|of|concerning|involving|for) (?:the )?(?:(?:{_COUNTS}) )?(?:{_ITEMS}))?"
    rf"(?: (?:by|from) (?:{_NAMES}))?(?: to (?:{_NAMES}))?$"
)
_DIRECT_POST = re.compile(rf"({_NAMES}) post (both|{_COUNTS}) (?:envelopes|letters)")
_VERBS = {
    **frozen.NOMINAL,
    "gift": "give",
    "dispatch": "send",
    "shipment": "send",
    "post": "mail",
}


def _parse(words):
    clause = " ".join(words)
    if frozen.DOUBT.search(clause) or set(words) & base.QUOTES:
        return
    agent = _AGENT.match(clause)
    if not agent:
        return
    body = clause[agent.end() :]
    if agent["person"]:
        body = _PREPARATION.sub("", body)
    body = _MODIFIERS.sub("", body)
    direct = agent["person"] and frozen.OBSERVED.match(body)
    negative = frozen.REFUTED.match(body)
    bridge = direct or negative or frozen.AFFIRMED.match(body)
    if not bridge:
        return
    sign = -1 if negative else 1
    obj = _ADJUNCT.sub("", body[bridge.end() :].strip())
    truth = _TRUTH.search(obj)
    if truth:
        if direct or negative:
            return
        obj = obj[: truth.start()].removeprefix("that ")
        if truth[1] in {"false", "untrue", "incorrect", "wrong"}:
            sign = -1
    if not direct:
        obj = obj.removeprefix("the truth of ")
    if obj in {
        "that",
        "this",
        "it",
        "so",
        "the former",
        "the latter",
        "the first",
        "the second",
    }:
        return Evidence(sign, "event" if direct else "claim", "", None, obj)
    if obj in {
        "it happen",
        "that happen",
        "this happen",
        "it happened",
        "that it happened",
        "what happened",
        "the same thing",
    }:
        return Evidence(sign, "event", "", None, obj)
    claim = _CLAIM.match(obj)
    event = _EVENT.match(obj)
    match = claim or event
    if match and _RESTRICTIONS.fullmatch(obj[match.end() :]):
        head = match["head"]
        if claim and (
            direct
            or head == "one"
            and len(obj.split()) < 2
            or re.search(r"\b(?:by|from|to)\b", obj)
        ):
            return
        if event and truth:
            return
        kind = ("denial" if head == "denial" else "claim") if claim else "event"
        return Evidence(sign, kind, head, claim["speaker"] if claim else None, obj)
    if truth and (speaker := re.fullmatch(r"the (\w+)", obj)):
        return Evidence(sign, "claim", "", speaker[1], obj)
    if direct:
        if posted := _DIRECT_POST.fullmatch(obj):
            count = "two" if posted[2] == "both" else posted[2]
            return Evidence(
                sign, "event", "post", None, f"by {posted[1]} {count} letters"
            )
        if re.fullmatch(rf"all ({_COUNTS})", obj):
            return Evidence(sign, "event", "", None, obj)


def _bind(ev, indexes, trace, clauses):
    # Resolve before testing eligibility. An unlicensed alternative makes a
    # generic pronoun ambiguous even if only one candidate could be emitted.
    reference = ev.reference.split()
    if ev.speaker:
        if ev.speaker in base.NAMES or ev.speaker in base.ITEMS:
            return
        indexes = [
            i for i in indexes if ev.speaker in clauses[i].replace("'s", "").split()
        ]
    if ev.head in _VERBS:
        indexes = [i for i in indexes if trace[i]["frame"]["verb"] == _VERBS[ev.head]]
    i = frozen._target(indexes, trace, reference)
    if i is None:
        return
    negative = trace[i]["frame"]["negative"]
    # Confirming the physical transfer cannot corroborate a denial. Conversely
    # a denial noun cannot be silently attached to a positive proposition.
    if (ev.kind == "event" and negative) or (ev.kind == "denial" and not negative):
        return
    return i


def _eligible(words, clause, p, frame):
    return not (
        frozen.UNSAFE.search(frozen.CONDITIONAL_SOURCE.sub("", clause))
        or set(clause.split()) & base.QUOTES
        or frame["negative"]
        and (
            q65_source.QUALIFIED.search(clause) or q65c_source.RESTRICTED.search(clause)
        )
        or words[p] in base.PAST
        and not frame["negative"]
    )


def infer(model, text):
    trace = frozen.infer(model, text)
    tokens, words = q65_source._view(frozen._reported_gerunds(text))
    units, clauses, inline = {}, {}, {}
    eligible = set()
    for i, (m, (_, left, p, right, end)) in enumerate(
        zip(trace, base._windows(words), strict=True)
    ):
        frame = m["frame"]
        if not frame:
            continue
        units.setdefault(end, []).append(i)
        cut = max(
            (j + 1 for j in range(left, p) if words[j] in frozen.BREAK), default=left
        )
        clause = clauses[i] = " ".join(words[cut:right])
        old = m.pop("warrant", None)
        if old:
            # Restore the exact proposition before reconsidering any support.
            if old["sign"] < 0:
                frame["negative"] = not frame["negative"]
            q65b_source._limit(m, "unresolved-complement", text, tokens, left, right)
        if not old and (
            m["scope"] == "asserted"
            or not frozen.ATTRIBUTION.search(frozen.DOCUMENT.sub("", clause))
        ):
            continue
        if not _eligible(words, clause, p, frame):
            continue
        eligible.add(i)
        for j in range(p + 1, right):
            if (
                words[j] in {"but", "and", "yet", "—"}
                and tokens[j].start() >= m["span"][1]
                and _parse(words[j + 1 : right])
            ):
                inline[end] = (j + 1, words[j + 1 : right])
                break
    previous = None
    for end, indexes in units.items():
        if previous is not None and not set(words[previous + 1 : end]) & base.STOP:
            indexes = units[previous] + indexes
        previous = end
        if words[end : end + 1] == ["?"]:
            continue
        at, context = inline.get(end, (end + 1, frozen._followup(words, end)))
        ev = _parse(context)
        if not ev:
            continue
        i = _bind(ev, indexes, trace, clauses)
        if i not in eligible:
            continue
        m = trace[i]
        if ev.sign < 0:
            m["frame"]["negative"] = not m["frame"]["negative"]
        m["scope"] = "asserted"
        m.pop("limitation", None)
        m["warrant"] = {
            "span": [tokens[at].start(), tokens[at + len(context) - 1].end()],
            "sign": ev.sign,
            "verified": False,
        }
        eligible.remove(i)
    return trace
