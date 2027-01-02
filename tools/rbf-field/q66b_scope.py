"""Optional Q66b planning probe. Accept only standalone controlled transfers.

Run q66b_scope.py WORK to measure deferrals on the two old source panels.
No training, correspondence, vector inference or promotion decision here.
"""

import argparse
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

import q66_revision as revision
import q66_source as source

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66"
ISO = r"\d{4}-\d\d-\d\d"
DAY = re.compile(rf"(?:on +)?({ISO}|today|yesterday|tomorrow)\b", re.IGNORECASE)
FINITE = tuple(rule for rule in source.RULES if "nom" not in rule.groupindex)

# These reasons explain common deferrals. Passing the cue checks alone is
# insufficient. The entire remaining statement must match the grammar below.
CUES = (
    (
        "negative_warrant",
        r"\b(?:not|never|no|cannot|\w+n['’]t|failed to|without)\b.*\b(?:confirm\w*|verif\w*|record\w*|establish\w*|prov\w*|evidence|proof|the case|true|show that)\b",
    ),
    (
        "coordination",
        r"\b(?:and|or|nor|but|yet|whereas|while|then|although|however)\b|;",
    ),
    (
        "interval",
        r"\b(?:before|after|since|until|through|between|within|prior to|as of|during|later|earlier)\b|\bby +\d",
    ),
    (
        "subday",
        r"\d:\d|\b(?:morning|afternoon|evening|night|noon|midnight|am|pm|hours?|minutes?|o'clock)\b",
    ),
    (
        "reporting",
        r"\b(?:announc\w*|report\w*|record\w*|confirm\w*|verif\w*|claim\w*|rumou?rs?|stated|said|showed that|according to)\b",
    ),
    (
        "pronoun",
        r"\b(?:I|we|me|us|he|she|it|him|her|you|they|them|who|this|that|these|those|none|(?:some|any|every|no)(?:one|body))\b",
    ),
    ("nominal_negation", r"^(?:no|not|neither|never)\b"),
    ("calendar_precision", rf"\b(?:in|on|by) +(?:{'|'.join(source.MONTHS)})\b"),
)


def _check(clause, anchor):
    for reason, cue in CUES:
        if re.search(cue, clause, re.IGNORECASE):
            return reason, None
    dates = list(DAY.finditer(clause))
    if len(dates) > 1:
        return "multiple_dates", None
    day = None
    if dates:
        match = dates[0]
        if match.start() == 0:
            clause = clause[match.end() :].removeprefix(",").strip()
        elif match.end() == len(clause):
            clause = clause[: match.start()].strip()
        else:
            return "attachment", None
        try:
            day = source.resolve(match[1], anchor)
        except OverflowError:
            day = source.UNKNOWN
        if day == source.UNKNOWN:
            return "unresolved_day", None

    nominal = revision.NOUN.fullmatch(clause.removeprefix("The "))
    if nominal:
        aux = nominal["sign"]
    else:
        finite = next((m for rule in FINITE if (m := rule.fullmatch(clause))), None)
        if not finite:
            return "outside_grammar", None
        aux = finite["aux"]
    aux = (aux or "").strip()
    if aux not in {
        "",
        "had",
        "has",
        "was",
        "did",
        "did not",
        "didn't",
        "never",
        "not",
        "had not",
        "has not",
        "was not",
        "wasn't",
        "was never",
    }:
        return "unsupported_auxiliary", None
    negative = bool(re.search("not|n't|never", aux))
    if negative and day is None:
        # A bare denial does not specify an interval over which nothing happened.
        return "unbounded_denial", None
    return None, (negative, day)


def extract(text, *, anchor=None):
    """Return unverified Q66 revision events, or defer the whole document.

    Dropping a single unsafe clause could turn a conflict into an assertion.
    Do not pass withheld events to the claim reader, even as negative evidence.
    """

    def defer(reason):
        return {"events": [], "verified": False, "deferred": True, "reason": reason}

    if not isinstance(text, str) or len(text) > 1024 or not text.strip():
        return defer("input_bound")
    if anchor is not None:
        if not isinstance(anchor, str) or not re.fullmatch(ISO, anchor):
            return defer("invalid_anchor")
        try:
            date.fromisoformat(anchor)
        except ValueError:
            return defer("invalid_anchor")
    sentences = text.strip().removesuffix(".").split(".")
    if len(sentences) > 4:
        return defer("input_bound")
    expected = []
    for sentence in sentences:
        reason, signature = _check(sentence.strip(), anchor)
        if reason:
            return defer(reason)
        expected.append(signature)
    trace = revision.extract(text, anchor=anchor)
    observed = [(e["frame"]["negative"], e["frame"]["day"]) for e in trace["events"]]
    if observed != expected:
        return defer("reader_disagreement")
    return dict(trace, deferred=False, reason=None)


def measure(rows):
    """No credit for abstention, even on an empty reference. Count occurrences."""

    def bag(frames):
        return Counter(tuple(f[k] for k in source.FIELDS) for f in frames)

    counts, reasons = Counter(), Counter()
    for r in rows:
        text, anchor = r["text"], r["anchor"]
        guarded = extract(text, anchor=anchor)
        ref = bag(r["facts"])
        base = bag(source.asserted(revision.extract(text, anchor=anchor)))
        kept = bag(source.asserted(guarded))
        deferred = guarded["deferred"]
        counts.update(
            documents=1,
            gold=ref.total(),
            revision_exact=base == ref,
            revision_matched=(base & ref).total(),
            deferred=deferred,
            deferred_empty=deferred and not ref,
            lost_correct_nonempty=deferred and bool(ref) and base == ref,
            answered=not deferred,
            answered_exact=not deferred and kept == ref,
            retained_matches=(kept & ref).total(),
            extra=(kept - ref).total(),
        )
        if deferred:
            reasons[guarded["reason"]] += 1
    return dict(counts, deferrals=dict(reasons))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    folder = parser.parse_args().work
    result = {
        name: measure(json.loads((DATA / f"{name}.json").read_text()))
        for name in ("panel", "challenge")
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "scope.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
