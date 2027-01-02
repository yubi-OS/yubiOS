"""Source-only Q65 transfer proposals with explicit assertion-scope safeguards.

The Q64b heads are frozen. A clause that lacks the evidence for a six-field
statement remains unresolved. Neither acceptance nor rejection establishes
event identity. All span endpoints refer to the unedited input.
"""

import hashlib
import json
import re

import q64b_bind as base
from q55_frames import PAST

fit = base.fit
train_texts = base.train_texts


def receipt(model):
    params = json.dumps(model, sort_keys=True, separators=(",", ":")).encode()
    return {
        "rows": model["rows"],
        "training_sha256": model["training_sha256"],
        "seed": base.SEED,
        "ridge": base.RIDGE,
        "weights_sha256": hashlib.sha256(params).hexdigest(),
        "reader": "q65-source",
    }


# Restrict uncertainty to the current assertion. Never treat a negated
# verification, a plan or a question as a negation of the embedded transfer.
UNCOMMITTED = re.compile(
    r"\b(?:if|whether|unless|assuming|suppos\w*|imagin\w*|provided|hypothetical\w*|"
    r"possibly|possible|possibility|perhaps|maybe|probably|likely|potentially|"
    r"speculat\w*|conjectur\w*|theor\w*|scenario|uncertain\w*|unsure|unclear|"
    r"doubt\w*|question\w*|ask\w*|wonder\w*|pending|rumou?rs?|alleg\w*|apparently|"
    r"un\w*(?:confirmed|verified|proven|substantiated|clear|certain|resolved)|"
    r"hearsay|gossip|reportedly|purported\w*|says?|said|claims?|claimed|claiming|"
    r"reported|asserted|disput\w*|contested|believ\w*|plan(?:s|ned|ning)?|"
    r"intends?|intended|intention|propos\w*|recommend\w*|hope\w*|draft|"
    r"hypothesis|predict\w*|suspect\w*|seem\w*|appears?|apparent|told|insists?|insisted|"
    r"could|would|may|might|can|should|shall|will|must|"
    r"(?:could|would|should|ca|wo|must|might|sha)n't)\b|"
    r"\b(?:not|never|no one|nobody|nothing|no|without|unable to|failed to|"
    r"cannot|\w+n't) (?:\w+ ){0,3}(?:evidence|proof|prov\w*|verif\w*|"
    r"establish\w*|confirm\w*|substantiate\w*|record\w*|know\w*|certain|"
    r"demonstrat\w*|authenticat\w*|clear|decid\w*|corroborat\w*|conclud\w*|deny|true)\b"
)
TAIL_RISK = re.compile(
    r"\b(?:if|unless|according to (?:a |the )?(?:rumou?r|unverified|anonymous)|"
    r"so (?:they|we) (?:say|hear)|or (?:so|did)|allegedly|reportedly|supposedly|"
    r"remains? (?:in doubt|a question|unclear)|"
    r"(?:is|was|were|remains?|been) (?:still |never |not |only |a |just )*"
    r"(?:rumou?r|allegation|speculation|false|disputed|uncertain|un\w+|possible|"
    r"planned|hypothetical|supposed|in question|in doubt|hearsay|a possibility))\b"
)
INEXACT = re.compile(
    r"(?:^| )(?:more than|less than|fewer than|at least|at most|no more than|"
    r"around|about|roughly|approximately|almost|up to|over|under|or|"
    r"between \w+ and|nearly|perhaps|possibly|another|an additional|"
    r"as many as|not|some|upwards of|in excess of|[-–—<>±~+])$"
)
# A time- or manner-restricted negative cannot refute a transfer in general.
QUALIFIED = re.compile(
    r"\b(?:directly|personally|indirectly|necessarily|immediately|not yet|without|"
    r"on (?:a |the )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|"
    r"(?:at|before|after|until|by) (?:noon|midnight|\d+ (?:am|pm))|"
    r"by (?:mail|hand|post|courier)|in person|on time|no longer|not (?:just|simply|solely))\b"
)
DENIAL = re.compile(r"(?:^|, |\bbut )(?:i|we) (?:hereby |explicitly )?deny (?:that )?$")
EYEWITNESS = re.compile(r"(?:^|, |\bbut )(?:i|we) (?:personally )?(?:saw|watched) $")
PARALLEL = {"but", "yet", "and", "then", "also", "nor"}


def _view(text):
    tokens, words = base._tokens(text)
    # Disable a competing infinitive inside a nonessential relative clause.
    # Keep its original token position, and never erase a second payload.
    for i in range(1, len(words) - 1):
        if words[i] not in {",", "—"} or words[i - 1] not in base.NAMES:
            continue
        try:
            end = words.index(words[i], i + 1, i + 19)
        except ValueError:
            continue
        inner = words[i + 1 : end]
        if (
            not inner
            or set(inner) & (base.STOP | base.QUOTES | set(base.COUNTS))
            or inner[0]
            not in {"who", "whom", "unable", "despite", "the", "in", "a", "after"}
        ):
            continue
        if inner[0] not in {"who", "whom", "unable"} and UNCOMMITTED.search(
            " ".join(inner)
        ):
            continue
        words[i + 1 : end] = ["_"] * len(inner)
    # A noun ("after the show") must not split the adjacent predicates.
    for i, word in enumerate(words):
        if (
            word == "show"
            and i
            and words[i - 1] in {"a", "the", "that", "this", "our", "their"}
        ):
            words[i] = "_"
        if word == "when":
            # Preserve offsets and give the splitter a temporal boundary.
            words[i] = "while"
    return tokens, words


def _references(words, start, end):
    """Resolve explicit former/latter or kinship cues in the preceding sentence.

    Never infer gender from a name. The returned map tracks source offsets.
    """
    if not start or words[start - 1] != ".":
        return {}
    lo = next((j + 1 for j in range(start - 2, -1, -1) if words[j] in base.STOP), 0)
    names = [j for j in range(lo, start - 1) if words[j] in base.NAMES]
    if len(names) != 2 or words[names[0]] == words[names[1]]:
        return {}
    left, right = names
    aliases = {"former": left, "latter": right}
    roles = {words[i - 1]: i for i in names if i > lo}
    if {"sister", "brother"} <= roles.keys():
        aliases.update(
            she=roles["sister"],
            her=roles["sister"],
            he=roles["brother"],
            him=roles["brother"],
        )
    return {i: aliases[words[i]] for i in range(start, end) if words[i] in aliases}


def _context(w, left, first):
    """Choose the local introduction, retaining hedges across commas."""
    pre = w[left:first]
    cut = max(
        (j + 1 for j, x in enumerate(pre) if x in {"but", "yet", "so"}), default=0
    )
    pre = pre[cut:]
    if "," in pre and (pre[:2] == ["contrary", "to"] or pre[:1] == ["whatever"]):
        pre = pre[pre.index(",") + 1 :]
    return " ".join(pre) + (" " if pre else "")


def _relative(w, left, p, share):
    """Require an adjacent antecedent or a uniquely shared active subject."""
    if not left:
        return None
    if (
        w[left : left + 2] == [",", "who"]
        and w[left - 1] in base.NAMES
        and not any(x in base.NAMES for x in w[left + 2 : p])
    ):
        return left + 1, left - 1
    if (
        share is not None
        and left + 1 < p
        and w[left] in PARALLEL
        and w[left + 1] in {"she", "he"}
        and sum(x in base.NAMES for x in w[share:left]) == 1
    ):
        return left + 1, share
    return None


def _binding(w, left, p, right, share):
    args = base._arguments(w, left, p, right, share)
    if args is not None:
        return args
    # Omitted active subject after a failed or proposed first action. An
    # explicit subject (including an unsupported name) blocks inheritance.
    if share is not None and w[left] in PARALLEL:
        chain = w[left + 1 : p]
        if chain and all(
            x in {"did", "not", "never", "didn't", "also", "later", "then", ","}
            for x in chain
        ):
            alt = w.copy()
            alt[left] = w[share]
            found = base._arguments(alt, left, p, right, None)
            if found and found[0] == left:
                return share, *found[1:]


def _resolve(model, w, left, p, right, end, args):
    i, j, n, t = args
    first = max(left, min(i, j, n, p))
    last = max(i, j, t, p)
    intro = _context(w, left, first)
    roles, signs, scope = base._features(w, left, p, right, args)
    actor, recipient = (i, j) if base._score(model["role"], roles) > 0 else (j, i)
    # The marker refers to its own argument even under clefting or inversion.
    if (
        w[i + 1 : j][-2:] == ["to", "whom"]
        or (i > left and w[i - 1] == "to")
        or (j > left and w[j - 1] == "by")
        or (i > left and w[i - 1] == "for" and i < j < p and "to" in w[p + 1 : right])
    ):
        actor, recipient = j, i
    elif (
        (j > left and w[j - 1] == "to")
        or (i > left and w[i - 1] == "by")
        or (i < p < j and "who" in w[i + 1 : p])
    ):
        actor, recipient = i, j

    denied = bool(DENIAL.search(intro))
    witness = bool(EYEWITNESS.search(intro))
    neg = base._score(model["sign"], signs) > 0
    if denied:
        neg = not neg
    if witness and w[p] in PAST:
        scope.discard("infinitive")
    if w[left : left + 2] == ["contrary", "to"] and "," in w[left:first]:
        scope.discard("attributed")
    head = " ".join(w[first:p])
    tail = " ".join(w[last + 1 : right]).replace("even if ", "")
    # Unknown participants cannot be replaced by a nearby beneficiary or witness.
    misplaced = (
        (i > p and not set(w[first:p]) & {"was", "were", "been", "wasn't", "weren't"})
        or (actor > p and w[actor - 1] != "by")
        or (p < n < recipient and w[recipient - 1] != "to")
    )
    # Reject quoted content even when independently paired quotes are nested.
    quotes = w[:p]
    quoted = any(
        sum(quotes.count(x) for x in pair) % 2 for pair in ("“”", "‘’", '"', "'")
    )
    # The score can only admit a fact inside the open-world guard.
    unsafe = (
        w[end : end + 1] == ["?"]
        or "quote" in scope
        or "infinitive" in scope
        or misplaced
        or quoted
        or "or" in w[first:right]
        or UNCOMMITTED.search(
            (intro + head)
            .replace("i can confirm", "i confirm")
            .replace("we can confirm", "we confirm")
        )
        or TAIL_RISK.search(tail)
        or INEXACT.search(" ".join(w[max(left, n - 4) : n]))
        or (neg and QUALIFIED.search(" ".join(w[left:right])))
    )
    asserted = not unsafe and base._score(model["scope"], scope) > 0
    frame = {
        "actor": base.NAMES[w[actor]],
        "recipient": base.NAMES[w[recipient]],
        "verb": base.VERBS[w[p]],
        "count": base.COUNTS[w[n]],
        "item": w[t],
        "negative": neg,
    }
    begin = min(i, j, n, p)
    if (
        denied
        or witness
        or w[left] == "nor"
        or ("chain=not" in signs and "not" not in w[begin:p])
    ):
        begin = min(begin, left)
    return frame, asserted, begin, last, actor


def infer(model, text):
    """Read one source report. Deferred traces are never asserted facts."""
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("expected a nonempty source of at most 4096 characters")
    tokens, words = _view(text)
    trace = []
    sentence = None
    share = None
    deferred = False
    for start, left, p, right, end in base._windows(words):
        if sentence != start:
            sentence = start
            share = None
            deferred = False
            refs = _references(words, start, end)
            w = words.copy()
            for k, v in refs.items():
                w[k] = words[v]
        relative = _relative(w, left, p, share)
        if relative:
            index, antecedent = relative
            refs[index] = antecedent
            w[index] = w[antecedent]
        args = _binding(w, left, p, right, share)
        share = None
        if args is None:
            frame = None
            asserted = False
            begin, last = left, right - 1
            subjects = [k for k in range(left, p) if w[k] in base.NAMES]
            if len(subjects) == 1 and "to" in w[subjects[0] + 1 : p] and w[p] in PAST:
                share = subjects[0]
        else:
            frame, asserted, begin, last, actor = _resolve(
                model, w, left, p, right, end, args
            )
            if deferred and (
                w[left] in {"and", "then", "nor"}
                or set(w[start:left]) & {"if", "unless", "whether"}
            ):
                asserted = False
            begin = min(begin, refs.get(args[0], args[0]), refs.get(args[1], args[1]))
            if asserted and actor == args[0] and actor < p:
                share = actor
        deferred = not asserted
        trace.append(
            {
                "span": [tokens[begin].start(), tokens[last].end()],
                "scope": "asserted" if asserted else "defer",
                "frame": frame,
            }
        )
    return trace
