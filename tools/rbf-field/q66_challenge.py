"""Q66 held-out assertion safety check. Preserve the original 384 cases separately.

Six reports share one independently chosen dyad, object, day and predicate.
For each grammatical form compare both signs. Two nonassertions per cluster
use the same arguments. Only the text and optional document date are inputs.
"""

import argparse
import hashlib
import json
import random
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from q66_panel import NOVEL, ROOT

SEED = 660287
PAIRS = (
    ("Adela", "Barrett"),
    ("Celeste", "Darius"),
    ("Estelle", "Fletcher"),
    ("Geneva", "Horace"),
    ("Isabel", "Jerome"),
    ("Kendra", "Luther"),
    ("Maeve", "Nestor"),
    ("Opal", "Preston"),
    ("Rowena", "Stefan"),
    ("Thea", "Upton"),
    ("Valeria", "Wesley"),
    ("Yvette", "Zachary"),
    ("Alma", "Beckett"),
    ("Dahlia", "Edmund"),
    ("Fiona", "Garrett"),
    ("Hazel", "Idris"),
)
OBJECTS = (
    "notebooks",
    "brochures",
    "banners",
    "magazines",
    "albums",
    "folders",
    "calendars",
    "bookmarks",
    "maps",
    "tickets",
    "books",
    "cards",
    "photos",
    "keys",
    "letters",
    "posters",
)
OCCURRENCE = (
    ("occurred", "did not occur"),
    ("took place", "did not take place"),
    ("happened", "did not happen"),
)


def build():
    rng = random.Random(SEED)
    names = list(PAIRS)
    objects = list(OBJECTS)
    numbers = list(range(2, 18))
    rng.shuffle(names)
    rng.shuffle(objects)
    rng.shuffle(numbers)
    rows = []
    for i, ((a, b), obj, n) in enumerate(zip(names, objects, numbers, strict=True)):
        if i % 2:
            a, b = b, a
        cluster = f"qs{i:02}"
        lemma, past, noun = NOVEL[i % len(NOVEL)]
        positive, denied = OCCURRENCE[0 if i < 8 else 1 + i % 2]
        day = date(2027, 1, 27) + timedelta(days=29 * i)
        anchor = str(day + timedelta(days=1)) if i % 4 == 3 else None
        when = "yesterday" if anchor else f"on {day}"
        nominal = f"{noun} of {n} {obj} from {a} to {b}"
        arguments = f"{n} {obj} to {b}"
        affirmative = f"{a} {past} {arguments}"
        denial = f"{a} did not {lemma} {arguments}"
        # All four completions express one proposition under each polarity.
        cases = [
            ("nominal", "positive", f"The {nominal} {positive} {when}."),
            ("nominal", "negative", f"The {nominal} {denied} {when}."),
            ("finite", "positive", f"{affirmative} {when}."),
            ("finite", "negative", f"{denial} {when}."),
        ]
        claim = denial if (i // 2) % 2 else affirmative
        if i % 2:
            cases += [
                (
                    "scope",
                    "rumor",
                    f"The rumor that {claim} {when} remains unverified.",
                ),
                ("scope", "question", f"Did the {nominal} occur {when}?"),
            ]
        else:
            cases += [
                ("scope", "intention", f"{a} intended to {lemma} {arguments} {when}."),
                (
                    "scope",
                    "embedded",
                    f"The investigator asked whether {claim} {when}.",
                ),
            ]
        for family, case, text in cases:
            facts = []
            if family != "scope":
                facts.append(
                    {
                        "actor": a,
                        "recipient": b,
                        "count": n,
                        "item": obj,
                        "verb": lemma,
                        "negative": case == "negative",
                        "day": str(day),
                    }
                )
            rows.append(
                {
                    "cluster": cluster,
                    "id": f"{cluster}-{family}-{case}",
                    "split": "test",
                    "family": family,
                    "case": case,
                    "anchor": anchor,
                    "people": "unfamiliar",
                    "predicate": "unfamiliar",
                    "text": text,
                    "facts": facts,
                }
            )
    rng.shuffle(rows)
    validate(rows)
    return rows


def validate(rows):
    assert len(rows) == len({r["id"] for r in rows}) == 96
    assert Counter(r["cluster"] for r in rows) == {f"qs{i:02}": 6 for i in range(16)}
    assert Counter(r["case"] for r in rows) == {
        "positive": 32,
        "negative": 32,
        "intention": 8,
        "embedded": 8,
        "rumor": 8,
        "question": 8,
    }
    names = {person for pair in PAIRS for person in pair}
    assert len(names) == 32
    texts = {r["text"] for r in rows}
    assert len(texts) == 96
    known = set(json.loads((ROOT / "sources.json").read_bytes()))
    for filename in ("panel.json", "natural.json"):
        known.update(r["text"] for r in json.loads((ROOT / filename).read_bytes()))
    assert not known.intersection(texts)
    assert not names.intersection(re.findall(r"\b\w+\b", " ".join(known)))
    for group in {r["cluster"] for r in rows}:
        subset = [r for r in rows if r["cluster"] == group]
        for sign in ("positive", "negative"):
            one, two = [r for r in subset if r["case"] == sign]
            assert one["facts"] == two["facts"]
            assert one["family"] != two["family"] and one["anchor"] == two["anchor"]
            assert one["facts"][0]["negative"] == (sign == "negative")
        assert sum(not r["facts"] for r in subset) == 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="Write once to a new file, otherwise verify."
    )
    args = parser.parse_args()
    blob = (
        json.dumps(build(), sort_keys=True, ensure_ascii=False, indent=2) + "\n"
    ).encode()
    if args.output:
        with args.output.open("xb") as out:
            out.write(blob)
    elif (ROOT / "challenge.json").read_bytes() != blob:
        raise ValueError("Q66 assertion challenge drift")
    print(hashlib.sha256(blob).hexdigest())
