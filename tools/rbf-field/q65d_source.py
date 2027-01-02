"""Q65d. Link explicit evidence to an attributed transfer within one report.

The unit is a proposition with its own source span and polarity. A deferred
attribution can become an unverified proposal only with a unique antecedent
and a separate warrant. Membership in the original span menu remains required.
"""

import re

import q64b_bind as base
import q65_source
import q65b_source
import q65c_evidence as prior
import q65c_source
from q65_caution import AFFIRM, BREAK, COORD

fit = prior.fit
train_texts = q65c_source.train_texts

ATTRIBUTION = re.compile(
    r"\b(?:say(?:s|ing)?|said|think(?:s|ing)?|thought|believ\w*|guess\w*|"
    r"suppos\w*|suspect\w*|reckon\w*|insist\w*|assert\w*|maintain\w*|"
    r"contend\w*|alleg\w*|conjectur\w*|speculat\w*|claim\w*|recollect\w*|"
    r"rumou?r\w*|hearsay|opinion|guess|reput\w*|purport\w*|convinced|impression|"
    r"whisper\w*|predict\w*|suggest\w*|surmise\w*|infer\w*|"
    r"reportedly|reports|reported|reporting|tell(?:s|ing)?|told|testifi\w*|"
    r"testimony|assertion|gossip|story|hunch|on (?:the |his |her |their )?word|"
    r"hear(?:s|ing)?|heard|recall\w*|account(?:s)?|version|by all accounts|"
    r"as (?:far as|i understand)|in (?:the|my|our|his|her|their) (?:view|opinion)|"
    r"according to|word has it|if (?:the )?\w+ is (?:right|correct))\b"
)
DOCUMENT = re.compile(
    r"\b(?:according to (?:the )?(?:signed |official |original )?"
    r"(?:ledger|records?|logs?|register|receipt|invoice|tally|archive)|"
    r"(?:entry|log|register|ledger|records?|receipt|file) (?:says?|said|reports))\b"
)
# Intervention is confined to reported propositions with an exact, supported
# event. Do not project hypothetical or restricted propositions into facts.
UNSAFE = re.compile(
    r"\b(?:unless|whether|perhaps|probably|maybe|might|may|would|should|could|"
    r"will|must|possibly|if|imagine|or else|had to|wants?|plans?|"
    r"hopes?|promis\w*|scheduled|asked|intends?|propos\w*|failed to|"
    r"uncertain|hypothetical|supposing|assuming|approximately|at (?:most|least)(?! in )|"
    r"more than|less than|about (?:\d+|two|three|four|five|six|seven|eight|nine|ten|eleven))\b"
)
CONDITIONAL_SOURCE = re.compile(
    r"\bif (?:the )?(?:[\w']+ ){1,3}is (?:right|correct|accurate)\b"
)
DOUBT = re.compile(
    r"\b(?:no|not|never|nothing|\w+n't|cannot|unable|without|lack\w*|yet to|failed|"
    r"if|unless|whether|might|may|could|should|would|will|must|intend\w*|"
    r"plan\w*|need\w*|assum\w*|uncertain|unsure|unconfirmed|unverified|"
    r"indirect\w*|secondhand|apparently|perhaps|probably|maybe|hope\w*|"
    r"denied knowledge|only heard|rumou?r\w*|speculat\w*|someone else|"
    r"something else|another|different|other|unrelated|wrong person|fabricated|forged|untrue|inaccurate|fictitious|retracted|mistaken|doubts?)\b"
)
AFFIRMED = re.compile(
    r"\b(?:confirm(?:s|ed)?|verif(?:y|ies|ied)|corroborat(?:e|es|ed)|"
    r"vouch(?:ed)? for|support(?:s|ed)?|certif(?:y|ies|ied)|establish(?:es|ed)?|"
    r"substantiate[ds]?|prove[ds]?|attest(?:ed)? to|bears? out|"
    r"back(?:s|ed)? up|authenticate[ds]?)\b"
)
OBSERVED = re.compile(r"\b(?:saw|witnessed|watched|observed)\b")
REFUTED = re.compile(
    r"\b(?:refut(?:e|es|ed)|disprov(?:e|es|ed)|contradict(?:s|ed)?|"
    r"ruled? out|den(?:y|ied)|(?:was|is) (?:false|incorrect))\b"
)
# A first person or independent documentary source can warrant a proposition.
# A bare report of someone else's opinion cannot.
WITNESS = re.compile(
    r"^(?:(?:later|subsequently|afterwards|finally|independently|personally|"
    r"however|but|and|in fact|since then|yesterday|today|in contrast) (?:, )?)*"
    r"(?:i|we)\b"
)
RECORD = re.compile(
    r"^(?:the |an? |our |my )?(?:(?:new|signed|official|original|independent|"
    r"actual|dated|complete|subsequent|final|security|archived|audited|video) )*"
    r"(?:records?|receipts?|footage|logs?|audit|register|ledger|evidence|"
    r"manifest|documentation|invoice|video|recording|camera|transcript)\b"
)
ORDINAL = re.compile(
    r"\b(first|former|second|latter|last|third)(?: (?:one|event|account|report|"
    r"transfer|statement|assertion|claim|transaction|incident|part|story)\b|$)"
)
ORDER = {"first": 0, "former": 0, "second": 1, "latter": 1, "last": -1, "third": 2}
NOMINAL = {"loan": "lend", "sale": "sell", "mailing": "mail", "presentation": "show"}


def receipt(model):
    return {**q65c_source.receipt(model), "reader": "q65d-source"}


def _support(words):
    """Signed support for the proposition. Zero means no licensed update."""
    clause = " ".join(words)
    if DOUBT.search(clause) or set(words) & base.QUOTES:
        return 0
    witness = WITNESS.search(clause)
    if not witness and not RECORD.search(clause):
        return 0
    positive = AFFIRMED.search(clause)
    negative = REFUTED.search(clause)
    direct = witness and OBSERVED.search(clause)
    marker = positive or negative or direct
    if not marker or (positive and negative):
        return 0
    if re.search(
        r"\b(?:heard|said|think|believe|told|suspect|tried|attempted|asked|was asked|was told|am told|wanted|pretend|wish|trying|merely read)\b",
        clause[: marker.start()],
    ):
        return 0
    if re.search(
        r"\b(?:saying|claiming|rumou?r|testimony|existence|signature|address|spelling|date|weather|rain|payment|balance|attendance|appointment|meeting)\b",
        clause[marker.end() :],
    ):
        return 0
    # A generic verb such as "saw" cannot endorse an arbitrary complement.
    event = re.search(
        r"\b(?:it|that|this|so|one|first|second|former|latter|both|transaction|"
        r"claim|statement|account|report|story|assertion|denial|memory|"
        r"recollection|suspicion|transfer|event|exchange|handover|dispatch|"
        r"delivery|mailing|sale|presentation|loan|gift|shipment|post|"
        r"what happened|same thing|all \w+|entire process|is right|is correct)\b",
        clause[marker.end() :],
    )
    if (
        direct
        and not (positive or negative)
        and re.search(
            r"\b(?:report|claim|statement|account|story|assertion|receipt|paperwork|invoice|document|record|ledger|signature)\b",
            clause[marker.end() :],
        )
    ):
        return 0
    if not event and not (set(words) & set(base.ITEMS)):
        return 0
    if re.search(
        r"\bthat (?:someone|they|he|she|we|i) (?:said|claimed|spoke|was|heard)\b",
        clause[marker.end() :],
    ):
        return 0
    return -1 if negative else 1


def _target(indexes, trace, words):
    """Intersect referential constraints. Never break a tie by proximity."""
    ids = list(indexes)
    ordinal = ORDINAL.findall(" ".join(words))
    if ordinal:
        if len(ordinal) != 1 or len(ids) < 2:
            return
        pos = ORDER[ordinal[0]]
        if pos >= len(ids):
            return
        ids = [ids[pos]]
    names = {base.NAMES[w] for w in words if w in base.NAMES}
    sender = {
        base.NAMES[w]
        for j, w in enumerate(words)
        if j and words[j - 1] in {"by", "from"} and w in base.NAMES
    }
    recipient = {
        base.NAMES[w]
        for j, w in enumerate(words)
        if j and words[j - 1] == "to" and w in base.NAMES
    }
    if any(w.isdecimal() and w not in base.COUNTS for w in words):
        return
    counts = {base.COUNTS[w] for w in words if w in base.COUNTS}
    items = set(words) & set(base.ITEMS)
    verbs = {NOMINAL[w] for w in words if w in NOMINAL}
    if not (ordinal or names or counts or items or verbs) and len(ids) != 1:
        return
    candidates = []
    for i in ids:
        f = trace[i]["frame"]
        if (
            f
            and names <= {f["actor"], f["recipient"]}
            and sender <= {f["actor"]}
            and recipient <= {f["recipient"]}
            and counts <= {f["count"]}
            and items <= {f["item"]}
            and verbs <= {f["verb"]}
        ):
            candidates.append(i)
    if len(candidates) == 1:
        return candidates[0]


def _followup(words, end):
    if end >= len(words) or words[end] not in {".", ";"}:
        return []
    start = end + 1
    stop = next(
        (j for j in range(start, len(words)) if words[j] in base.STOP), len(words)
    )
    clause = words[start:stop]
    if words[stop : stop + 1] == ["?"] or set(clause) & set(base.VERBS):
        return []
    return clause


GERUNDS = {
    "giving": "gave",
    "lending": "lent",
    "selling": "sold",
    "showing": "showed",
    "mailing": "mailed",
    "sending": "sent",
}


def _reported_gerunds(text):
    # Normalize "reports A giving B ..." for the frozen argument parser.
    # Space padding keeps every participant and payload offset unchanged.
    tokens, words = base._tokens(text)
    start = 0
    out = list(text)
    for i, w in enumerate(words):
        if w in base.STOP:
            start = i + 1
        if (
            w in GERUNDS
            and i > start
            and words[i - 1] in base.NAMES
            and ATTRIBUTION.search(" ".join(words[start : i - 1]))
        ):
            a, b = tokens[i].span()
            out[a:b] = GERUNDS[w].ljust(b - a)
    return "".join(out)


def infer(model, text):
    """Read one report, retaining original mention and warrant offsets."""
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("expected report of up to 4096 characters")
    normalized = _reported_gerunds(text)
    trace = prior.infer(model, normalized)
    tokens, words = q65_source._view(normalized)
    if text != normalized:
        for m in trace:
            if "limitation" in m:
                a, b = m["limitation"]["span"]
                m["limitation"]["text"] = text[a:b]
    units = {}
    inline = {}
    eligible = set()
    pending = False
    previous = None
    for i, (m, (start, left, p, right, end)) in enumerate(
        zip(trace, base._windows(words), strict=True)
    ):
        if m["frame"] is None:
            continue
        units.setdefault(end, []).append(i)
        cut = max((j + 1 for j in range(left, p) if words[j] in BREAK), default=left)
        clause = " ".join(words[cut:right])
        pending = bool(
            ATTRIBUTION.search(DOCUMENT.sub("", clause))
            or (
                pending
                and previous == start
                and cut == left
                and words[left] in COORD
                and not AFFIRM.search(clause)
            )
        )
        previous = start
        if not pending:
            continue
        if m["scope"] == "asserted":
            q65b_source._limit(m, "attributed", text, tokens, left, right)
        f = m["frame"]
        if (
            UNSAFE.search(CONDITIONAL_SOURCE.sub("", clause))
            or set(words[cut:right]) & base.QUOTES
            or (
                f["negative"]
                and (
                    q65_source.QUALIFIED.search(clause)
                    or q65c_source.RESTRICTED.search(clause)
                )
            )
            or words[p] in base.PAST
            and not f["negative"]
        ):
            continue
        eligible.add(i)
        # An independent coordinated narrator can also warrant the clause.
        for j in range(p + 1, right):
            if (
                words[j] in {"but", "and", "yet", "—"}
                and tokens[j].start() >= m["span"][1]
                and _support(words[j + 1 : right])
            ):
                inline[end] = (j + 1, words[j + 1 : right])
                break
    prior_end = None
    for end, indexes in units.items():
        previous_end = prior_end
        prior_end = end
        at, clause = inline.get(end, (end + 1, _followup(words, end)))
        if end < len(words) and words[end] == "?":
            continue
        support = _support(clause)
        if not support:
            continue
        # A bare pronoun cannot select between two adjacent propositions.
        if (
            previous_end is not None
            and not set(words[previous_end + 1 : end]) & base.STOP
        ):
            indexes = units[previous_end] + indexes
        i = _target(indexes, trace, clause)
        if i is None or i not in eligible:
            continue
        m = trace[i]
        if m["frame"]["negative"] and not (
            AFFIRMED.search(" ".join(clause)) or support < 0
        ):
            continue
        if support < 0:
            m["frame"]["negative"] = not m["frame"]["negative"]
        m["scope"] = "asserted"
        m.pop("limitation", None)
        m["warrant"] = {
            "span": [tokens[at].start(), tokens[at + len(clause) - 1].end()],
            "sign": support,
            "verified": False,
        }
    return trace
