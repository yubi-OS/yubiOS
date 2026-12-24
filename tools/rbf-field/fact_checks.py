"""Closed proposition tests. Unknown wording is unresolved, never judged false by default."""

import re
from collections import Counter
from integration_data import get, c
from grounded import expand

# Positive reference constructions, written before scoring. Foils come from the card bank.
PATTERNS = {
    "AssessAction": r"form(?:ing|s)? (?:one s |an )?opinion reaction or sentiment",
    "DefinedTermSet": r"(?:collection|set) of defined terms",
    "ITNonprofitType": r"non ?profit organization type originat(?:ing from|es in) italy",
    "MeasurementMethodEnum": r"enumerations? (?:s )?for use with measurement ?method",
    "Quiz": r"test of knowledge skills and abilities",
    "BuyAction": r"(?:giving money to a seller in exchange for goods or services|buyer pays (?:a |the )?seller for goods or services)",
    "TextObject": r"(?:a |the )text file|file contains text",
    "PodcastSeries": r"episodic series of digital audio or video (?:files which a user can download|can be downloaded)",
    "OnlineBusiness": r"(?:an |a particular )online business|business operates online",
    "ItemAvailability": r"list of possible product availability options",
    "ReviewNewsArticle": r"news ?article (?:and criticreview )?provid(?:ing|es) a professional critic s assessment",
    "TakeAction": r"(?:gaining|gains) ownership of an object from an origin",
    "DonateAction": r"(?:providing|provides|gives) goods services or money without compensation",
    "LegislationObject": r"(?:file containing a legislation|file contains legislation)",
    "OrganizeAction": r"(?:supervising controlling one or more objects|agent supervises an object)",
    "Offer": r"offer to transfer some rights to an item or to provide a service",
    "ItemList": r"list of items",
    "AgreeAction": r"express(?:es|ing) a consistency of opinion with the object",
    "FoodEstablishmentReservation": r"reservation to dine at a food related business",
    "DigitalDocumentPermissionType": r"permission which can be granted for accessing a digital document",
    "MiddleSchool": r"middle school (?:typically )?for children",
    "QualitativeValue": r"predefined value for a product characteristic",
    "Newspaper": r"publication containing information about varied topics that are pertinent to general information a geographic area",
    "IgnoreAction": r"intentionally disregard(?:s|ing) the object",
}


def norm(s):
    return " ".join(re.findall("[a-z0-9]+", s.lower()))


def has(s, t):
    return " " + norm(t) + " " in " " + norm(s) + " "


def card_status(card, s):
    gold = card["verified"]
    phrases = expand(card["concepts"], card["templates"])
    yes = no = False
    for piece in re.split(r"[.!?;\n]", s):
        line = norm(piece)
        negative = bool(
            re.search(r"\b(?:not|never|cannot|no|isn t|doesn t|false)\b", line)
        )
        hit = has(line, phrases[gold]) or re.search(
            r"\b(?:" + PATTERNS[card["term"]] + r")\b", line
        )
        if has(line, phrases[1 - gold]) or (negative and hit):
            no = True
        elif hit:
            yes = True
    return (
        "conflict"
        if yes and no
        else "contradiction" if no else "supported" if yes else "unresolved"
    )


def triple_status(line, a, v, b):
    def hit(x, y):
        # Restricted past-tense frames with identical past participles.
        return any(
            has(line, p)
            for p in [f"{x} {v} {y}", f"{x} who {v} {y}", f"{y} was {v} by {x}"]
        )

    pos, neg = hit(a, b), hit(b, a)
    if pos and neg:
        return "conflict"
    if re.search(r"\b(not|never|cannot|no|false)\b", norm(line)):
        return "unresolved"
    return "supported" if pos else "contradiction" if neg else "unresolved"


def score(cards, lines):
    return dict(Counter(card_status(a, b) for a, b in zip(cards, lines, strict=True)))


def controls():
    rows = {r["term"]: r["text"] for r in c.bank()[0]}
    cards = get("grounded/cards.json")
    assert set(PATTERNS) == {a["term"] for a in cards}
    data = []
    for i, card in enumerate(cards):
        a, b = expand(card["concepts"], card["templates"])[:: 1 - 2 * card["verified"]]
        src = rows[card["term"]]
        data.append(
            [
                src,
                a,
                b,
                "It is false that " + a,
                a + " " + b,
                rows[cards[i - 1]["term"]],
            ]
        )
    expected = [
        "supported",
        "supported",
        "contradiction",
        "contradiction",
        "conflict",
        "unresolved",
    ]
    for ca, row in zip(cards, data):
        for s, want in zip(row, expected):
            got = card_status(ca, s)
            assert got == want, (ca["term"], got, want, s[:120])
    return {
        key: score(cards, lines)
        for key, lines in zip(
            ["source", "restatement", "foil", "negation", "both", "shift"], zip(*data)
        )
    }


if __name__ == "__main__":
    print(controls())


def bindings(text, expected):
    """Strict assignment language for numeric slots. Reject conflicting extras."""
    facts = {}
    for piece in re.split(r"[;\n]", text):
        match = re.fullmatch(
            r"\s*([A-Za-z_][A-Za-z_0-9]*)\s*=\s*([+-]?\d+)\s*([a-zA-Z%]*)\s*", piece
        )
        if not match:
            return "unresolved"
        key, val, unit = match.groups()
        pair = (int(val), unit)
        if key in facts and facts[key] != pair:
            return "conflict"
        facts[key] = pair
    if facts == expected:
        return "supported"
    return (
        "contradiction"
        if any(key in expected and expected[key] != v for key, v in facts.items())
        else "unresolved"
    )
