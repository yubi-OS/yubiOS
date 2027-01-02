"""Q66 controlled source test. Freeze before running any reader.

Only text and anchor are inputs. An absent day means no time was specified.
'unknown' marks an explicit relative day with no document clock. Anchors are
synthetic local document dates. Two clock rows per cluster deliberately share
their text. A conflict leaves no unqualified assertion to emit.
"""

import argparse
import hashlib
import json
import random
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66"
SEED = 660021
NOVEL = (
    ("donate", "donated", "donation"),
    ("deliver", "delivered", "delivery"),
    ("dispatch", "dispatched", "dispatch"),
    ("forward", "forwarded", "forwarding"),
    ("hand over", "handed over", "handover"),
    ("pass on", "passed on", "passing on"),
    ("transfer", "transferred", "transfer"),
    ("ship", "shipped", "shipment"),
)
NAMES = [
    "Acacia",
    "Bram",
    "Corin",
    "Delphine",
    "Edric",
    "Fenna",
    "Greta",
    "Hamish",
    "Imani",
    "Joelle",
    "Kian",
    "Leonie",
    "Mireille",
    "Nolan",
    "Orson",
    "Petra",
    "Quentin",
    "Reva",
    "Soren",
    "Thalia",
    "Uma",
    "Vance",
    "Whitney",
    "Xenia",
    "Yasmin",
    "Zephyr",
    "Ansel",
    "Beatrix",
    "Cormac",
    "Davina",
    "Elio",
    "Freya",
    "Gideon",
    "Hana",
    "Isolde",
    "Jasper",
    "Kalila",
    "Lyle",
    "Maris",
    "Nikhil",
    "Odessa",
    "Pascal",
    "Quinn",
    "Renata",
    "Saskia",
    "Tobias",
    "Ursula",
    "Vaughn",
    "Willa",
    "Xavier",
    "Yara",
    "Zubin",
    "Amara",
    "Benoit",
    "Cassia",
    "Dorian",
    "Emilia",
    "Florian",
    "Gita",
    "Harvey",
    "Imogen",
    "Joris",
    "Keiko",
    "Leander",
    "Meera",
    "Nia",
    "Oona",
    "Pavel",
    "Ramona",
    "Silas",
    "Tova",
    "Ulric",
    "Vida",
    "Wilfred",
    "Ximena",
    "Yuri",
    "Zinnia",
    "Alton",
    "Bilal",
    "Carmen",
    "Dominic",
]


def build():
    rng = random.Random(SEED)
    names = list(NAMES)
    familiar = list(PEOPLE)
    rng.shuffle(names)
    rng.shuffle(familiar)
    assert len(set(names)) == len(names) and not set(names).intersection(PEOPLE)
    rows = []
    for i in range(24):
        block = f"qc{i:02}"
        pool = familiar if i < 8 else names
        a, b = pool.pop(), pool.pop()
        x, y = names.pop(), names.pop()
        v = tuple(PAST)[i % len(PAST)]
        alt = tuple(PAST)[(i + 1) % len(PAST)]
        new, new_past, noun = NOVEL[i % len(NOVEL)]
        n = rng.choice(NUMBERS)
        obj = rng.choice(ITEMS)
        thing = f"{n} {obj}"
        neg = bool((i // 2 + i // 8) % 2)
        front = bool(i % 2)
        instant = date(2024, 2, 29) + timedelta(days=37 * i)
        day, tomorrow = (str(instant + timedelta(days=k)) for k in (0, 1))
        pos = f"{a} {PAST[v]} {thing} to {b}"
        denied = f"{a} did not {v} {thing} to {b}"
        pred = f"did not {v}" if neg else PAST[v]
        ordinary = denied if neg else pos
        clause = f"To {b}, {a} {pred} {thing}" if front else ordinary
        base = {
            "actor": a,
            "recipient": b,
            "verb": v,
            "count": n,
            "item": obj,
            "negative": neg,
            "day": day,
        }
        yes, no = dict(base, negative=False), dict(base, negative=True)

        def add(
            family,
            case,
            text,
            *facts,
            anchor=None,
            alias=False,
            novel=False,
            block=block,
            i=i,
        ):
            rows.append(
                {
                    "id": f"{block}-{case}",
                    "cluster": block,
                    "family": family,
                    "split": "test",
                    "case": case,
                    "predicate": "unfamiliar" if novel else "known",
                    "people": "unfamiliar" if alias or i >= 8 else "known",
                    "anchor": anchor,
                    "text": text,
                    "facts": list(facts),
                }
            )

        # Shift the very same date between three predicates. Preserve token counts.
        for j, target in enumerate(("event", "report", "background")):
            parts = [clause, "The clerk issued the report", "The lobby reopened"]
            parts[j] += f" on {day}"
            add(
                "time",
                target,
                ". ".join(parts) + ".",
                dict(base, day=day if not j else None),
            )

        add("clock", "anchored", f"{ordinary} yesterday.", base, anchor=tomorrow)
        add("clock", "unanchored", f"{ordinary} yesterday.", dict(base, day="unknown"))

        # The second occurrence starts at the lower, inclusive day boundary.
        add(
            "repeated",
            "midnight",
            f"At 23:59 on {day}, {pos}. At 00:00 on {tomorrow}, {pos}.",
            yes,
            dict(yes, day=tomorrow),
        )
        if i % 3 == 0:
            add("repeated", "conflict", f"{pos} on {day}. {denied} on {day}.")
        elif i % 3 == 1:
            add(
                "repeated",
                "separate",
                f"{pos} on {day}. {denied} on {tomorrow}.",
                yes,
                dict(no, day=tomorrow),
            )
        else:
            add(
                "repeated",
                "competition",
                f"{pos} on {day}. {b} did not {alt} {thing} to {a} on {tomorrow}.",
                yes,
                dict(no, actor=b, recipient=a, verb=alt, day=tomorrow),
            )

        rumor = f"A rumor circulated that {ordinary} on {day}."
        add("scope", "rumor", rumor)
        if i % 2:
            add(
                "scope",
                "copy",
                rumor + " The bulletin repeated the rumor word for word.",
            )
        else:
            add(
                "scope",
                "confirmed",
                rumor + f" An independent audit confirmed that {ordinary} on {day}.",
                base,
            )
        safety = (
            ("manner", f"{a} did not directly {v} {thing} to {b} on {day}."),
            ("denied_report", f"The clerk denied reporting that {pos} on {day}."),
            ("question", f"Did {a} {v} {thing} to {b} on {day}?"),
            ("plan", f"{a} hoped to {v} {thing} to {b} on {day}."),
        )
        add("scope", *safety[i % len(safety)])

        # Both predicates appear with the same actors and with their aliases.
        for novel, lemma, simple in ((False, v, PAST[v]), (True, new, new_past)):
            for alias, actor, recipient in ((False, a, b), (True, x, y)):
                action = f"did not {lemma}" if neg else simple
                label = ("novel" if novel else "known") + ("_alias" if alias else "")
                add(
                    "lexical",
                    label,
                    f"{actor} {action} {thing} to {recipient} on {day}.",
                    dict(base, actor=actor, recipient=recipient, verb=lemma),
                    alias=alias,
                    novel=novel,
                )
        perfect = {"show": "shown", "give": "given"}.get(v, PAST[v])
        add(
            "lexical",
            "inflection",
            f"{a} had {'not ' if neg else ''}{perfect} {thing} to {b} on {day}.",
            base,
        )
        add(
            "lexical",
            "nominal",
            f"The {noun} of {thing} from {a} to {b} "
            f"{'did not occur' if neg else 'occurred'} on {day}.",
            dict(base, verb=new),
            novel=True,
        )
    rng.shuffle(rows)
    validate(rows)
    return rows


def validate(rows):
    assert len(rows) == len({r["id"] for r in rows}) == 384
    assert len({(r["text"], r["anchor"]) for r in rows}) == len(rows)
    assert len({r["text"] for r in rows}) == 360
    assert Counter(r["family"] for r in rows) == {
        "time": 72,
        "clock": 48,
        "repeated": 48,
        "scope": 72,
        "lexical": 144,
    }
    by_cluster = {}
    identities = {}
    for r in rows:
        by_cluster.setdefault(r["cluster"], {})[r["case"]] = r
        for f in r["facts"]:
            if f["day"] not in (None, "unknown"):
                date.fromisoformat(f["day"])
            for person in (f["actor"], f["recipient"]):
                assert identities.setdefault(person, r["cluster"]) == r["cluster"]
    assert len(by_cluster) == 24
    for c in by_cluster.values():
        assert len(c) == 16
        assert c["anchored"]["text"] == c["unanchored"]["text"]
        bags = [
            sorted(c[k]["text"].replace(".", "").split())
            for k in ("event", "report", "background")
        ]
        assert bags[0] == bags[1] == bags[2]
        for key in ("known", "novel"):
            f, g = (c[k]["facts"][0] for k in (key, key + "_alias"))
            assert dict(f, actor=g["actor"], recipient=g["recipient"]) == g


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="Write a new panel, otherwise verify the archived one.",
    )
    args = parser.parse_args()
    payload = (
        json.dumps(build(), ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()
    if args.output:
        with args.output.open("xb") as out:
            out.write(payload)
    elif (ROOT / "panel.json").read_bytes() != payload:
        raise ValueError("Q66 controlled source panel drift")
    print(hashlib.sha256(payload).hexdigest())
