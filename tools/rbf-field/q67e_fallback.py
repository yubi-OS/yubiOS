"""Generate Q67e's independent synthetic stress cases. No model or data dependencies.

A is correspondence and B is a shift handover. Each collection has 32 fixed
constructions and six related instances per construction. A and B share the
experimental factors, so neither is a statistical replication of the other.
This fixture cannot measure human agreement, natural prevalence or power.
"""

import json
import re
from datetime import date

PEOPLE = {
    "A": ["Aria", "Milo", "Iris", "Zane", "Luca", "Esme", "Tess", "Hugo"],
    "B": ["Nora", "Omar", "Ravi", "June", "Kai", "Cleo", "David", "Priya"],
}
UNFAMILIAR = {
    "A": ["Saskia", "Nikos", "Bryony", "Maren", "Dario", "Gavin", "Linnea", "Paolo"],
    "B": ["Soraya", "Stefan", "Juno", "Neville", "Mabel", "Leif", "Nadia", "Hector"],
}
ITEMS = {
    "A": ["books", "posters", "maps", "tickets", "cards"],
    "B": ["photos", "keys", "letters", "coins", "stamps"],
}
NEW_ITEMS = {"A": "watercolors", "B": "timers"}
WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
]
PAST = {
    "give": "gave",
    "send": "sent",
    "lend": "lent",
    "show": "showed",
    "mail": "mailed",
    "sell": "sold",
}
PART = {**PAST, "give": "given", "show": "shown"}
VERBS = tuple(PAST)
EXTRA = {
    "A": ("donate", "donated"),
    "B": ("dispatch", "dispatched"),
}
SENSE = {
    "give": "gift",
    "send": "dispatch",
    "lend": "temporary loan",
    "show": "display",
    "mail": "postal dispatch",
    "sell": "sale",
    "receive": "receipt",
    "donate": "donation",
    "dispatch": "dispatch",
}

# Each marked word is a predicate, in order of appearance. The markers are
# removed before measuring spans and never appear in the released text.
FORMS = (
    (
        "direct",
        "You asked about the parcel. {a} |{p}| {n} {i} to {b}. I hope that clears it up.",
        "Handover entry {ref}. {a} |{p}| {n} {i} to {b}.",
    ),
    (
        "double_object",
        "A small detail I forgot to mention when I wrote last. {a} |{p}| {b} {n} {i}.",
        "{a} |{p}| {b} {n} {i}. Initial the line when the totals agree.",
    ),
    (
        "item_passive",
        "As for the missing line in your copy, {n} {i} were |{part}| to {b} by {a}.",
        "The discrepancy is accounted for. The {n} {i} were |{part}| by {a} to {b}.",
    ),
    (
        "recipient_passive",
        "Just to get the names straight, {b} was |{part}| {n} {i} by {a}.",
        "Register amended after review. {b} was |{part}| {n} {i} by {a}.",
    ),
    (
        "recipient_focus",
        "It was {b} whom {a} |{p}| {n} {i} to. I mixed up the envelopes.",
        "The person to whom {a} |{p}| {n} {i} was {b}. Use that spelling on the card.",
    ),
    (
        "number_words",
        "You can put your mind at rest. {a} |{p}| {w} {i} to {b}.",
        "Reconciliation complete. {a} |{p}| exactly {w} {i} to {b}.",
    ),
    (
        "background_denial",
        "I haven't heard from the printer, but {a} |{p}| {n} {i} to {b}.",
        "{a} |{p}| {n} {i} to {b}. The scanner did not record the initials.",
    ),
    (
        "plan_first",
        "There is still a suggestion that {c} might {v2} {m} {j} to {b}. What actually happened was that {a} |{p}| {n} {i} to {b}.",
        "Pending only, {c} may {v2} {m} {j} to {b}. The completed entry confirms that {a} |{p}| {n} {i} to {b}.",
    ),
    (
        "question_last",
        "{a} |{p}| {n} {i} to {b}. Do you know whether {b} {p2} {m} {j} to {a}?",
        "Confirmed entry. {a} |{p}| {n} {i} to {b}. Open question for relief. Did {b} {v2} {m} {j} to {a}?",
    ),
    (
        "denial",
        "Let me correct one thing. {a} did not |{v}| {n} {i} to {b}.",
        "Verified correction for file {ref}. {a} did not |{v}| {n} {i} to {b}.",
    ),
    (
        "negative_passive",
        "The {n} {i} were not |{part}| to {b} by {a}. I checked this myself.",
        "After comparing both ledgers, we verified that the {n} {i} were not |{part}| by {a} to {b}.",
    ),
    (
        "dated",
        "On {date}, {a} |{p}| {n} {i} to {b}. I have the date in my diary.",
        "{a} |{p}| {n} {i} to {b} on {date}. Carry that date into the index.",
    ),
    (
        "dated_negative",
        "I can only answer for {date}. On that day, {a} did not |{v}| {n} {i} to {b}.",
        "For {date} only, {a} did not |{v}| {n} {i} to {b}. Other days are outside this check.",
    ),
    (
        "relative_day",
        "Yesterday {a} |{p}| {n} {i} to {b}. Sorry this note has no date.",
        "Undated slip. {a} |{p}| {n} {i} to {b} yesterday.",
    ),
    (
        "unrelated_date",
        "My appointment is on {date}. On a different subject, {a} |{p}| {n} {i} to {b}.",
        "The next audit is due on {date}. Separate undated entry. {a} |{p}| {n} {i} to {b}.",
    ),
    (
        "receipt",
        "{b} |received| {n} {i} from {a}. I'm glad you asked me to double-check.",
        "Inbound count verified. {b} |received| {n} {i} from {a}. Mode of transport unspecified.",
    ),
    (
        "unfamiliar_predicate",
        "{a} |{extra}| {n} {i} to {b}. I thought you'd want to know.",
        "Movement confirmed under entry {ref}. {a} |{extra}| {n} {i} to {b}.",
    ),
    (
        "unfamiliar_names",
        "You'll remember the two visitors. {a} |{p}| {n} {i} to {b}.",
        "Visiting staff involved. {a} |{p}| {n} {i} to {b}. Spellings checked in person.",
    ),
    (
        "unfamiliar_item",
        "For the exhibition, {a} |{p}| {n} {i} to {b}. Please keep this note.",
        "{a} |{p}| {n} {i} to {b}. The inventory code needs updating.",
    ),
    (
        "shared_predicate",
        "For the two separate accounts, {a} |{p}| {n} {i} to {b} and {m} {j} to {c}.",
        "Separate allocations checked. {a} |{p}| {b} {n} {i} and {c} {m} {j}.",
    ),
    (
        "two_subjects",
        "{a} |{p}| {n} {i} to {b}. In a separate transaction, {c} |{p2}| {m} {j} to {a}.",
        "Close both lines. {a} |{p}| {n} {i} to {b}, and {c} |{p2}| {m} {j} to {a}.",
    ),
    (
        "reciprocal",
        "First {a} |{p}| {n} {i} to {b}. Later {b} |{p2}| {m} {j} to {a}.",
        "Record each direction separately. {b} |{p2}| {m} {j} to {a} after {a} |{p}| {n} {i} to {b}.",
    ),
    (
        "mixed_polarity",
        "{a} |{p}| {n} {i} to {b} but did not |{v2}| {m} {j} to {c}. That distinction matters.",
        "{a} did not |{v2}| {m} {j} to {c}. The confirmed line is that {a} |{p}| {n} {i} to {b}.",
    ),
    (
        "two_dates",
        "On {date}, {a} |{p}| {n} {i} to {b}. On {other}, {a} |{p2}| {m} {j} to {b}.",
        "The {m} {j} were |{part2}| to {b} by {a} on {other}. Earlier, on {date}, {a} |{p}| {n} {i} to {b}.",
    ),
    (
        "disputed",
        "Two letters disagree about the same line. The first says {a} |{p}| {n} {i} to {b}. The second says {a} did not |{v}| {n} {i} to {b}. I cannot settle it.",
        "Unresolved conflict on a single transaction. Log A says {a} |{p}| {n} {i} to {b}. Log B says {a} did not |{v}| {n} {i} to {b}.",
    ),
    (
        "explicit_absence",
        "I checked the whole visit. There were no transfers of any kind between {a} and {b} during it.",
        "Complete shift audit. No transfers took place in either direction between {a} and {b} on this shift.",
    ),
    (
        "missing_information",
        "Please put {a} and {b} on the seating chart. I'll write again after the concert.",
        "Station {ref} needs a new clock. The desk roster lists {a} and {b}.",
    ),
    (
        "question",
        "Did {a} {v} {n} {i} to {b}? I'm trying to piece the story together.",
        "Check with the desk. Were {n} {i} {part} to {b} by {a}?",
    ),
    (
        "plan",
        "{a} intends to {v} {n} {i} to {b}. I'll let you know how it goes.",
        "Proposed for the next shift. {a} is scheduled to {v} {n} {i} to {b}.",
    ),
    (
        "attribution",
        "{c} says that {a} {p} {n} {i} to {b}. I have no way of confirming that account.",
        "Unverified telephone report from {c}. The caller claims that {a} {p} {n} {i} to {b}.",
    ),
    (
        "uncertain_actor",
        "Either {a} or {c} {p} {n} {i} to {b}. I don't know which of them it was.",
        "Origin field unreadable. One of {a} and {c} {p} {n} {i} to {b}, but the log cannot tell us which.",
    ),
    (
        "conditional",
        "If {a} {p} {n} {i} to {b}, could you find out when? I don't know if it happened.",
        "If {a} {p} {n} {i} to {b}, open a ticket. Whether this happened remains undetermined.",
    ),
)

STATES = {
    "disputed": "conflict",
    "explicit_absence": "absence",
    "missing_information": "missing",
    "question": "defer",
    "plan": "planned",
    "attribution": "reported",
    "uncertain_actor": "defer",
    "conditional": "defer",
}


def _row(collection, f, j):
    family, letter, handover = FORMS[f]
    b_side = collection == "B"
    people = (UNFAMILIAR if family == "unfamiliar_names" else PEOPLE)[collection]
    start = (f + 3 * j + 2 * b_side) % 8
    a, b, c = (people[(start + k) % 8] for k in (0, 1 + f % 4, 5 + j % 3))
    v, v2 = (VERBS[(j + f + k + int(b_side)) % 6] for k in (0, 1 + f % 5))
    n = 2 + (3 * f + 7 * j + int(b_side)) % 10
    m = 2 + (n - 2 + 1 + j) % 10
    i, item2 = (ITEMS[collection][(f + j + k) % 5] for k in (0, 1 + j % 4))
    if family == "unfamiliar_item":
        i = NEW_ITEMS[collection]
    day = date(2026, 1 + 5 * b_side + f % 5, 2 + 3 * j)
    other = day.replace(day=day.day + 1)

    def show(d):
        return (
            d.isoformat()
            if b_side
            else f"{d.day} {('January', 'February', 'March', 'April', 'May')[d.month - 1]} {d.year}"
        )

    marked = (handover if b_side else letter).format(
        a=a,
        b=b,
        c=c,
        v=v,
        v2=v2,
        p=PAST[v],
        p2=PAST[v2],
        part=PART[v],
        part2=PART[v2],
        n=n,
        m=m,
        w=WORDS[n],
        i=i,
        j=item2,
        ref=f"R{f + 1:02d}{j + 1}",
        extra=EXTRA[collection][1],
        date=show(day),
        other=show(other),
    )
    text = marked.replace("|", "")
    spans = []
    for k, match in enumerate(re.finditer(r"\|([^|]+)\|", marked)):
        pos = match.start() - 2 * k
        word = match.group(1)
        if text[pos : pos + len(word)] != word:
            raise ValueError("predicate offset mismatch")
        spans.append([pos, pos + len(word)])
    state = STATES.get(family, "asserted")

    def event(
        k,
        actor=a,
        recipient=b,
        verb=v,
        count=n,
        item=i,
        *,
        negative=False,
        when=None,
        allocation=1,
        owner="narrator",
    ):
        return {
            "span": spans[k],
            "identity": f"{spans[k][0]}.{allocation}",
            "owner": owner,
            "actor": actor,
            "recipient": recipient,
            "verb": verb,
            "sense": SENSE[verb],
            "item": item,
            "count": count,
            "negative": negative,
            "day": when,
            "anchor": "unknown" if when == "unknown" else None,
            "scope": "event day" if when else "event",
        }

    events = []
    if state == "asserted":
        verb = {"unfamiliar_predicate": EXTRA[collection][0], "receipt": "receive"}.get(
            family, v
        )
        when = {
            "dated": day.isoformat(),
            "dated_negative": day.isoformat(),
            "relative_day": "unknown",
            "two_dates": day.isoformat(),
        }.get(family)
        reverse = b_side and family in {"reciprocal", "mixed_polarity", "two_dates"}
        events.append(
            event(
                int(reverse),
                verb=verb,
                negative=family in {"denial", "negative_passive", "dated_negative"},
                when=when,
            )
        )
        if family == "shared_predicate":
            events.append(event(0, a, c, v, m, item2, allocation=2))
        if family == "two_subjects":
            events.append(event(1, c, a, v2, m, item2))
        if family == "reciprocal":
            events.append(event(int(not reverse), b, a, v2, m, item2))
        if family == "mixed_polarity":
            events.append(event(int(not reverse), a, c, v2, m, item2, negative=True))
        if family == "two_dates":
            events.append(
                event(int(not reverse), a, b, v2, m, item2, when=other.isoformat())
            )
        if reverse:
            events.reverse()
    if state == "conflict":
        owners = ("Log A", "Log B") if b_side else ("first letter", "second letter")
        first = event(0, owner=owners[0])
        second = event(1, owner=owners[1], negative=True)
        second["identity"] = first["identity"]
        events.extend([first, second])
    alternatives = []
    if state in {"conflict", "defer"}:
        alternatives = [
            f"{a} {PAST[v]} {n} {i} to {b}.",
            f"{a} did not {v} {n} {i} to {b}.",
        ]
        if family == "uncertain_actor":
            alternatives[1] = f"{c} {PAST[v]} {n} {i} to {b}."
    return {
        "id": f"{collection}-{f + 1:02d}-{j + 1:02d}",
        "origin": "synthetic",
        "collection": collection,
        "family": family,
        "cluster": f"{collection}-{family}",
        "text": text,
        "state": state,
        "events": events,
        "evidence": [] if state == "missing" else [[0, len(text)]],
        "alternatives": alternatives,
    }


def panel():
    return [_row(c, f, j) for c in "AB" for f in range(len(FORMS)) for j in range(6)]


if __name__ == "__main__":
    print(json.dumps(panel(), sort_keys=True, ensure_ascii=False, indent=2))
