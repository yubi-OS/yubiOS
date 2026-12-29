"""Opt-in Q65d source diagnostic. Explicit matrix scope and temporal anchors.

A recovered proposal is source-local. In particular a dated denial is usable
only within that time context. The six-field projection loses the date and is
not by itself evidence against the transfer at another time.
"""

import re

import q64b_bind as base
import q65_source
import q65d_complement as comp
import q65d_source as frozen

fit = comp.fit
train_texts = comp.train_texts


def receipt(model):
    return {**comp.receipt(model), "reader": "q65d-recovery"}


# Distinguish a temporal demonstrative ("that day") from a complementizer.
# Check both sides of an exact Q64b argument span, never discard a suffix.
_TIME = re.compile(
    r"(?:(?:earlier|later|during|at|before|after|on|in|by|until) )?"
    r"(?:(?:the|that|this|last|next|a) )?(?:(?:same|following|previous|next|last|early|late) )?"
    r"(?:dawn|dusk|noon|midnight|today|yesterday|(?:mon|tues|wednes|thurs|fri|satur|sun)day|"
    r"(?:(?:morning|afternoon|evening|night|day|week|month|year|spring|summer|autumn|winter)"
    r"(?: session| shift| meeting)?|session|shift|meeting|auction|ceremony|debate|hearing|trial|weekend)"
    r"(?: began| ended| opened| closed)?)"
)
_RESOURCE = (
    r"(?:(?:the|an?|our|my|another) )?"
    r"(?:(?:closing|evening|morning|daily|original|official|signed|documentary|"
    r"independent|second|later|outside|separate|own|photographic|video|camera|"
    r"unedited|security|archived|full|complete|timestamped|subsequent|final|dispatch|"
    r"shipping|postal|set of) )*"
    r"(?:documents?|recordings?|records?|registers?|logs?|daybook|ledgers?|inspections?|"
    r"inquiry|investigation|evidence|findings|footage|video|tape|file|paperwork|audit|"
    r"review|examination|check|receipts?|manifest|reports?)"
)
_BASIS = rf"(?:(?:from|using|against|in) (?:{_RESOURCE}|(?:my |our )?(?:direct|firsthand|personal) observations?))"
_EVIDENCE = (
    r"(?:confirm(?:ed|s)?|corroborat(?:e|ed|es)|demonstrat(?:e|ed|es)|"
    r"verif(?:y|ied|ies)|establish(?:ed|es)?|prov(?:e|ed|es)|show(?:ed|s)?|"
    r"reveal(?:ed|s)?|"
    r"substantiate[ds]?|know|knew|certif(?:y|ies|ied)|attest to|vouch for)"
)
_AUX = r"(?:(?:has|have|had|also|personally|independently|conclusively|directly|subsequently|later|now) )*"
_MATRIX = re.compile(
    rf"(?:(?:{_RESOURCE}|(?:i|we)(?: can)?) {_AUX}{_EVIDENCE}(?: {_BASIS})?"
    r"|it (?:is|was) (?:true|clear|certain|undisputed)"
    r"|the (?:(?:main|principal|central|key) )?fact(?: of the (?:matter|case))? (?:is|was)"
    r"|there (?:is|was) (?:also )?no (?:reasonable )?doubt) that"
)
_DISCUSSION = re.compile(
    r"(?:while|during) (?:[\w']+ ){1,8}(?:whether|how) to (?:give|send|show|mail|sell|lend) (?:\w+ ){0,3}\w+ ,"
)


def _recover(text, m, before, after, inherited):
    path = None
    if _MATRIX.fullmatch(before):
        path = "endorsement"
    elif inherited and before in {"and that", "and also that", "and"}:
        path = "coordinated"
    elif (
        _TIME.fullmatch(before.removesuffix(" ,"))
        or before == ""
        and after
        and _TIME.fullmatch(after)
    ):
        path = "temporal"
    elif _DISCUSSION.fullmatch(before) and not re.search(
        r"\b(?:if|unless|might|would|rumou?r|claim\w*|said)\b", before
    ):
        path = "background"
    elif before == "to" and _TIME.fullmatch(after):
        path = "temporal"
    if not path or after and not _TIME.fullmatch(after):
        return
    a, b = m["span"]
    _, words = base._tokens(text[a:b])
    core = " ".join(words)
    if (
        q65_source.UNCOMMITTED.search(core)
        or q65_source.QUALIFIED.search(core)
        or frozen.UNSAFE.search(core)
        or frozen.ATTRIBUTION.search(core)
        or set(words) & base.QUOTES
        or len(list(base._predicates(words))) != 1
        or re.search(
            r"\b(?:only|merely|exactly|just|almost|around|some|via|officially|voluntarily|secretly|nearly|fewer|roughly|already|yet)\b",
            core,
        )
    ):
        return
    return path


def _direct(model, text, trace):
    # For a deferred proposal, align the original span AND all six fields. Sharing a verb is
    # insufficient, and a Q64b assertion alone never authorizes a recovery.
    asserted = {
        tuple(m["span"]): m["frame"]
        for m in base.infer(model, text)
        if m["frame"] and m["scope"] == "asserted"
    }
    tokens, words = base._tokens(text)
    last = None
    for m in trace:
        a, b = m["span"]
        start = max(
            (
                i + 1
                for i, w in enumerate(words)
                if tokens[i].end() <= a and w in base.STOP
            ),
            default=0,
        )
        end = next(
            (
                i
                for i in range(start, len(words))
                if tokens[i].start() >= b and words[i] in base.STOP
            ),
            len(words),
        )
        if not m["frame"] or words[end : end + 1] == ["?"]:
            last = None
            continue
        left = next(i for i in range(start, end) if tokens[i].end() > a)
        right = next((i for i in range(left, end) if tokens[i].start() >= b), end)
        inherited = last is not None and last[0] == start
        begin = last[1] if inherited else start
        before = " ".join(words[begin:left])
        after = " ".join(words[right:end])
        if m["scope"] == "asserted":
            # "None of the N objects" negates the transfer of this set.
            # Keep that set in scope even though the parser starts at N.
            if (
                before in {"none of the", "none of those", "none of these"}
                and words[left] in base.COUNTS
                and not after
                and not m["frame"]["negative"]
                and asserted.get((a, b)) == m["frame"]
            ):
                m["frame"]["negative"] = True
                m["context"] = {
                    "span": [tokens[start].start(), tokens[end - 1].end()],
                    "kind": "quantified-denial",
                    "verified": False,
                    "source_local": True,
                }
            last = (start, right) if _MATRIX.fullmatch(before) else None
            continue
        last = None
        if asserted.get((a, b)) != m["frame"]:
            continue
        path = _recover(text, m, before, after, inherited)
        if not path:
            continue
        m["scope"] = "asserted"
        m.pop("limitation", None)
        m["context"] = {
            "span": [tokens[start].start(), tokens[end - 1].end()],
            "kind": path,
            "verified": False,
            "source_local": True,
        }
        if path in {"endorsement", "coordinated"}:
            last = (start, right)


# A second subject can attest to the proposition. Matrix head, adjuncts and
# complement must all parse. Qualifying only a report's existence is insufficient.
_PERSON = r"(?:(?:an?|the|another) )?(?:(?:second|independent|outside) )?(?:eyewitness|witness|auditor|source|investigators?|committee|panel)"
_CHECK = r"(?:examining|reviewing|inspecting|checking)"
_AUTHORITY = re.compile(
    rf"^(?:after {_CHECK} {_RESOURCE} , |as (?:the|an?) (?:observer|witness)(?: on duty)? , )?"
    rf"(?:(?:{_RESOURCE})(?: of {_RESOURCE})?|{_PERSON}|(?:i|we)(?: can)?) "
    rf"(?:(?:personally )?(?:checked|inspected|examined|reviewed|observed) "
    rf"(?:{_RESOURCE}|the entire (?:event|episode|transaction))(?: myself)? and (?:can )?)?"
    rf"{_AUX}(?P<verb>{_EVIDENCE})(?: {_BASIS})? "
)
_END = re.compile(
    rf"(?: (?:myself|in full|in every (?:respect|detail)|exactly as (?:given|stated)|"
    rf"after {_CHECK} {_RESOURCE}|{_BASIS}))+$"
)
_REPORT = re.compile(
    r"(?:(?:the|this|that) )?(?:(?P<owner>\w+)'s )?"
    r"(?:allegation|claim|statement|assertion|account|description|version|story|testimony|report|denial)"
    r"(?: of events)?(?: itself)?(?: in the (?P<medium>notice|memo|note|report|letter))?"
)
_SPEECH = re.compile(
    r"what the (\w+) ((?:said|wrote|reported|testified|claimed)|told (?:the \w+|us|me))"
)
_TRUTHFUL = re.compile(
    r"the (\w+) (?:was telling the truth|spoke truthfully(?: about this matter)?|told (?:the \w+|us|me) the truth)"
)
_REPORTING = re.compile(r"\b(?:stated|wrote|writes|states|testified|testifies)\b")


def _object(words, source, negative):
    clause = " ".join(words)
    marker = _AUTHORITY.match(clause)
    # "Another" may distinguish the witness but must never change the object.
    if (
        not marker
        or frozen.DOUBT.search(clause.removeprefix("another "))
        or set(words) & base.QUOTES
    ):
        return
    body = _END.sub("", clause[marker.end() :])
    if match := _TRUTHFUL.fullmatch(body.removeprefix("that ")):
        return match[1] in source
    truth = re.search(r" (?:was|is|as) (?:accurate|true|truthful|correct)$", body)
    if truth:
        body = body[: truth.start()].removeprefix("that ")
    body = re.sub(r"^(?:the truth of|the content of|every detail of) ", "", body)
    if body in {"it", "this", "that"}:
        return True
    if match := _SPEECH.fullmatch(body):
        return match[1] in source and match[2] in " ".join(source)
    if match := _REPORT.fullmatch(body):
        if "denial" in body and not negative:
            return
        return all(
            not focus
            or (focus not in base.NAMES and focus not in base.ITEMS and focus in source)
            for focus in match.groups()
        )


def _warrants(text, trace):
    tokens, words = q65_source._view(frozen._reported_gerunds(text))
    for m, (start, left, p, right, end) in zip(
        trace, base._windows(words), strict=True
    ):
        f = m["frame"]
        if (
            not f
            or m["scope"] == "asserted"
            or words[end : end + 1] not in (["."], [";"])
        ):
            continue
        # Keep a single, unambiguous antecedent. The prior reader already
        # handles resolved ordinal or payload references among multiple events.
        if (
            left != start
            or right != end
            or start
            and list(base._predicates(words[:start]))
        ):
            continue
        src = words[left:right]
        clause = " ".join(src)
        if not (frozen.ATTRIBUTION.search(clause) or _REPORTING.search(clause)):
            continue
        if not comp._eligible(words, clause, p, f):
            continue
        stop = next(
            (i for i in range(end + 1, len(words)) if words[i] in base.STOP), len(words)
        )
        # The complete complement parser consumes all tokens. This lets
        # "as given" modify a statement without adding a second transfer.
        if words[stop : stop + 1] == ["?"]:
            continue
        if _object(words[end + 1 : stop], src, f["negative"]):
            m["scope"] = "asserted"
            m.pop("limitation", None)
            m["warrant"] = {
                "span": [tokens[end + 1].start(), tokens[stop - 1].end()],
                "sign": 1,
                "verified": False,
            }


def infer(model, text):
    trace = comp.infer(model, text)
    _direct(model, text, trace)
    _warrants(text, trace)
    return trace
