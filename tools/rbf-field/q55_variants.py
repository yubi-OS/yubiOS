"""Supplementary training utterances, still inside the same two name groups."""

import itertools
import random
import sys
from pathlib import Path

from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE

WORDS = (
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
)


def examples():
    rng = random.Random(55003)
    result = {}
    for group in (PEOPLE[:8], PEOPLE[8:]):
        for a, b in itertools.permutations(group, 2):
            for i in range(10):
                verb = rng.choice(tuple(PAST))
                item = rng.choice(ITEMS)
                count = rng.choice(NUMBERS)
                negative = bool(i % 2)
                n = WORDS[count - 2] if rng.random() < 0.85 else str(count)
                v = "did not " + verb if negative else PAST[verb]
                aux = "weren't" if negative else "were"
                versions = [
                    f"Yesterday, {a} {v} {b} {n} {item}.",
                    f"It was {a} who {v} the {n} {item} to {b}.",
                    f"The {n} {item} {aux} {PAST[verb]} to {b} by {a} last week.",
                    f"In the end, {a} {v} {n} {item} to {b}.",
                    f"On Friday, {a} {v} exactly {n} {item} to {b}.",
                ]
                result[versions[i // 2]] = {
                    "actor": a,
                    "recipient": b,
                    "verb": verb,
                    "count": count,
                    "item": item,
                    "negative": negative,
                    "voice": "passive" if i // 2 == 2 else "active",
                }
    return result


if __name__ == "__main__":
    batches(Path(sys.argv[1]), "aug", list(examples()))
