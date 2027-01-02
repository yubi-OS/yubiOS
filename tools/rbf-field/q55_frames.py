"""Reference schema and compositional split. A directional fact includes an exact total."""

import itertools
import random

PEOPLE = (
    "Aria",
    "Hugo",
    "Iris",
    "Milo",
    "Nora",
    "Omar",
    "Ravi",
    "Tess",
    "Zane",
    "June",
    "Kai",
    "Cleo",
    "Luca",
    "Esme",
    "David",
    "Priya",
)
PAST = {
    "send": "sent",
    "lend": "lent",
    "sell": "sold",
    "give": "gave",
    "mail": "mailed",
    "show": "showed",
}
ITEMS = (
    "maps",
    "tickets",
    "books",
    "cards",
    "photos",
    "keys",
    "letters",
    "coins",
    "stamps",
    "posters",
)
NUMBERS = tuple(range(2, 12))
FIELDS = ("actor", "recipient", "verb", "count", "item", "negative")
VALUES = (
    PEOPLE,
    PEOPLE,
    tuple(PAST),
    NUMBERS,
    ITEMS,
    (False, True),
    ("active", "passive"),
)


def render(f):
    actor, recipient, verb, n, item, negative = (f[k] for k in FIELDS)
    past = PAST[verb]
    if f["voice"] == "passive":
        return f"{n} {item} were {'not ' if negative else ''}{past} to {recipient} by {actor}."
    if f["voice"] != "active":
        raise ValueError("unknown voice")
    return (
        f"{actor} {'did not ' + verb if negative else past} {n} {item} to {recipient}."
    )


def fact(row):
    return {k: row[k] for k in FIELDS}


def reference():
    rng = random.Random(55001)
    rows = []
    for names in (PEOPLE[:8], PEOPLE[8:]):
        for a, b in itertools.permutations(names, 2):
            for i in range(18):
                f = {
                    "actor": a,
                    "recipient": b,
                    "verb": rng.choice(tuple(PAST)),
                    "count": rng.choice(NUMBERS),
                    "item": rng.choice(ITEMS),
                    "negative": bool(i % 2),
                    "voice": "active" if (i // 2) % 2 == 0 else "passive",
                }
                rows.append(f)
    return list({render(r): r for r in rows}.values())


def challenge():
    # A 2^4 factorial contrast for each of 16 disjoint-from-training identity pairs.
    rng = random.Random(55002)
    rows = []
    for i in range(16):
        a, b = PEOPLE[i % 8], PEOPLE[8 + (i % 8 + 3 * (i // 8)) % 8]
        verb = list(PAST)[i % len(PAST)]
        item = ITEMS[i % len(ITEMS)]
        counts = rng.sample(NUMBERS, 2)
        for rev, neg, other, passive in itertools.product((False, True), repeat=4):
            f = {
                "id": f"g{i:02d}-{int(rev)}{int(neg)}{int(other)}{int(passive)}",
                "actor": b if rev else a,
                "recipient": a if rev else b,
                "verb": verb,
                "count": counts[other],
                "item": item,
                "negative": neg,
                "voice": "passive" if passive else "active",
            }
            rows.append({**f, "text": render(f)})
    return rows
