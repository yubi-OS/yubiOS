"""Cross subject voice with mention order on held-out transfers.

One event per unordered name pair. Each four-row block keeps its meaning,
time phrase and number spelling fixed. The active order contrast moves the
recipient phrase to the front. The passive contrast swaps two prepositional
phrases. These are controlled constructions, not four independent draws.
"""

import json
import random
from pathlib import Path

from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE, challenge

HERE = Path(__file__).resolve().parent
WORDS = [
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
PARTICIPLES = {**PAST, "give": "given", "show": "shown"}
WHEN = (
    "after rehearsal",
    "on Tuesday afternoon",
    "during the spring fair",
    "before the office closed",
    "on the last day of term",
    "shortly before noon",
    "over the holiday weekend",
    "at the end of the conference",
)


def _signature(row):
    pair = frozenset((row["actor"], row["recipient"]))
    return pair, row["verb"], row["item"], row["count"]


def _blocks():
    # All training frames are within a name group. Earlier test frames are
    # excluded even if the two people were reversed or polarity changed.
    excluded = {_signature(r) for r in challenge()}
    for name in ("q55_phrases", "q55b_blind", "q56_blind", "q56v_blind"):
        prior = json.loads((HERE / f"{name}.json").read_text(encoding="utf-8"))
        excluded.update(_signature(r) for r in prior)

    rng = random.Random(56137)
    for stratum in range(4):
        # Every person appears twice per role and polarity across 64 events.
        pairs = [
            (b, a) if stratum % 2 else (a, b)
            for i, a in enumerate(PEOPLE[:8])
            for j, b in enumerate(PEOPLE[8:])
            if (i + j) % 4 == stratum
        ]

        def balanced(values, stratum=stratum):
            deck = [values[(16 * stratum + j) % len(values)] for j in range(16)]
            rng.shuffle(deck)
            return deck

        verbs = balanced(tuple(PAST))
        items = balanced(ITEMS)
        times = balanced(WHEN)
        spelled = balanced((False, True))
        for _ in range(100):
            counts = balanced(NUMBERS)
            if all(
                (frozenset(pair), verbs[j], items[j], counts[j]) not in excluded
                for j, pair in enumerate(pairs)
            ):
                break
        else:
            raise ValueError("unable to assign disjoint balanced counts")
        for j, (actor, recipient) in enumerate(pairs):
            yield (
                {
                    "actor": actor,
                    "recipient": recipient,
                    "negative": stratum >= 2,
                    "verb": verbs[j],
                    "item": items[j],
                    "count": counts[j],
                },
                times[j],
                spelled[j],
            )


def rows():
    result = []
    for group, (frame, when, spelled) in enumerate(_blocks()):
        a, b, v = frame["actor"], frame["recipient"], frame["verb"]
        count = frame["count"]
        number = WORDS[count - 2] if spelled else str(count)
        obj = f"{number} {frame['item']}"
        active = f"did not {v}" if frame["negative"] else PAST[v]
        passive = ("were not " if frame["negative"] else "were ") + PARTICIPLES[v]
        variants = (
            ("active", "actor_first", f"{a} {active} {obj} to {b}"),
            ("active", "recipient_first", f"To {b}, {a} {active} {obj}"),
            ("passive", "actor_first", f"{obj.capitalize()} {passive} by {a} to {b}"),
            (
                "passive",
                "recipient_first",
                f"{obj.capitalize()} {passive} to {b} by {a}",
            ),
        )
        for cell, (voice, order, phrase) in enumerate(variants):
            result.append(
                {
                    **frame,
                    "id": f"factor-{group:02d}-{cell}",
                    "group": group,
                    "voice": voice,
                    "order": order,
                    "text": f"{phrase} {when}.",
                }
            )
    return result
