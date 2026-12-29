"""Q65b source-only scope and binding with the frozen Q64b heads.

Retain the complete source window for probability and qualification. Only
ordinary asserted records can enter the separate span menu. No aliases, facts
or evidence are supplied by the test panel or vector reader.
"""

import re

import q64b_bind as base
import q65_caution
import q65_qualify
import q65_source

fit = q65_source.fit
train_texts = q65_source.train_texts


def receipt(model):
    return {**q65_source.receipt(model), "reader": "q65b-source"}


# Only a standalone discourse marker has this reading. In "there is doubt"
# the cue remains active. Replacing each word preserves all token offsets.
CERTAINTY = re.compile(
    r"(?:for (?:the )?avoidance of (?:any )?doubt|(?:without|beyond) (?:a |any |all )?doubt|"
    r"to (?:remove|dispel|eliminate) (?:any |all )?doubt) [,—:]"
)
ADJUNCT = re.compile(
    r"(?:, )?(?:(?:even )?though|although|because|on the understanding that) "
)
NEG_INVERSION = re.compile(
    r"\b(?:never|not once|at no (?:point|time)|under no circumstances) "
    r"(?:did|was|were|had|has|have)$"
)
# Odds and estimates need not introduce a complement with "that".
SPECULATION = re.compile(
    r"(?<!\w)(?:(?:%|percent|per cent) (?:chance|probability|likelihood|confidence|sure|certain)|"
    r"(?:probability|chance|likelihood|confidence) (?:of|is|was|stands at) (?:about |roughly )?\d+|"
    r"(?:odds|chances) (?:of|at|against|on)|"
    r"(?:an? |the )?(?:even|remote|real|slim|outside|slight|strong|fair|good) chance|"
    r"rumou?red|purported|assum(?:ing|ed)|surmis\w*|suspicions?|unverified|"
    r"(?:just|only|a) (?:guess|prediction|forecast|suggestion|theory|hunch|speculation)|"
    r"(?:speculat\w*|reckon\w*|guess\w*|estimat\w*|presum\w*|infer\w*|suggest\w*) that|"
    r"(?:no (?:one|witness)|nobody) knows|"
    r"there (?:is|was) (?:still )?no (?:sign|indication|record|evidence|confirmation)|"
    r"(?:no|without) (?:clear |reliable |independent )?(?:proof|confirmation|evidence) that)\b"
)
TAIL = re.compile(
    r"\b(?:(?:if|whether|unless)|(?:is|was|remains) (?:only |still |merely )?"
    r"(?:unproven|unverified|a guess|a prediction|a theory|speculation|in dispute|an? estimate)|"
    r"(?:or )?so (?:we|they|i) (?:heard|think|suppose|suspect)|"
    r"(?:the )?(?:probability|odds|likelihood) (?:is|was|are|were))\b"
)


def _normalized(text, tokens, words, windows):
    """Hide certainty markers and nonargument adjuncts from the role windows.

    Keep a second payload, quotation, qualification or uncommitted antecedent.
    Do not strip causal adjuncts from denials such as 'not because ...'.
    """
    masked = set()
    for start, left, p, right, end in windows:
        if left == start and (marker := CERTAINTY.match(" ".join(words[left:p]))):
            masked.update(range(left, left + len(marker[0].split()) - 1))
        for cut in range(p + 1, right):
            if words[cut] not in {"because", "though", "even", "although", "on"}:
                continue
            if not ADJUNCT.match(" ".join(words[cut:right])):
                continue
            core = words[left:cut]
            tail = words[cut:end]
            if (
                not base._arguments(words, left, p, cut, None)
                or set(tail)
                & (
                    set(base.COUNTS)
                    | base.QUOTES
                    | {"whether", "unless", "if", "or", "allegedly", "supposedly"}
                )
                or any(w in base.VERBS and w not in base.PAST for w in tail)
                or q65_source.TAIL_RISK.search(" ".join(tail))
                or q65_qualify.ESTIMATE.search(" ".join(tail))
                or q65_caution.PREFIX.search(" ".join(tail))
                or SPECULATION.search(" ".join(tail))
                or TAIL.search(" ".join(tail))
                or q65_source.QUALIFIED.search(" ".join(tail))
                or q65_qualify.LIMIT.search(" ".join(tail))
                or (
                    words[cut] not in {"even", "though", "although"}
                    and any(w in {"not", "never"} or w.endswith("n't") for w in core)
                )
            ):
                continue
            # Leave any additional predicate in its own original window.
            masked.update(
                i
                for i in range(cut, right)
                if words[i] not in base.VERBS and words[i] not in base.JOIN
            )
            break
    if not masked:
        return text
    chars = list(text)
    for index in masked:
        a, b = tokens[index].span()
        chars[a:b] = "_" * (b - a)
    return "".join(chars)


def _limit(m, kind, text, tokens, left, right):
    m["scope"] = "defer"
    a, b = tokens[left].start(), tokens[right - 1].end()
    m["limitation"] = {
        "kind": kind,
        "span": [a, b],
        "text": text[a:b],
        "verified": False,
    }


def infer(model, text):
    """Return unverified scoped mentions, in order, on the unmodified input."""
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("expected report of up to 4096 characters")
    tokens, words = q65_source._view(text)
    windows = list(base._windows(words))
    normalized = _normalized(text, tokens, words, windows)
    if normalized != text:
        _, new_words = q65_source._view(normalized)
        if list(base._windows(new_words)) != windows:
            normalized = text
    trace = q65_qualify.infer(model, normalized)
    previous, uncertain = None, False
    for m, (start, left, p, right, end) in zip(trace, windows, strict=True):
        if "limitation" in m:
            a, b = m["limitation"]["span"]
            m["limitation"]["text"] = text[a:b]
        cut = max(
            (i + 1 for i in range(left, p) if words[i] in q65_caution.BREAK),
            default=left,
        )
        prefix = " ".join(words[cut:p])
        suffix = " ".join(words[p + 1 : right])
        uncertain = bool(
            SPECULATION.search(prefix)
            or TAIL.search(suffix)
            or (
                start == previous
                and cut == left
                and uncertain
                and words[left] in q65_caution.COORD
                and not q65_caution.AFFIRM.search(prefix)
            )
        )
        previous = start
        if uncertain and "limitation" not in m:
            _limit(m, "uncertain", text, tokens, left, right)
        f = m["frame"]
        if not f or m["scope"] != "asserted":
            continue
        names = [i for i in range(left, right) if words[i] in base.NAMES]
        if len(names) != 2:
            continue
        first, second = names
        # A fronted object with a stranded preposition identifies the recipient.
        if (
            first < second < p
            and words[first + 1 : second] in (["that"], ["whom"], ["who"])
            and words[right - 1] == "to"
            and not set(words[second:p]) & {"was", "were", "been", "is", "are"}
        ):
            f["actor"], f["recipient"] = (
                base.NAMES[words[second]],
                base.NAMES[words[first]],
            )
            m["span"][1] = tokens[right - 1].end()
        if first < p and NEG_INVERSION.search(" ".join(words[left:first])):
            m["span"][0] = tokens[left].start()
            local = " ".join(words[left:right])
            if any(w in {"never", "not"} or w.endswith("n't") for w in words[first:p]):
                _limit(m, "uncertain", text, tokens, left, right)
            else:
                f["negative"] = True
                if q65_source.QUALIFIED.search(local) or q65_qualify.LIMIT.search(
                    local
                ):
                    _limit(m, "qualified", text, tokens, left, right)
    return trace
