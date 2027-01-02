"""Optional Q65c commitment check after the registered source failures.

Only veto proposals. Work on original source windows before menu acquisition.
Distinguish endorsement of an event from references to a proposition about it.
"""

import re

import q64b_bind as base
import q65_source
import q65b_source
import q65c_source
from q65_caution import AFFIRM, BREAK, COORD

fit = q65c_source.fit

# Admitting an embedded event requires a positive bridge into the clause.
# Q65c's earlier vetoes still apply, including higher negation.
BRIDGE = re.compile(
    r"\b(?:confirm\w*|certif\w*|corroborat\w*|establish\w*|verif\w*|"
    r"demonstrat\w*|prov(?:e|es|ed|en)|document\w*|record(?:s|ed)?|"
    r"know|knew|known|agree[ds]?|clear|certain|true|fact|undisputed|"
    r"(?:entry|log|register|book|ledger|tally|inventory|records?|receipts?|"
    r"figures|accounts?|files?) (?:shows?|state[sd]|says?|said|indicate[ds]?|"
    r"reads?|lists?|note[ds]?|reveal(?:s|ed)?|makes? clear)|"
    r"(?:no|without|beyond) (?:any |reasonable )?(?:doubt|dispute|question)|"
    r"(?:nobody|no one) (?:doubts|questions|disputes|contests))$"
)
NONFACT = re.compile(
    r"\b(?:in (?:the |an? )?(?:\w+ ){0,2}(?:event|case) (?:that|of)|"
    r"(?:in case|unless|provided|providing|supposing|assuming|contingent on|"
    r"conditional on|on the condition|only if|even if|what if|but for|lest|"
    r"unlikely|hypothetical|counterfactual|fictional|unproven|unproved|"
    r"unconfirmed|disputed|unsubstantiated|unverified|supposed|alleged)|"
    r"(?:(?:they|everyone|people|we|i|some|others|someone|somebody|sources?|"
    r"witness\w*|neighbou?rs?|staff|locals?) (?:are |is |were |was |have |had )?"
    r"(?:say\w*|said|repeat\w*|hear\w*|heard|allege\w*|claim\w*|report\w*|"
    r"recall\w*|suggest\w*|whisper\w*|speculat\w*|told|tell\w*|understand\w*))|"
    r"(?:talk|word|story|rumou?r|gossip|scuttlebutt|whisper|suspicion|"
    r"theory|prediction|forecast|assumption|conjecture|version|speculation|"
    r"hearsay|allegation|myth|fable|accusation|assertion|contention)|"
    r"(?:no|without|little|insufficient|scant) (?:\w+ ){0,3}(?:support|proof|"
    r"evidence|verification|confirmation|testimony|record|documentation))\b"
)
SUSPENDED = re.compile(
    r"\b(?:(?:has|have|had|is|are|was|were) (?:still |as )?yet to|"
    r"(?:(?:has|have|had|is|are|was|were|remains?) )?(?:still )?(?:"
    r"unproven|unproved|unconfirmed|unsubstantiated|unverified|unresolved|"
    r"unsettled|missing|lacking|pending|absent|outstanding|overdue|"
    r"unavailable|unknown|unfounded|retracted|withdrawn|contested|disputed)|"
    r"(?:never|not|hasn't|haven't|hadn't|didn't) (?:\w+ ){0,3}(?:materiali[zs]\w*|"
    r"arriv\w*|emerg\w*|surfac\w*|produc\w*|present\w*|found|provid\w*|"
    r"obtain\w*|establish\w*|confirm\w*|turn\w* up|come to light)|"
    r"(?:await\w*|need\w*|lack\w*|requir\w*) (?:\w+ ){0,2}"
    r"(?:proof|support|evidence|verification|confirmation|corroboration)|"
    r"(?:or )?so (?:they|some|people|we|i) (?:say|said|hear|believe|claim))\b"
)


def veto(prefix, suffix):
    # Inspect all embedding predicates. An inner assertion cannot certify
    # itself when an outer speaker is only reporting it.
    if NONFACT.search(prefix) or SUSPENDED.search(suffix):
        return True
    for marker in re.finditer(r"\bthat\b", prefix):
        lead = prefix[: marker.start()].rstrip()
        # Demonstratives, object relatives and clefts need no matrix
        # endorsement. Check every outer complement independently.
        last = lead.split()[-1] if lead else ""
        if last in base.ITEMS or (
            last in base.NAMES and lead.startswith(("it was ", "it is "))
        ):
            continue
        if last in {"in", "of", "from", "on"} and set(lead.split()) & set(base.ITEMS):
            continue
        if not BRIDGE.search(lead):
            return True
    return False


def infer(model, text):
    mentions = q65c_source.infer(model, text)
    tokens, words = q65_source._view(text)
    prior = None
    held = False
    for mention, (start, left, predicate, right, _) in zip(
        mentions, base._windows(words), strict=True
    ):
        cut = max(
            (i + 1 for i in range(left, predicate) if words[i] in BREAK), default=left
        )
        prefix = " ".join(words[cut:predicate])
        suffix = " ".join(words[predicate + 1 : right])
        held = veto(prefix, suffix) or (
            held
            and start == prior
            and left == cut
            and words[left] in COORD
            and not AFFIRM.search(prefix)
        )
        prior = start
        if held and mention["scope"] == "asserted":
            q65b_source._limit(
                mention, "suspended-commitment", text, tokens, left, right
            )
    return mentions
