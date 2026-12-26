"""Matched within-group transfers. Both directions share every token except the names."""

import itertools
import random
import sys
from pathlib import Path

from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55b_generate import PART, WORDS


def templates(v, n, obj, negative):
    past = PAST[v]
    act = "did not " + v if negative else past
    short = "didn't " + v if negative else past
    emphatic = "never " + past if negative else past
    cond = "not " if negative else ""
    aux = "wasn't" if negative else "was"
    plural = "weren't" if negative else "were"
    p = PART[v]
    t = f"{n} {obj}"
    return [
        f"At the community center, A {act} B {t}.",
        f"Last year, A {short} the {t} to B.",
        f"A {act} B the {t} from the collection.",
        f"Contrary to the report, A {emphatic} those {t} to B.",
        f"B {aux} {p} {t} by A during the visit.",
        f"{t.capitalize()} were {cond}{p} to B by A on Tuesday.",
        f"The {t} from the shop {plural} {p} by A to B.",
        f"The {t} in the box were {cond}{p} to B by A.",
        f"It was A who {short} B {t} last week.",
        f"After lunch A {act} {t} to B for the event.",
        f"A {short} {t} to B at the festival.",
        f"B was {cond}{p} the {t} by A.",
        f"Yesterday B {aux} {p} {t} by A.",
        f"The {t} {plural} {p} to B by A after all.",
        f"In the end the {t} were {cond}{p} by A to B.",
        f"As for the {t}, A {short} them to B.",
        f"The statement that A {past} B {t} is {'false' if negative else 'true'}.",
        f"I know that A {act} B {t}.",
        f"To be clear, A {emphatic} B those {t}.",
        f"A did {cond}{v} B {t} on the first day.",
        f"At the meeting, B was {cond}{p} {t} by A.",
        f"The {t} {plural} {p} by A to B for the trip.",
        f"The report says B was {cond}{p} {t} by A.",
        f"Actually, the {t} {plural} {p} to B by A.",
        f"B is the person A {act} {t} to.",
        f"To B, A {emphatic} the {t}.",
        f"A {short} B {t} on the way home.",
        f"A {act} the {t} in question to B yesterday.",
        f"According to the records, B {aux} {p} {t} by A.",
        f"Those {t} were {cond}{p} to B by A.",
        f"After the seminar B was {cond}{p} {t} by A.",
        f"By the end of the month, {t} were {cond}{p} to B by A.",
    ]


PASSIVE = {4, 5, 6, 7, 11, 12, 13, 14, 20, 21, 22, 23, 28, 29, 30, 31}


def references():
    rng = random.Random(5601)
    rows = {}
    for people in (PEOPLE[:8], PEOPLE[8:]):
        for left, right in itertools.combinations(people, 2):
            for j in range(32):
                v = rng.choice(list(PAST))
                n = rng.choice(NUMBERS)
                number = rng.choice((str(n), WORDS[n - 2]))
                obj = rng.choice(ITEMS)
                neg = rng.choice((True, False))
                template = templates(v, number, obj, neg)[j]
                tokens = template.split()
                if (
                    sum(t.rstrip(",.") == "A" for t in tokens) != 1
                    or sum(t.rstrip(",.") == "B" for t in tokens) != 1
                ):
                    raise ValueError(template)
                for a, b in ((left, right), (right, left)):
                    text = " ".join(
                        a + w[1:]
                        if w.rstrip(",.") == "A"
                        else b + w[1:]
                        if w.rstrip(",.") == "B"
                        else w
                        for w in tokens
                    )
                    rows[text] = {
                        "actor": a,
                        "voice": "passive" if j in PASSIVE else "active",
                        "recipient": b,
                        "verb": v,
                        "item": obj,
                        "negative": neg,
                        "count": n,
                    }
    if len(rows) != 3584:
        raise ValueError("duplicate reference")
    return rows


if __name__ == "__main__":
    batches(Path(sys.argv[1]), "matched", list(references()))
