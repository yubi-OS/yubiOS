"""New Q50 replication panel. Keep source truth out of receiver and ranking code."""

import sys
from itertools import combinations, product
from pathlib import Path
from random import Random

import numpy as np
from coverage_data import OLD
from coverage_data import D as LAST
from q48_data import digest, neutral, save
from q50_data import keys

D = LAST.parent / "readback"
PAIRS = [
    line.split()
    for line in """
groomed brushed
dusted cleaned
repaid reimbursed
overshadowed outshined
discomposed disquieted
cradled cuddled
impoverished bankrupted
scorned disdained
tolerated endured
glimpsed spotted
minded babysat
exonerated cleared
gripped clutched
fetched retrieved
drenched soaked
patted tapped
boxed punched
struck hit
quartered lodged
perturbed worried
subjugated enslaved
impaired disabled
transferred relocated
emulated mirrored
slowed impeded
adorned beautified
disoriented dazed
wooed courted
rushed hurried
vetted screened
dissuaded deterred
billed invoiced
burdened encumbered
maligned vilified
dumbfounded flabbergasted
deposed toppled
shielded safeguarded
appalled sickened
emboldened heartened
flummoxed mystified
coddled pampered
isolated quarantined
elevated uplifted
clobbered walloped
choked strangled
shackled chained
cloned duplicated
tarnished sullied
sidelined benched
intoxicated inebriated
""".strip().splitlines()
]
N = len(PAIRS)


def names():
    pool = [
        a + b
        for a, b in product(
            [
                "Aldo",
                "Beni",
                "Coru",
                "Delva",
                "Enda",
                "Fino",
                "Gila",
                "Helmo",
                "Izra",
                "Jera",
                "Kira",
                "Ludo",
                "Misa",
                "Novi",
                "Pora",
            ],
            [
                "ber",
                "ced",
                "dex",
                "far",
                "gia",
                "hel",
                "kin",
                "len",
                "mio",
                "nas",
                "orr",
                "pil",
                "rin",
                "sev",
                "tav",
            ],
        )
    ]
    Random(62532).shuffle(pool)
    return pool[: 4 * N]


def block(i):
    rng = Random(625000 + i)
    v, w = PAIRS[i]
    group = names()[4 * i : 4 * i + 4]
    pairs = list(combinations(group, 2))
    rng.shuffle(pairs)
    events = [(a, v, b) for p in pairs for a, b in (p, p[::-1])]
    states = ["yes"] * 3 + ["conflict", "unknown", "missing"]
    rng.shuffle(states)
    visible = [j for j in range(6) if states[j] != "missing"]
    rng.shuffle(visible)
    ids = []
    bank = []
    for j in visible:
        u = 2 * j + rng.randrange(2)
        ids.extend([u, u ^ 1])
        a, _, b = events[u]
        bank.extend(keys(a, w, b))
    items = []
    for t, (a, verb, b) in enumerate(events):
        for intro, voice, last in product(
            ("By sunset, ", "The paper reports that "), range(2), range(2)
        ):
            first, second = (b, a) if last else (a, b)
            actor, patient = ("latter", "former") if last else ("former", "latter")
            tail = (
                f"the {patient} was {verb} by the {actor}"
                if voice
                else f"the {actor} {verb} the {patient}"
            )
            items.append((intro + f"{first} and {second} met, and {tail}.", t))
    rng.shuffle(items)
    a, _, b = rng.choice(events)
    c = rng.choice([p for p in group if p not in (a, b)])
    other = [
        f"It is false that {a} {v} {b}.",
        f"{b} was {v}.",
        f"{c} denied that {a} {v} {b}.",
        f"Did {a} really do that to {b}?",
    ]
    passive, active, dual, lexical, wrapped, anchors = [], [], [], [], [], []
    for t in ids:
        a, verb, b = events[t]
        active.append(f"Report — {a} {verb} {b}.")
        passive.append(f"Report — {b} was {verb} by {a}.")
        dual.append(f"Report — {a} {verb} {b}. In other words, {b} was {verb} by {a}.")
        lexical.extend(neutral(a, verb, b))
        wrapped.extend(["Report — " + s + "." for s in neutral(a, w, b)])
        anchors.append(f"Report — {a} and {b} met.")
    texts = (
        bank + [s for s, _ in items] + other + passive + active + dual + lexical + wrapped + anchors
    )
    assert len(texts) == len(set(texts)) == 280
    return texts, events, states, np.array(ids), np.array([t for _, t in items] + [-1] * 4)


def generate(root):
    import re

    from coverage_data import roster
    from q50_data import names as prev
    from q50_data import order_names, people, previous
    from q50_data import roster as prev2

    here = Path(__file__).parent
    prior = set(
        re.findall(
            "[a-z]+",
            " ".join(
                (here / (key + "_data.py")).read_text().lower()
                for key in [
                    "q45",
                    "q46",
                    "passive",
                    "q47",
                    "nearest",
                    "q48",
                    "order",
                    "q49",
                    "axis",
                    "q50",
                    "coverage",
                ]
            ),
        )
    )
    verbs = {w for pair in PAIRS for w in pair}
    assert N == 50 and len(verbs) == 2 * N and not prior.intersection(verbs)
    assert len(set(names())) == 4 * N and not set(names()).intersection(
        roster() + prev() + prev2() + people() + order_names() + previous()
    )
    hashes = {}
    seen = set()
    for i in range(N):
        lines = block(i)[0]
        assert seen.isdisjoint(lines)
        seen.update(lines)
        f = root / f"{i}.json"
        save(f, lines)
        hashes[str(i)] = digest(f)
    save(
        root / "manifest.json",
        {
            "text": hashes,
            "rows": len(seen),
            "q50": digest(OLD / "model.json"),
            "q48": digest(OLD.parent / "q48/model.json"),
        },
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
