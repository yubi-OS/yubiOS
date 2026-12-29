"""Opt-in Q65 source veto for uncertainty about a transfer.

This is a post-evaluation amendment. The original spans, candidate frames and
reader decisions remain reproducible with q65_source. No word in an embedding,
caption, report label or second observation can activate this veto.
"""

import re

import q64b_bind as base
import q65_source as original

fit = original.fit
train_texts = original.train_texts


def receipt(model):
    return {**original.receipt(model), "reader": "q65-caution"}


# Epistemic parentheticals can precede or follow the asserted words. A
# qualification of knowledge differs from a direct "we know that ...".
KNOWLEDGE = (
    r"for all (?:i|we|you|they|he|she|anyone|anybody) (?:really )?knows?|"
    r"(?:as|so) far as (?:i|we|anyone) (?:know|knows|can (?:tell|see|recall))|"
    r"to (?:the best of )?(?:my|our) knowledge|with (?:any|a little) luck|"
    r"(?:i'm|we're|i am|we are) (?:just |only )?(?:guessing|assuming|not sure)|"
    r"(?:i|we) (?:would |can only )?(?:guess|suppose|imagine|reckon|suspect|think|surmise)|"
    r"if (?:i|we) (?:recall|remember) correctly"
)
PROBABILITY = (
    r"perhaps|maybe|probably|presumably|plausibly|conceivably|potentially|"
    r"seemingly|apparently|arguably|ostensibly|possibly|tentatively|"
    r"in all (?:likelihood|probability)|more (?:likely|probable) than not|"
    r"almost certainly|in (?:my|our) (?:view|opinion|estimation)"
)
# Link a speculative noun to a proposition. "By chance" and "a chance of rain"
# alone do not qualify the transfer.
COMPLEMENT = (
    r"(?:chance|possibility|probability|likelihood|prospect|risk|odds|hunch|"
    r"guess|impression|suspicion|assumption|conjecture|speculation|hypothesis|"
    r"guarantee)(?: , [^,]{1,50} ,)? (?:that|of (?:it|this) being true that)|"
    r"(?:chances|odds) (?:are|were)|"
    r"(?:probability|likelihood|chance|guess|hunch|impression|suspicion|"
    r"speculation|working theory|plausible interpretation) (?:is|was)|"
    r"(?:there|it)(?:'s| is| was| remains) (?:still )?(?:a |some |every |no )?"
    r"(?:(?:slim|fair|real|good|strong|small|slight|reasonable|remote|high|low) )?"
    r"(?:chance|probability|possibility|likelihood)(?! (?:of|to|for))|"
    r"(?:possible|plausible|probable|likely|conceivable|unlikely|improbable|"
    r"not impossible|not inconceivable|not out of the question|not certain|"
    r"far from (?:clear|certain)|uncertain|hard to tell|unclear|not sure) (?:that|whether)|"
    r"it(?:'s| is| was) (?:quite |entirely )?(?:probable|plausible|conceivable)|"
    r"(?:rule[ds]? out|ruled out|cannot exclude|can't exclude|"
    r"(?:evidence|records?) (?:suggests?|hints?|points? to)|"
    r"(?:no|little|insufficient) (?:reason to believe|grounds to conclude|support for)|"
    r"(?:i|we) (?:gather|infer|assume|take it)|it (?:appears|seems|looks as if))"
)
PREFIX = re.compile(rf"\b(?:{KNOWLEDGE}|{PROBABILITY}|{COMPLEMENT})\b")
SUFFIX = re.compile(
    rf"(?:^|[,—(] )(?:{KNOWLEDGE}|{PROBABILITY}|"
    r"(?:is|was|remains) (?:only |just )?(?:possible|plausible|probable|"
    r"uncertain|a guess|a possibility|speculation))\b"
)
BREAK = {"but", "yet", "whereas", "nevertheless"}
COORD = {"and", "then", "nor", "also"}
AFFIRM = re.compile(
    r"\b(?:confirm(?:s|ed)?|verif(?:y|ies|ied)|establish(?:es|ed)?|"
    r"prove[ds]?|demonstrate[ds]?) that\b"
)


def _uncertain(words, left, p, right, inherited):
    # Respect independent clauses inside a single Q65 window. Keep commas
    # inside hedges such as "for all I know, ..." intact.
    cut = left
    for i in range(left, p):
        if (
            words[i] in BREAK
            or (words[i] == "so" and words[i + 1] != "far")
            or (i > left and words[i - 1] == "," and words[i] in {"and", "then"})
        ):
            # "It is only speculation, but ..." introduces, rather than
            # cancels, a hedge. A factual statement after an unrelated
            # speculative clause starts afresh.
            before = " ".join(words[cut:i])
            if not re.search(r"\b(?:speculation|a guess|a hunch|a theory) ,$", before):
                cut = i + 1
            else:
                return True
    prefix = " ".join(words[cut:p])
    shared = inherited and cut == left and words[left] in COORD
    if PREFIX.search(prefix) or (shared and not AFFIRM.search(prefix)):
        return True
    # A suffix applies only beside the transfer's final argument. A new
    # independent clause about an unrelated uncertainty cannot veto it.
    last = max(
        (
            i
            for i in range(p + 1, right)
            if words[i] in base.NAMES or words[i] in base.ITEMS
        ),
        default=p,
    )
    tail = words[last + 1 : right]
    stop = next((i for i, w in enumerate(tail) if w in BREAK | COORD), len(tail))
    return bool(SUFFIX.match(" ".join(tail[:stop])))


def infer(model, text):
    """Only change asserted scope to defer. Keep all original offsets and facts."""
    trace = original.infer(model, text)
    _, words = original._view(text)
    previous, caution = None, False
    for mention, (start, left, p, right, _) in zip(
        trace, base._windows(words), strict=True
    ):
        caution = _uncertain(words, left, p, right, caution and start == previous)
        if caution and mention["scope"] == "asserted":
            mention["scope"] = "defer"
        previous = start
    return trace
