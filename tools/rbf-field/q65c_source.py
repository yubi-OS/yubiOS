"""Q65c. Scope operators on the original sentence, before span acquisition.

A transfer, evidence for it and an attributed proposition have different
commitments. Absent support does not reverse a transfer. Keep the Q64b heads,
Q65b roles and offsets. Every extra veto retains the unverified source window.
"""

import re

import q64b_bind as base
import q65_caution as caution
import q65_source
import q65b_evidence as evidence
import q65b_source as source

fit = source.fit
train_texts = source.train_texts


def receipt(model):
    return {**source.receipt(model), "reader": "q65c-source"}


# Resolve positive idioms *before* the lexical doubt veto. Only mask within a
# predicate window, retaining token boundaries. A higher negation survives.
CERTAIN = re.compile(
    r"\b(?:(?:leaves?|left|there is|there was|have|has|had) no (?:room for |reasonable )?doubt|"
    r"(?:beyond|without) (?:any |all |a |reasonable )?(?:dispute|doubt|question)|"
    r"(?:no one|nobody) (?:disputes?|questions?|doubts?|contests?)) (?=that\b)"
)
NEGATOR = re.compile(r"\b(?:not|never|no|hardly|neither|\w+n't|cannot)\b")
# Nominal propositions can straddle an entire transfer. Look at both
# boundaries, including a postponed judgment on a subject clause.
STATUS = re.compile(
    rf"\b(?:is|was|are|were|has been|had been|remain\w*|seem\w*|proved|turned out to be) "
    rf"(?:(?:as yet|still|merely|only|quite|entirely|plainly|yet|a|an|too|just) ){{0,4}}"
    rf"(?:{evidence.WEAK}|missing|unavailable|unfounded|unconvincing|unresolved|"
    r"not (?:true|proven|established|confirmed|verified|supported|known|demonstrated|certain)|"
    r"far from (?:certain|clear|proven)|in (?:dispute|doubt)|open to (?:debate|doubt)|"
    r"speculation|conjecture|fiction|hypothesis|hearsay|doubtful|contested|retracted|"
    r"withdrawn|mistaken|refuted|contradicted|discredited|rejected|unfounded|prediction|incorrect|mistake|guess|assumption|allegation|"
    r"unsupported|unsubstantiated|unproven|unproved|unconfirmed|undetermined|unverified)\b|"
    r"\b(?:lacks?|lacked|needs?|requires?|awaits?|awaited|without) (?:any |further |independent )?"
    r"(?:confirmation|verification|support|proof|evidence|corroboration)\b"
)
WITHHELD = re.compile(
    r"\b(?:short of (?:a |any )?(?:conclu\w*|find\w*|confirm\w*|prov\w*|"
    r"establish\w*|say\w*|declar\w*|assert\w*|decid\w*|determin\w*|verif\w*)|"
    r"(?:declin\w*|refus\w*|fail\w*|reluctant|unwilling|unable|premature|impossible|"
    r"too early|too soon|no way|not enough|hesitat\w*) to|"
    r"(?:refrain\w*|prevent\w*|preclud\w*) from|"
    r"(?:zero|no|little|insufficient|scant|weak|inadequate|without|lacks?) (?:\w+ ){0,3}"
    r"(?:reason|grounds?|basis|indication|sign|assurance|confidence|consensus|case|trace|"
    r"support|documentation|testimony|proof|confirmation|evidence|witness\w*)|"
    r"(?:not|never|neither|\w+n't|cannot|nobody|nothing|no one) (?:\w+ ){0,4}"
    r"(?:show\w*|certif\w*|settle\w*|support\w*|attest\w*|warrant\w*|endors\w*|"
    r"determin\w*|affirm\w*|conclud\w*|find\w*|settled|deny|accept\w*|agrees?|disprove\w*|"
    r"verif\w*|confirm\w*|establish\w*|prov\w*|demonstrat\w*|certain|substantiate\w*)|"
    r"not (?:the case|a fact)|(?:false|inaccurate|wrong|misleading|premature) (?:to|that)|"
    r"(?:retract\w*|recant\w*|refut\w*|denied|denies|reject\w*|debunk\w*|disprov\w*|"
    r"disavow\w*|withdraw\w*|withdrew|repudiat\w*|declin\w*|contradict\w*) (?:\w+ ){0,4}that)\b"
)
INDIRECT = re.compile(
    r"\b(?:ought to|had better|is to|was to|were to|have to|has to|had to|"
    r"oblig\w*|requir\w*|scheduled|expect\w* (?:to|that)|ordered|requested|instruct\w*|"
    r"permitted|advised|directed|urged|promised|pledged|agreed to|wished|wanted|"
    r"aimed|attempted|tried|meant to|due to|bound to|on condition|"
    r"anticipated|projected|predicted|forecast\w*|presum\w*|purport\w*|"
    r"(?:under|in) (?:a |the )?(?:draft|proposal|scenario|simulation)|"
    r"(?:account|story|assertion|suggestion|assumption|impression|denial|contention|"
    r"allegation|testimony|statement|message|hearsay|whisper|report|version|premise) that|"
    r"(?:testifi\w*|assert\w*|wrote|writes?|maintain\w*|contend\w*|recalled|"
    r"heard|hears?|think\w*|thought|hint\w*|impli\w*|suspect\w*|assum\w*|"
    r"reasoned|estim\w*|guessed|argue\w*|tell\w*|told|(?<!entry )(?<!ledger )(?<!record )state[ds]|announced) that|"
    r"allegedly|supposedly|by (?:his|her|their) account|(?:(?:the|an?) )?"
    r"(?:witness|observer|source|clerk|spokesperson) (?:reports?|recalls?|testif\w*|says?|said)|"
    r"word (?:is|was)|legend has it|by (?:one|some|all) accounts?|"
    r"according to (?!the (?:\w+ ){0,2}(?:ledger|records?|logs?|register|receipt|invoice|tally|archive)\b))"
)
TAIL = re.compile(
    r"\b(?:fell apart|collapsed|(?:rests?|based|relies?) on (?:nothing but |mere |only )?"
    r"(?:speculation|conjecture|hearsay|rumou?rs?)|has (?:no|little) (?:basis|support|foundation)|"
    r"according to (?:an? |the )?(?:source|witness|rumou?r|clerk|observer|"
    r"informant|unconfirmed|anonymous|unsigned)|(?:or )?so (?:\w+ ){1,3}"
    r"(?:said|says?|thought|claimed|believed|recalled|reported|alleges?)|"
    r"(?:they|he|she|we|i|witnesses|sources) (?:said|claim\w*|believe\w*|"
    r"think|thought|allege\w*|report\w*)|"
    r"(?:not|never|yet to be|cannot be) (?:been )?(?:verified|confirmed|proven|"
    r"established|corroborated|substantiated|demonstrated)|"
    r"(?:probably|possibly|perhaps|supposedly|allegedly|presumably|apparently))\b"
)
RESTRICTED = re.compile(
    r"\b(?:yet|so far|thus far|in full|on (?:time|schedule)|in (?:writing|private|public)|"
    r"(?:before|after|during|until|by) (?:the |a )?(?:event|ceremony|shift|class|"
    r"party|sale|auction|end|start|cutoff|trip|visit|trial|hearing|show|recess|break)|"
    r"via|through (?:a|the|an)|at (?:home|work|school)|in person|"
    r"directly|officially|electronically|voluntarily|already|necessarily|"
    r"immediately|promptly|exactly|only|merely|solely)\b"
)


def _normalize(text, tokens, words, windows):
    chars = list(text)
    for _, left, p, right, _ in windows:
        # "the books in question" identifies an object. Distinguish a
        # postponed judgment such as "the sale is in question".
        if (
            right >= p + 3
            and words[right - 3] in base.ITEMS
            and words[right - 2 : right] == ["in", "question"]
        ):
            for t in tokens[right - 2 : right]:
                chars[t.start() : t.end()] = "_" * len(t.group())
        # An independent simultaneous discussion of an infinitive does
        # not qualify a completed transfer with a full set of arguments.
        for i in range(p + 1, right):
            if words[i] != "as" or not base._arguments(words, left, p, i, None):
                continue
            if re.fullmatch(
                r"as (?:the )?\w+ (?:debated|discussed|considered) whether to",
                " ".join(words[i:right]),
            ):
                for t in tokens[i:right]:
                    chars[t.start() : t.end()] = "_" * len(t.group())

        prefix = " ".join(words[left:p])
        for hit in CERTAIN.finditer(prefix):
            if NEGATOR.search(prefix[: hit.start()]):
                continue
            first = left + prefix[: hit.start()].count(" ")
            for i in range(first, first + len(hit[0].split())):
                a, b = tokens[i].span()
                chars[a:b] = "_" * (b - a)
    result = "".join(chars)
    if result != text:
        new_tokens, new_words = q65_source._view(result)
        if len(new_tokens) != len(tokens) or list(base._windows(new_words)) != windows:
            return text
    return result


def infer(model, text):
    """Resolve explicit commitments and veto suspended or restricted claims."""
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("expected report of up to 4096 characters")
    tokens, words = q65_source._view(text)
    windows = list(base._windows(words))
    normalized = _normalize(text, tokens, words, windows)
    trace = evidence.infer(model, normalized)
    previous, pending = None, False
    for m, (start, left, p, right, _) in zip(trace, windows, strict=True):
        if "limitation" in m:
            a, b = m["limitation"]["span"]
            m["limitation"]["text"] = text[a:b]
        cut = max(
            (i + 1 for i in range(left, p) if words[i] in caution.BREAK), default=left
        )
        prefix = " ".join(words[cut:p])
        suffix = " ".join(words[p + 1 : right])
        # An affirmative clause can reset a prior qualification, but only if
        # the fresh assertion does not carry its own negated verification.
        if "," in prefix:
            tail = prefix.rsplit(",", 1)[1]
            if caution.AFFIRM.search(tail):
                prefix = tail
        pending = bool(
            WITHHELD.search(prefix)
            or INDIRECT.search(prefix)
            or STATUS.search(suffix)
            or TAIL.search(suffix)
            or (
                pending
                and start == previous
                and cut == left
                and words[left] in caution.COORD
                and not caution.AFFIRM.search(prefix)
            )
        )
        previous = start
        if pending and "limitation" not in m:
            source._limit(m, "uncommitted", text, tokens, left, right)
        elif (
            m["scope"] == "asserted"
            and m["frame"]["negative"]
            and RESTRICTED.search(" ".join(words[cut:right]))
        ):
            source._limit(m, "qualified", text, tokens, left, right)
    return trace
