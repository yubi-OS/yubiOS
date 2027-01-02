"""Held-out Q57 wording. Rendering sees only the six asserted fields and style."""

from q55_frames import FIELDS, PAST

PART = {**PAST, "give": "given", "show": "shown"}
NUMBERS = [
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


def render(f, voice, order, variant):
    """Voice and mention order describe the transfer clause.

    Negate the entire proposition in passive forms. "Exactly three maps
    were not sent" could instead quantify the unsent maps.
    """
    a, b, verb, count, item, neg = (f[k] for k in FIELDS)
    if (
        voice not in ("active", "passive")
        or order not in ("actor_first", "recipient_first")
        or variant not in range(4)
    ):
        raise ValueError("unknown replication wording")
    n = NUMBERS[count] if variant in (1, 3) else str(count)
    obj = f"exactly {n} {item}"
    actor_first = order == "actor_first"
    if voice == "active":
        act = f"did not {verb}" if neg and variant < 2 else PAST[verb]
        if actor_first:
            clause = (
                f"{a} {act} {obj} to {b}"
                if variant % 2 == 0
                else f"{a} {act} {b} {obj}"
            )
        else:
            clause = (
                f"to {b}, {a} {act} {obj}"
                if variant % 2 == 0
                else f"as for {b}, {a} {act} them {obj}"
            )
        if variant < 2:
            return clause[0].upper() + clause[1:] + "."
    else:
        if actor_first:
            clause = f"{obj} were {PART[verb]} by {a} to {b}"
        elif variant % 2 == 0:
            clause = f"{obj} were {PART[verb]} to {b} by {a}"
        else:
            clause = f"{b} was {PART[verb]} {obj} by {a}"
    denial = "not " if neg else ""
    if variant == 0:
        return f"It is {denial}the case that {clause}."
    if variant == 1:
        return f"The claim that {clause} is {denial}correct."
    if variant == 2:
        return f"It is {denial}true that {clause}."
    statement = clause[0].upper() + clause[1:]
    return f'The statement "{statement}" is {denial}accurate.'


def stress():
    """Unrepresentable reports for abstention checks outside the primary wave."""
    return [
        "Bela sent Mina exactly two maps.",
        "Doris did not lend Kian exactly four tickets.",
        "To Bruno, Zara sold six books.",
        "Exactly seven cards were given to Uma by Finn.",
        "Leo mailed five photos to Mae.",
        "Anya showed Ellis three keys.",
        "To Vera, Noel sent eight letters.",
        "Rosa was lent exactly nine coins by Ian.",
        "Ezra did not sell Liv eleven stamps.",
        "Otis gave Bea ten posters.",
        "Exactly three maps were mailed by Nico to Ada.",
        "It is not true that Inez showed Theo two tickets.",
        "Aria donated four books to Zane.",
        "Hugo did not return seven cards to June.",
        "Iris entrusted three photos to Kai.",
        "To Cleo, Milo delivered five keys.",
        "Nora forwarded exactly two letters to Luca.",
        "Eight coins were handed to Esme by Omar.",
        "Ravi distributed nine stamps to David.",
        "Tess leased ten posters to Priya.",
        "Zane did not promise Aria six maps.",
        "June offered Hugo exactly three tickets.",
        "Iris was awarded five books by Kai.",
        "Cleo allocated exactly four cards to Milo.",
    ]
