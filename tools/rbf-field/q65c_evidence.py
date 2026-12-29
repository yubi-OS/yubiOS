"""Scope of an evidential predicate, including negation or uncertainty about it.

This refinement still only vetoes assertions relative to the registered Q65c
reader. A positive bridge licenses an embedded clause for further checks.
It cannot make the clause true or erase a veto from an outer operator.
"""

import re

import q64b_bind as base
import q65_source
import q65b_source
import q65c_commitment as first
import q65c_source
from q65_caution import AFFIRM, BREAK, COORD

fit = q65c_source.fit

POSITIVE = re.compile(
    r"\b(?:found|finds?|learn(?:ed|t|s)?|discover(?:ed|s)?|turned out|turns out|"
    r"came to light|transpired|noticed|realized|realised|ascertained|observed|"
    r"checked|determined|showed|shown|made clear|became clear|evident|"
    r"unambiguously established|no longer (?:any )?doubt) that\b"
)
PENDING = re.compile(
    r"\b(?:yet to|still to|remains? to be|waiting (?:for|to)|"
    r"await\w*|unsettled|undecided|undetermined|inconclusive|"
    r"too (?:soon|early)|not (?:yet|quite|enough)|hasn't|haven't|hadn't) "
    r"(?:\w+ ){0,4}(?:say|agree|know|decide|show|make|learn|discover|find|"
    r"determine|conclude|document|check|prove|establish|demonstrate|"
    r"resolve|settle|verify|validate|confirm|certify|corroborate|substantiate|"
    r"evidence|proof|confirmation|verification)\w*\b"
)
STANCE = re.compile(
    r"\b(?:(?:looks?|sounds?|feels?|reads?|seems?|appears?|looked|sounded|"
    r"felt|seemed|appeared) (?:very |rather |just )?(?:like|as if|as though|to me)|"
    r"as (?:though|if)|apparently|conceivably|presumably|presumptively|"
    r"for (?:all|the sake of)|in theory|for example|on paper|"
    r"hypothetically|arguably|ostensibly|allegedly|unsubstantiated|purportedly|"
    r"it is possible|not (?:certain|sure|clear|conclusive)|"
    r"(?:can't|cannot|couldn't|can not|could not|won't|wouldn't|unable to) "
    r"(?:\w+ ){0,3}(?:sure|certain|know|tell|confirm|verify|prove|say|establish)|"
    r"if true|if so|if correct|for now only|at best|at most|as yet|"
    r"no way (?:of|to)|no telling|no guarantee|little more than|"
    r"uncorroborated|unreliable|wishful thinking|speculative|mere possibility|"
    r"on the off chance|purely (?:an? )?(?:fiction|guess|invention|example))\b"
)


def veto(prefix, suffix):
    # A modal or prospective proof takes precedence over the proof predicate.
    if PENDING.search(prefix) or STANCE.search(prefix) or STANCE.search(suffix):
        return True
    # Normalize only the new factive bridges. Keep outer predicates, including
    # higher negative operators, and leave names, offsets and polarity alone.
    if (bridge := POSITIVE.search(prefix)) and re.search(
        r"\b(?:never|not|cannot|\w+n't|nobody|nothing|no one)\b",
        prefix[: bridge.start()],
    ):
        return True
    return first.veto(POSITIVE.sub("established that", prefix), suffix)


def infer(model, text):
    trace = q65c_source.infer(model, text)
    tokens, words = q65_source._view(text)
    held = False
    prior = None
    for mention, (start, left, p, right, _) in zip(
        trace, base._windows(words), strict=True
    ):
        # In "has yet to prove", yet scopes the proof. It does not
        # introduce a contrastive coordinate such as "yet the log confirms".
        cut = max(
            (
                i + 1
                for i in range(left, p)
                if words[i] in BREAK and words[i : i + 2] != ["yet", "to"]
            ),
            default=left,
        )
        prefix = " ".join(words[cut:p])
        held = veto(prefix, " ".join(words[p + 1 : right])) or (
            held
            and start == prior
            and cut == left
            and words[left] in COORD
            and not AFFIRM.search(prefix)
        )
        prior = start
        if held and mention["scope"] == "asserted":
            q65b_source._limit(
                mention, "unresolved-evidence", text, tokens, left, right
            )
    return trace
