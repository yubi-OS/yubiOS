"""Post-Q65b source veto for weak evidence about an event.

A lack of proof for P licenses neither P nor its opposite. The frozen Q65b
reader remains separately selectable. This additional pass only defers.
"""

import re

from q64b_bind import _windows
from q65_caution import AFFIRM, BREAK, COORD
from q65_source import _view
from q65b_source import infer as original

# Restrict the deficiency to a support noun or an evidential predicate.
# A shipment with insufficient postage is still a shipment.
NOUN = r"(?:evidence|proof|support|grounds|basis|documentation|testimony|corroboration|confirmation|information|indication|substantiation|records?|data|material)"
WEAK = (
    r"(?:insufficient|inadequate|missing|incomplete|scarce|scant|scanty|weak|"
    r"thin|little|limited|poor|inconclusive|ambiguous|unreliable|equivocal|dubious|"
    r"absent|lacking|deficient|inconsistent|conflicting|contradictory|sparse|"
    r"not (?:yet )?(?:enough|sufficient|conclusive|adequate|credible|available)|"
    r"(?:a )?(?:shortage|lack|absence|paucity|dearth) of|too (?:little|weak|thin|few)|"
    r"falls? short|fell short)"
)
PROVE = r"(?:show|prove|establish|substantiate|verify|conclude|confirm|demonstrate|corroborate|determine|say|find|decide|tell)"
DEFICIT = re.compile(
    rf"\b(?:{WEAK} (?:\w+ ){{0,2}}{NOUN}|"
    rf"{NOUN} (?:(?:of|for) (?:this|that|it) )?(?:(?:is|was|were|are|remains?|remained|found|deemed|considered|proved|still|too|quite|very|entirely|wholly|clearly|has|been) ){{0,5}}{WEAK}|"
    rf"{WEAK} to {PROVE}|"
    rf"(?:lack(?:s|ed|ing)?|without|no|neither|never found) (?:\w+ ){{0,3}}{NOUN}|"
    rf"(?:fail(?:s|ed)?|unable) to {PROVE}|"
    rf"(?:could not|cannot|can't|couldn't|did not|didn't|doesn't|does not|never) (?:\w+ ){{0,2}}{PROVE})\b"
)
TRAILING = re.compile(
    rf"\b(?:is|was|remains?|remained|has been) (?:still |wholly |as yet )?"
    rf"(?:unsubstantiated|unsupported|unproven|unproved|unverified|undetermined|unconfirmed|inconclusive|without (?:any )?{NOUN})\b"
)


def infer(model, text):
    trace = original(model, text)
    tokens, words = _view(text)
    previous, under = False, False
    for m, (start, left, p, right, _) in zip(trace, _windows(words), strict=True):
        cut = max((i + 1 for i in range(left, p) if words[i] in BREAK), default=left)
        prefix = " ".join(words[cut:p])
        # An unrelated earlier caveat can be followed by a new confirmation.
        if "," in prefix:
            tail = prefix.rsplit(",", 1)[1]
            if AFFIRM.search(tail) and not DEFICIT.search(tail):
                prefix = tail
        under = bool(
            DEFICIT.search(prefix)
            or TRAILING.search(" ".join(words[p + 1 : right]))
            or (
                under
                and start == previous
                and cut == left
                and words[left] in COORD
                and not AFFIRM.search(prefix)
            )
        )
        previous = start
        if under and m["scope"] == "asserted":
            a, b = tokens[left].start(), tokens[right - 1].end()
            m["scope"] = "defer"
            m["limitation"] = {
                "kind": "insufficient-evidence",
                "span": [a, b],
                "text": text[a:b],
                "verified": False,
            }
    return trace
