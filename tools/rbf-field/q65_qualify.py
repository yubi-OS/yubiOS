"""Post-trial source safeguard. Retain the words that limit a claim.

This cannot promote a deferred event. The qualification record is review
material, never an unrestricted premise or a second vote on the transfer.
"""

import re

import q64b_bind
import q65_caution
import q65_source

# Match estimates governing a proposition. A bare percent elsewhere in the
# report (for instance, a discount) gives no evidence about assertion scope.
ESTIMATE = re.compile(
    r"\b(?:probable|improbable|possible|conceivable|likely|unlikely|plausible) (?:that|whether)\b|"
    r"\b(?:odds|chances?|probability|likelihood|confidence|risk|prospect)"
    r"(?: [\w%:/-]+){0,10} (?:that|whether)\b|"
    r"(?:\bper cent\b|\bpercent\b|%)(?: (?:sure|certain|confident|likely|probable|possible|chance|probability|likelihood))? (?:that|whether)\b|"
    r"\b(?:odds|chances?|probability|likelihood) (?:are|is|was|were|at|of)\b|"
    r"\b(?:odds|chances?) (?:in favour of|in favor of|against)\b"
)
LIMIT = re.compile(
    r"\b(?:over (?:the )?(?:phone|telephone|internet|radio)|by (?:telephone|video|text)|"
    r"via (?:the )?(?:telephone|radio|internet)|on (?:the )?(?:phone|telephone|radio))\b|"
    r"\b(?:by|before|after|until|since|during|on|at) (?:the |last |next )?"
    r"(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day|breakfast|lunch|dinner|opening|closing|dawn|dusk|morning|afternoon|"
    r"evening|night|weekend|week|month|year|deadline|meeting|session|\d+ (?:a ?m|p ?m))\b|"
    r"\b(?:today|yesterday|tomorrow|tonight|this (?:morning|afternoon|evening)|"
    r"via (?:mail|post|courier)|in cash|by (?:phone|email|e-mail))\b"
)


def infer(model, text):
    trace = q65_caution.infer(model, text)
    tokens, words = q65_source._view(text)
    previous, inherited = None, False
    for m, (start, left, p, right, _) in zip(
        trace, q64b_bind._windows(words), strict=True
    ):
        # Do not carry the scope of an odds estimate across a new assertion.
        cut = left
        for i in range(left, p):
            if words[i] in q65_caution.BREAK:
                cut = i + 1
        prefix = " ".join(words[cut:p])
        tail = " ".join(words[p + 1 : right])
        probability = bool(
            ESTIMATE.search(prefix)
            or (
                inherited
                and start == previous
                and cut == left
                and words[left] in q65_caution.COORD
                and not q65_caution.AFFIRM.search(prefix)
            )
        )
        previous, inherited = start, probability
        local = " ".join(words[left:right])
        negative = m["frame"] is not None and m["frame"]["negative"]
        qualified = negative and bool(
            q65_source.QUALIFIED.search(local) or LIMIT.search(local)
        )
        if probability or re.search(
            r"\b(?:with|at) (?:an? )?\w+ (?:percent|%) (?:confidence|probability|likelihood)\b",
            tail,
        ):
            reason = "probability"
        elif qualified:
            reason = "qualified"
        else:
            continue
        # Retain the full predicate window even if the original carrier removed
        # the temporal or epistemic expression. No changes to argument offsets.
        a, b = tokens[left].start(), tokens[right - 1].end()
        m["limitation"] = {
            "kind": reason,
            "span": [a, b],
            "text": text[a:b],
            "verified": False,
        }
        m["scope"] = "defer"
    return trace
