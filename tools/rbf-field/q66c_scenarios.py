"""Number-role contrasts for the Q66c engineering trial."""

import argparse
import itertools
import random
from pathlib import Path

from q53_data import load, save
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55b_generate import phrase
from q65_panel import signature
from q65e_panel import history
from q66b_probe import OLD
from q66b_vectors import training
from q66c_panel import ROOT, B

TRIAL = ROOT / "trial"
SEED = 6632408
DYADS = list(itertools.combinations(PEOPLE, 2))
random.Random(SEED).shuffle(DYADS)


def train():
    """Two true totals crossed with two independent distractors per block."""
    rng = random.Random(SEED + 1)
    seen = set()
    rows = []
    for i in range(896):
        a, b = DYADS[64 + i % 56]
        if rng.getrandbits(1):
            a, b = b, a
        style = rng.choice(["active", "passive"])
        kind = (i // 56 + i % 56) % 8
        while True:
            item = rng.choice(ITEMS)
            verb = rng.choice(sorted(PAST))
            negative = bool(rng.getrandbits(1))
            n, k, d, e = rng.sample(NUMBERS, 4)
            word = rng.random() < 0.17
            group = []
            for y, r in itertools.product((n, k), (d, e)):
                fact = {
                    "actor": a,
                    "recipient": b,
                    "verb": verb,
                    "item": item,
                    "count": y,
                    "negative": negative,
                }
                clause = phrase(fact, style, word)
                t = (
                    f"Record {r} confirms that {clause}",
                    f"File {r} states that {clause}",
                    f"Entry {r} shows that {clause}",
                    f"Case {r}. {clause}",
                    f"{clause} The draft listed {r} other {item}.",
                    f"The estimate mentioned {r} extra {item}. {clause}",
                    f"{clause} The schedule proposed {r} additional {item}.",
                    f"{clause[:-1]} on 2033-02-{r:02d}.",
                )[kind]
                group.append(
                    {"text": t, "fact": fact, "block": i, "distractor": r, "kind": kind}
                )
            if not any(r["text"] in seen for r in group):
                break
        seen.update(r["text"] for r in group)
        rows.extend(group)
    return rows


def write(work, name, rows):
    texts = [r["text"] for r in rows]
    if len(set(texts)) != len(rows):
        raise ValueError("duplicate")
    save(work / (name + ".json"), texts)
    save(
        work / (name + "-gold.json"),
        [{k: v for k, v in r.items() if k != "text"} for r in rows],
    )
    print(name, len(rows))


# Unlisted verbs are tested for inventory membership, never for entailment.
UNLISTED = [
    "bequeathed",
    "allocated",
    "donated",
    "entrusted",
    "consigned",
    "released",
    "granted",
    "assigned",
    "posted",
    "forwarded",
    "dispatched",
    "ceded",
    "gifted",
    "presented",
    "supplied",
    "transferred",
    "handed",
    "conveyed",
    "brought",
    "couriered",
    "delivered",
    "ferried",
    "passed",
    "returned",
    "leased",
    "loaned",
    "offered",
    "carried",
    "distributed",
    "redirected",
    "exhibited",
    "awarded",
]
NOVEL = [
    "Abel",
    "Adela",
    "Amira",
    "Anika",
    "Armand",
    "Arwen",
    "Basil",
    "Bianca",
    "Boris",
    "Bruno",
    "Chiara",
    "Daria",
    "Dion",
    "Doris",
    "Edgar",
    "Eliza",
    "Emmett",
    "Faye",
    "Felix",
    "Flora",
    "Greta",
    "Hamed",
    "Helen",
    "Ivan",
    "Ingrid",
    "Isaac",
    "Jade",
    "Jonas",
    "Julia",
    "Karim",
    "Laila",
    "Leon",
    "Lila",
    "Logan",
    "Louise",
    "Malik",
    "Mara",
    "Marco",
    "Martin",
    "Maya",
    "Nadia",
    "Naomi",
    "Nina",
    "Noel",
    "Olga",
    "Orla",
    "Paula",
    "Percy",
    "Petra",
    "Quentin",
    "Rosa",
    "Rowan",
    "Sally",
    "Saul",
    "Serena",
    "Silas",
    "Simon",
    "Sonia",
    "Stella",
    "Theo",
    "Uma",
    "Violet",
    "Walter",
    "Yasmin",
]


def test_panel(primary):
    historical, used = history(primary)
    seen = set(historical)
    used = set(used)
    for file in (primary / "panel.json", B / "panel.json"):
        for r in load(file):
            seen.add(r["text"])
            used.update(
                signature(
                    {
                        k: f[k]
                        for k in (
                            "actor",
                            "recipient",
                            "count",
                            "item",
                            "verb",
                            "negative",
                        )
                    }
                )
                for f in r["facts"]
            )
    for file in (B / "trial.json", ROOT / "queries.json", OLD / "sources.json"):
        seen.update(load(file))
    for r in [
        *train(),
        *training(),
        *load(B / "trial-labels.json"),
        *load(ROOT / "labels.json"),
        *load(OLD / "gold.json"),
    ]:
        if r.get("fact"):
            used.add(signature(r["fact"]))
        if "text" in r:
            seen.add(r["text"])
    rng = random.Random(SEED + 2)
    rows = []
    opened = []
    for i, (a, b) in enumerate(DYADS[:64]):
        for attempt in range(5000):
            item = rng.choice(ITEMS)
            verb = rng.choice(sorted(PAST))
            n, k, d, e = rng.sample(NUMBERS, 4)
            facts = [
                {
                    "actor": l,
                    "recipient": r,
                    "count": y,
                    "item": item,
                    "verb": verb,
                    "negative": neg,
                }
                for (l, r), neg, y in itertools.product(
                    ((a, b), (b, a)), (False, True), (n, k)
                )
            ]
            if any(signature(f) in used for f in facts):
                continue
            block = []
            for f, voice in itertools.product(facts, ("active", "passive")):
                clause = phrase(f, voice)
                for kind, t in (
                    ("plain", clause),
                    ("same", f"{clause[:-1]} on 2035-04-{f['count']:02d}."),
                    ("different", f"{clause[:-1]} on 2035-04-{d:02d}."),
                ):
                    block.append(
                        {
                            "text": t,
                            "kind": kind,
                            "block": i,
                            "fact": f,
                            "voice": voice,
                            "other": d if kind == "different" else None,
                        }
                    )
            for y in (n, k):
                for j in range(8):
                    f = facts[((i + j) % 4) * 2 + int(y == k)]
                    voice = ("active", "passive")[(i // 4 + j) % 2]
                    clause = phrase(f, voice)
                    for r in (d, e):
                        kind, t = (
                            ("id", f"Record {r} confirms that {clause}"),
                            (
                                "background",
                                f"{clause} The draft listed {r} other {item}.",
                            ),
                            (
                                "words",
                                f"{phrase(f, voice, True)[:-1]} on 2035-06-{r:02d}.",
                            ),
                            ("front", f"On 2035-07-{r:02d}, {clause}"),
                            ("price", f"The unit price was {r} dollars. {clause}"),
                            ("shelf", f"{clause} The shelf number was {r}."),
                            ("serial", f"Docket {r} records that {clause}"),
                            (
                                "weekday",
                                f"{clause[:-1]} on Tuesday. The reference code was {r}.",
                            ),
                        )[j]
                        block.append(
                            {
                                "text": t,
                                "kind": kind,
                                "block": i,
                                "fact": f,
                                "voice": voice,
                                "other": r,
                            }
                        )
            if not any(r["text"] in seen for r in block):
                break
        else:
            raise ValueError(f"no unused block {i}")
        rows.extend(block)
        seen.update(r["text"] for r in block)
        used.update(map(signature, facts))
        if i < 32:
            for group, left, right, action in (
                ("known", a, b, PAST[verb]),
                ("one", NOVEL[2 * i], b, PAST[verb]),
                ("names", NOVEL[2 * i], NOVEL[2 * i + 1], PAST[verb]),
                ("verbs", a, b, UNLISTED[i]),
                ("both", NOVEL[2 * i], NOVEL[2 * i + 1], UNLISTED[i]),
            ):
                f = {
                    "actor": left,
                    "recipient": right,
                    "count": n,
                    "item": item,
                    "verb": verb if group not in ("verbs", "both") else None,
                    "negative": False,
                }
                t = f"According to the register, {left} {action} {n} {item} to {right}."
                if t in seen:
                    raise ValueError("vocabulary overlap")
                opened.append(
                    {"text": t, "block": i, "kind": group, "fact": f, "action": action}
                )
    return rows, opened


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("primary", type=Path)
    a = p.parse_args()
    write(a.work, "learn", train())
    vector, vocabulary = test_panel(a.primary)
    write(a.work, "reports", vector)
    write(a.work, "open", vocabulary)
