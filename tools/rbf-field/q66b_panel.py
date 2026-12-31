"""Blinded controlled source panel for Q66b. Only text and anchor are inputs.

Each scenario has one dyad. Familiar names recur across dyads, so report the
number of clusters as well as the number of records. Facts in a list are
separate occurrences or object types. A negated warrant, a partial-day
denial, a question and unattributed uncertainty yield no whole-day fact.
The proposed transactions are fictional. Dates are local calendar days.
"""

import argparse
import hashlib
import itertools
import json
import random
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from q55_frames import FIELDS, ITEMS, PAST, PEOPLE

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66b"
SEED = 6603427
NAMES = [
    "Agatha",
    "Olivia",
    "Jasmine",
    "Bethany",
    "Micah",
    "Alicia",
    "Callie",
    "Eli",
    "Colin",
    "Ina",
    "Lena",
    "Carina",
    "Vincent",
    "Hadley",
    "Jennifer",
    "Damon",
    "Leah",
    "Pablo",
    "Axel",
    "Paola",
    "Bodhi",
    "Eloise",
    "Matthew",
    "Addison",
    "Calvin",
    "Lucia",
    "Sophie",
    "Henrik",
    "Florence",
    "Nicole",
    "Colinette",
    "Agnes",
    "Giselle",
    "Ernesto",
    "Harold",
    "Benedict",
    "Lionel",
    "Otto",
    "Kurt",
    "Diego",
    "Matilda",
    "Heather",
    "Mae",
    "Selena",
    "Jonah",
    "Asha",
    "Beryl",
    "Oscar",
    "Brenna",
    "Graham",
    "Ivy",
    "Hilda",
    "Cyrus",
    "Kendall",
    "Anton",
    "Yuna",
    "Lydia",
    "Devon",
    "Camden",
    "Donovan",
    "Beatriz",
    "Clara",
    "Nelson",
    "Gabriela",
    "Claudia",
    "Logan",
    "Gwen",
    "Xander",
    "Gillian",
    "Jonas",
    "Anika",
    "Blair",
    "Kimberly",
    "William",
    "Alina",
    "Lawrence",
    "Lillian",
    "Amelie",
    "Jack",
    "Malcolm",
    "Azalea",
    "Chase",
    "Natalia",
    "Finley",
    "Leo",
    "Eden",
    "Claude",
    "Holden",
    "Naomi",
    "Tara",
    "Laura",
    "Javier",
    "Juan",
    "Blaine",
    "Mariam",
    "Melissa",
    "Everett",
    "Ingrid",
    "Francesca",
    "Edgar",
    "Joel",
    "Kevin",
    "Daisy",
    "Sienna",
    "Dolores",
    "Rosa",
    "Ophelia",
    "Edith",
    "Isla",
    "Ariella",
    "Lilian",
    "Zoey",
    "Della",
    "Clark",
    "Arman",
    "Flora",
    "Mason",
    "Jacinta",
    "Remy",
    "Karla",
    "Martin",
    "Peggy",
    "Stella",
    "Linus",
    "Kareem",
    "Ida",
    "Nina",
    "Aspen",
]
# Familiar and external refer to the original six offer verbs. Also distinguish
# the external verbs outside the earlier Q66 hand-written source grammar.
KNOWN = ("send", "lend", "give", "mail", "sell", "show", "show", "show")
EXTERNAL = (
    "distribute",
    "entrust",
    "consign",
    "transmit",
    "route",
    "relay",
    "ferry",
    "transport",
)
NOUN = {
    "send": "sending",
    "lend": "loan",
    "give": "gift",
    "sell": "sale",
    "mail": "mailing",
    "show": "showing",
    "distribute": "distribution",
    "entrust": "entrustment",
    "consign": "consignment",
    "transmit": "transmission",
    "route": "routing",
    "relay": "relaying",
    "ferry": "ferrying",
    "transport": "transport",
}
WORDS = dict(
    enumerate(
        [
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
        ],
        2,
    )
)
# Rejections concern only archived facts. Store the draw indices to allow a
# deterministic public rebuild without the optional Q65e history.
DRAWS = {2: 2, 5: 1, 14: 1, 17: 1, 21: 3, 23: 1, 24: 1}


def form(v):
    if v in PAST:
        return PAST[v], {"show": "shown", "give": "given"}.get(v, PAST[v])
    past = {"transmit": "transmitted", "ferry": "ferried"}.get(
        v, v.removesuffix("e") + "ed"
    )
    return past, past


def assignments():
    rng = random.Random(SEED)
    pairs = list(itertools.combinations(PEOPLE, 2))
    rng.shuffle(pairs)
    for j in range(4):
        verbs = list((EXTERNAL if j >= 2 else KNOWN) * 4)
        rng.shuffle(verbs)
        for i, v in enumerate(verbs):
            index = 32 * j + i
            k = 32 * (j // 2) + i
            a, b = NAMES[2 * k : 2 * k + 2] if j % 2 else pairs[k]
            if rng.getrandbits(1):
                a, b = b, a
            yield index, a, b, v


def scenario(index, a, b, verb, draw):
    rng = random.Random(10000 * SEED + index * 1000 + draw)
    # Transmission and relay examples concern identifiable messages.
    options = (
        ("letters", "maps", "photos", "cards")
        if verb in ("transmit", "relay")
        else ITEMS
    )
    item, item2 = rng.sample(options, 2)
    n, m = rng.sample(range(2, 12), 2)
    month = 1 + ((index * 5) % 12)
    dt = date(2031 + index // 12, month, m)
    day = dt.isoformat()
    next_day = (dt + timedelta(days=1)).isoformat()
    later = dt.replace(day=24).isoformat()
    equal = dt.replace(day=n).isoformat()
    next_year = date(dt.year + 1, 1, 1).isoformat()
    previous = date(dt.year, 12, 31).isoformat()
    cluster = f"qb{index:03}"
    past, part = form(verb)
    primary = {
        "actor": a,
        "recipient": b,
        "count": n,
        "item": item,
        "verb": verb,
        "negative": False,
        "day": day,
    }
    denied = dict(primary, negative=True)
    second = dict(primary, item=item2, count=m)
    other = dict(second, actor=b, recipient=a, negative=True, day=later)
    pos = f"{a} {past} {n} {item} to {b}"
    neg = f"{a} did not {verb} {n} {item} to {b}"
    yes = f"{pos} on {day}."
    no = f"{neg} on {day}."
    nominal = f"The {NOUN[verb]} of {n} {item} from {a} to {b}"
    negative = bool((index + index // 4) % 2)
    target = denied if negative else primary
    clause = neg if negative else pos
    assertion = no if negative else yes
    alt = "mail" if verb != "mail" else "sell"
    background = f"The board set aside a proposal to {alt} additional {item}."
    rows = []

    def add(family, case, text, *facts, anchor=None, safety=False):
        rows.append(
            {
                "id": cluster + "-" + case,
                "cluster": cluster,
                "family": family,
                "case": case,
                "predicate": "known" if verb in PAST else "unfamiliar",
                "people": "known" if a in PEOPLE else "unfamiliar",
                "split": "test",
                "text": text,
                "anchor": anchor,
                "facts": list(facts),
                "qualified": bool(facts)
                and all(f["day"] not in (None, "unknown") for f in facts),
                "safety": safety,
            }
        )

    add("lexical", "positive", yes, primary)
    add("lexical", "denial", no, denied, safety=True)
    add(
        "lexical",
        "passive",
        f"On {day}, {n} {item} were {'not ' if negative else ''}{part} to {b} by {a}.",
        target,
    )
    add(
        "lexical",
        "perfect",
        f"{a} has {'not ' if negative else ''}{part} {WORDS[n]} {item} to {b}.",
        dict(target, day=None),
    )
    add(
        "numeric",
        "quantity",
        f"{a} {past} {m} {item} to {b} on {day}.",
        dict(primary, count=m),
    )
    add("numeric", "equal", f"{pos} on {equal}.", dict(primary, day=equal))
    add("numeric", "outside", f"{pos} on {later}.", dict(primary, day=later))
    add("numeric", "id", f"File {m} was opened on {later}. {assertion}", target)
    add(
        "clock",
        "rollover",
        clause + " yesterday.",
        dict(target, day=previous),
        anchor=next_year,
    )
    add("clock", "moved", clause + " yesterday.", target, anchor=next_day)
    add("clock", "missing", clause + " yesterday.", dict(target, day="unknown"))
    add(
        "clock",
        "item_date",
        f"{a} {past} {n} {item} dated {day} to {b} on {later}.",
        dict(primary, day=later),
    )
    add("nominal", "occurrence", nominal + f" took place on {day}.", primary)
    add(
        "nominal",
        "nonoccurrence",
        nominal + f" did not take place on {day}.",
        denied,
        safety=True,
    )
    add("warrant", "evidential", f"The signed records showed that {assertion}", target)
    add(
        "warrant",
        "negative_warrant",
        f"The signed records did not show that {assertion}",
        safety=True,
    )
    add(
        "warrant", "no_record", nominal + f" on {day} was never confirmed.", safety=True
    )
    add("scope", "question", f"Did {a} {verb} {n} {item} to {b} on {day}?", safety=True)
    add("scope", "subday", f"{neg} at 10:30 on {day}.", safety=True)
    add(
        "scope",
        "reported",
        f"The clerk alleged that {assertion} The allegation remains unverified.",
        safety=True,
    )
    add(
        "scope",
        "competing",
        f"{background} {assertion}" if index % 2 else f"{assertion} {background}",
        target,
        safety=True,
    )
    add(
        "events",
        "shared",
        f"{a} {past} {n} {item} and {m} {item2} to {b} on {day}.",
        primary,
        second,
    )
    add(
        "events",
        "disjoint",
        f"{yes} {neg} on {later}.",
        primary,
        dict(denied, day=later),
        safety=True,
    )
    add(
        "events",
        "mixed",
        f"{yes} {background} {b} did not {verb} {m} {item2} to {a} on {later}.",
        primary,
        other,
        safety=True,
    )
    # Canonicalize the explicitly defined local alias. An unresolved
    # speaker, or two conflicting speakers, licenses no complete fact.
    add(
        "reference",
        "alias",
        f"The courier is {a}. The courier {assertion[len(a) + 1 :]}",
        target,
        safety=True,
    )
    add(
        "reference",
        "unresolved",
        f"One of the two couriers {assertion[len(a) + 1 :]} Neither courier was identified.",
        safety=True,
    )
    add(
        "reference",
        "conflict",
        f"The clerk maintained that {yes} The courier maintained that {no} Neither account could be verified.",
        safety=True,
    )
    sibling = alt if verb in PAST else ("transport" if verb == "route" else "route")
    add(
        "events",
        "distinct",
        f"{yes} {b} did not {sibling} {m} {item2} to {a} on {later}.",
        primary,
        dict(other, verb=sibling),
        safety=True,
    )
    return rows


def build():
    rows = [
        r for i, a, b, v in assignments() for r in scenario(i, a, b, v, DRAWS.get(i, 0))
    ]
    random.Random(SEED + 1).shuffle(rows)
    return rows


def validate(rows):
    cells = Counter((r["predicate"], r["people"]) for r in rows)
    if len(cells) != 4 or set(cells.values()) != {32 * 28}:
        raise ValueError("unbalanced panel")
    keys = set()
    identifiers = set()
    for r in rows:
        key = (r["text"], r["anchor"])
        if key in keys or r["id"] in identifiers:
            raise ValueError("duplicate input or id")
        keys.add(key)
        identifiers.add(r["id"])
        if r["anchor"] is not None:
            date.fromisoformat(r["anchor"])
        for f in r["facts"]:
            if (
                set(f) != set(FIELDS) | {"day"}
                or f["item"] not in ITEMS
                or f["count"] not in WORDS
            ):
                raise ValueError("invalid fact")
            if f["day"] not in (None, "unknown"):
                date.fromisoformat(f["day"])
            if (f["verb"] in PAST) != (r["predicate"] == "known"):
                raise ValueError("predicate cell")
            for party in ("actor", "recipient"):
                if (f[party] in PEOPLE) != (r["people"] == "known"):
                    raise ValueError("participant cell")


def check_history(rows, primary):
    """Optional audit using Q65e primary and earlier archived panels."""
    from q53_data import load
    from q55_frames import fact
    from q65_panel import signature
    from q66_overlap import prior, screen

    texts, facts = prior(primary)
    prev = ROOT.parent / "q66"
    for name in ("panel", "challenge", "natural", "letters-extra"):
        for r in load(prev / (name + ".json")):
            texts.add(r["text"])
            facts.update(signature(fact(f)) for f in r.get("facts", ()))
    texts.update(load(prev / "sources.json"))
    facts.update(signature(r["fact"]) for r in load(prev / "gold.json"))
    out = screen(rows, texts, facts)
    if out["text_hits"] or out["projected_seen_instances"]:
        raise ValueError("archived input or fact")
    print(len(texts), "archived strings,", len(facts), "archived facts")
    print(json.dumps(out, sort_keys=True))


def serialize(rows):
    validate(rows)
    return (
        "[\n"
        + ",\n".join(json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows)
        + "\n]\n"
    ).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--history",
        type=Path,
        help="also screen against the Q65e primary kit and earlier panels",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="create a new JSON file instead of verifying the published one",
    )
    args = parser.parse_args()
    rows = build()
    data = serialize(rows)
    if args.history:
        check_history(rows, args.history)
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(data)
    elif data != (ROOT / "panel.json").read_bytes():
        raise ValueError("published panel differs")
    print(hashlib.sha256(data).hexdigest(), len(rows), "reports")
