"""Q65e. Bind a corroboration to the content of one attributed proposition.

The transfer parser, direct reading and temporal scopes remain Q65d recovery.
This additional grammar recognizes a speaker, evidence predicate and its entire
complement. No assertion here is independent verification or a menu override.
"""

import re
from typing import NamedTuple

import q65d_recovery as recovery
from q55b_generate import parse
from q65d_source import DOUBT, UNSAFE

fit = recovery.fit
train_texts = recovery.train_texts


def receipt(model):
    return {**recovery.receipt(model), "reader": "q65e-source"}


class Source(NamedTuple):
    owner: str
    action: str
    listener: str


# A bounded noun phrase cannot absorb a second predicate, source or negation.
_DET = r"(?:the|a|an|my|our|this|that|his|her|their)"
_NOUN = r"[a-z]+(?: [a-z]+){0,2}"
_NP = rf"{_DET} {_NOUN}"
_REPORT = (
    r"(?:account|assertion|statement|claim|testimony|story|report|version|"
    r"message|recollection|description|allegation|declaration|denial|explanation|summary)"
)
_SPEECH = (
    r"(?:said|says?|told|reported|stated|alleged|testified|recalled|wrote|"
    r"writes?|asserted|claimed|maintained|remembers|declared|insisted|insists|announced|explained)"
)
_PP = rf"(?:in|at|over|during|on|to) {_NP}"
_INTRO = re.compile(
    rf"(?:(?:{_PP}|over \w+)(?: to {_NP})?,? |i heard |it was )?"
    rf"{_DET} (?P<owner>{_NOUN})(?:'s (?:written )?{_REPORT})?"
    rf"(?: (?:{_PP}|on duty|of {_NP}))?(?: who)? "
    rf"(?P<action>{_SPEECH}|was|is)"
    rf"(?: (?:to )?(?P<listener>us|me|{_NP}))?"
    rf"(?: (?:{_PP}|under oath|in court|afterward))?(?: that|[,:])?"
)
_ACCORDING = re.compile(rf"according to {_DET} (?P<owner>{_NOUN}),?")
_FORBIDDEN = re.compile(
    r"\b(?:not|no|nor|and|or|but|except|only|merely|did|never|denied|denies|"
    r"pretended|asked|questioned|retracted|hypothetical|someone|else|unrelated|"
    r"other|different|rumou?r|speculation|former statement|probably|allegedly)\b"
)
_VERB = re.compile(rf"\b{_SPEECH}\b")


def _source(prefix):
    if DOUBT.search(prefix) or UNSAFE.search(prefix) or _FORBIDDEN.search(prefix):
        return
    if match := re.fullmatch(
        rf"(?:in|by) {_DET} (?P<owner>{_NOUN})'s {_REPORT},", prefix
    ):
        return Source(match["owner"], "", "")
    if match := _ACCORDING.fullmatch(prefix):
        return Source(match["owner"], "", "")
    m = _INTRO.fullmatch(prefix)
    if not m or len(_VERB.findall(prefix)) > 1:
        return
    if m["action"] in {"was", "is"} and not re.search(
        rf"'s {_REPORT} (?:is|was) that$", prefix
    ):
        return
    if _VERB.search(m["owner"]) or re.search(
        r"\b(?:was|were|is|are|has|had|been|who)\b", m["owner"]
    ):
        return
    owner = m["owner"].removesuffix(" on duty")
    listener = (m["listener"] or "").removesuffix(" that")
    return Source(owner, m["action"], listener)


# Documentary warrants and first-person conclusions are accepted locally.
# A preceding inspection alone cannot license a proposition.
_DOC = (
    rf"(?:(?:{_DET}|the [a-z]+'s) )?"
    r"(?:(?:official|corroborating|independent|separate|original|final|primary|archived|"
    r"transaction|shipping|dispatch|school|office|warehouse|inspection|shop|stock|sales?|daily|"
    r"surviving|itemized|dated|uncut|unedited|surveillance|photographic|time-stamped|case|signed|full|complete|security|camera|video|written|audit) ){0,3}"
    r"(?:records?|registers?|ledgers?|logs?|documents?|files?|books|receipts?|"
    r"inquiry|audit|audit trail|review|invoices?|daybook|archives?|exhibits?|investigation|footage|video|recordings?|paperwork|"
    r"evidence|findings|documentation|manifest|account|data|proof)"
    rf"(?: from {_NP})?"
)
_AUX = r"(?:(?:now|also|have|has|can|personally|directly|independently|conclusively|later|subsequently|fully|definitively|positively|explicitly) ){0,4}"
_CHECK = r"(?:check|examin|consult|inspect|review|audit)"
_METHOD = rf"(?:by|after) {_CHECK}e?ing {_DOC}"
_EVIDENCE = re.compile(
    rf"^(?:{_METHOD}, )?"
    rf"(?:(?:i|we) (?:{_AUX}(?:{_CHECK}e?d|went through) {_DOC}(?: myself)? and (?:i |we )?)?|{_DOC} )"
    rf"{_AUX}(?P<verb>{recovery._EVIDENCE}|attest|vouched for|corroborates?|"
    r"found|determined|ascertained|demonstrated|obtained|bears? out|"
    r"refuted|refutes?|disproved|disproves?) "
)
_BASIS = rf"(?:(?:from|against|using|in|with) (?:{_DOC}|personal knowledge|direct observation))"
_END = re.compile(
    rf"(?: (?:{_METHOD}|{_BASIS}|myself|in full|in every (?:detail|respect)|exactly as stated)){{1,2}}$"
)
_TRUTH = re.compile(
    r"(?P<statement>.+?) (?:was|is|to be|proved to be) "
    r"(?:(?:entirely|factually|completely|fully) )?"
    r"(?P<value>true|correct|accurate|right|truthful|false|incorrect|wrong)"
)
_CONTENT = re.compile(
    rf"(?:(?:the )?(?:truth|accuracy|truthfulness|validity|contents?|substance|every detail) of )?"
    rf"(?:(?:the|this|that) )?(?:(?:(?:my|our) )?(?P<owner>{_NOUN})'s )?"
    rf"(?:(?:full|written|original|entire|signed|verbal) )?(?P<head>{_REPORT})"
    r"(?: of (?:events|the transaction))?"
)
_WHAT = re.compile(
    rf"what {_DET} (?P<owner>{_NOUN}) (?P<action>{_SPEECH})(?: (?P<listener>us|me|{_NP}))?"
)
_HONEST = re.compile(
    rf"{_DET} (?P<owner>{_NOUN}) (?:spoke truthfully|was telling the truth|got the facts right|"
    rf"told (?P<listener>us|me|{_NP}) the truth|gave (?:{_NP} )?a truthful account)"
)


def _matches(source, owner):
    # The same role head can abbreviate a longer name only if it is unique.
    if not owner:
        return True
    return (owner == source.owner or owner == source.owner.split()[-1]) and (
        owner not in source.listener.split()
        and not source.listener.endswith(" " + owner)
    )


def _meaning(source, body, negative):
    """Return +1, −1, or zero for an unresolved or non-propositional object."""
    truth = _TRUTH.fullmatch(body)
    if truth:
        body = truth["statement"]
    sign = -1 if truth and truth["value"] in {"false", "incorrect", "wrong"} else 1
    if m := _CONTENT.fullmatch(body):
        if m["head"] == "denial" and not negative:
            return 0
        return sign if _matches(source, m["owner"]) else 0
    if m := _WHAT.fullmatch(body):
        compatible = {m["action"], source.action} <= {"said", "say", "says", "told"}
        if (m["action"] != source.action and not compatible) or (
            m["listener"] and m["listener"] != source.listener
        ):
            return 0
        return sign if _matches(source, m["owner"]) else 0
    if m := _HONEST.fullmatch(body):
        if m["listener"] and m["listener"] != source.listener:
            return 0
        return sign if _matches(source, m["owner"]) else 0
    if (
        truth
        and truth["value"] in {"right", "correct", "wrong", "truthful"}
        and (m := re.fullmatch(rf"{_DET} (?P<owner>{_NOUN})", body))
    ):
        return sign if _matches(source, m["owner"]) else 0
    return 0


def _support(source, follow, negative):
    if DOUBT.search(follow) or UNSAFE.search(follow) or len(follow) > 320:
        return 0
    if compared := re.fullmatch(
        rf"(?:i|we) compared (.+?) (?:with|against) {_DOC} and (?:verified|confirmed|found) it (?:was |to be )?(?:true|correct|accurate)",
        follow,
    ):
        return _meaning(source, compared[1], negative)
    if checked := re.fullmatch(
        r"(?:i|we) checked (.+?) and found it (?:was |to be )?(?:true|correct|accurate)",
        follow,
    ):
        return _meaning(source, checked[1], negative)
    if not (marker := _EVIDENCE.match(follow)):
        return 0
    body = _END.sub("", follow[marker.end() :])
    body = re.sub(rf"^{_BASIS} ", "", body)
    if marker["verb"] in {"found", "obtained"}:
        proof = re.match(
            r"(?:direct |independent |conclusive )?(?:evidence|proof) (?:of |that )",
            body,
        )
        if proof:
            body = body[proof.end() :]
        elif not _TRUTH.fullmatch(body):
            return 0
    body = body.removeprefix("that ").removeprefix("exactly ")
    body = re.sub(r" and found it (?:was |to be )?(?:accurate|correct|true)$", "", body)
    sign = _meaning(source, body, negative)
    if marker["verb"].startswith(("refut", "disprov")):
        return -1 if sign == 1 and not _TRUTH.fullmatch(body) else 0
    return sign


def infer(model, text):
    trace = recovery.infer(model, text)
    if not trace or not trace[0]["frame"] or any(m["frame"] for m in trace[1:]):
        return trace
    m = trace[0]
    if m["scope"] == "asserted" and "warrant" not in m:
        return trace
    a, b = m["span"]
    frame = parse(text[a:b] + ".")
    if not frame:
        return trace
    prefix = text[:a].strip().lower().replace("’", "'")
    suffix = text[b:]
    if prefix.endswith(('"', "“")):
        closing = '"' if prefix[-1] == '"' else "”"
        if suffix.startswith("." + closing):
            prefix = prefix[:-1].rstrip()
            suffix = suffix[:1] + " " + suffix[2:]
        elif len(prefix) == 1 and suffix.startswith("," + closing) and "." in suffix:
            # A sentence-initial quotation can be followed by an inverted attribution.
            stop = suffix.index(".")
            prefix = suffix[2:stop].strip().lower()
            if inverted := re.fullmatch(rf"({_SPEECH}) ({_NP})", prefix):
                prefix = inverted[2] + " " + inverted[1]
            b += stop
            suffix = suffix[stop:]
        else:
            return trace
    tail = re.fullmatch(r"\.\s+([^.!?;]+)\.", suffix)
    if not tail or len(prefix) > 200:
        return trace
    source = _source(prefix)
    follow = tail[1].lower().replace("’", "'")
    # A prior warrant may have matched a name anywhere in the introduction,
    # including the listener. Reject explicit conflicts even on inherited links.
    if "warrant" in m:
        owners = re.findall(rf"\b([a-z]+)'s (?:written )?{_REPORT}\b", follow)
        owners.extend(
            re.findall(
                r"\bthe ([a-z]+) (?:was telling the truth|spoke truthfully|told (?:me|us) the truth)",
                follow,
            )
        )
        rejected = bool(
            re.search(rf"\b(?:my|our) {_REPORT}\b", follow)
            or re.search(
                r"\b(?:never|not|neither|nor|didn't|couldn't|was told|were told)\b",
                prefix,
            )
            or (_VERB.search(prefix) and re.search(r"\b(?:and|or)\b", prefix))
            or any(not source or not _matches(source, owner) for owner in owners)
        )
        if rejected:
            m.update(scope="defer", frame=frame)
            m.pop("warrant")
        return trace
    if not source:
        return trace
    sign = _support(source, follow, frame["negative"])
    if sign:
        if sign < 0:
            frame["negative"] = not frame["negative"]
        m.update(
            scope="asserted",
            frame=frame,
            warrant={
                "span": [b + tail.start(1), b + tail.end(1)],
                "sign": sign,
                "verified": False,
            },
        )
        m.pop("limitation", None)
    return trace
