"""Q50 replication. New predicate families, independent source order and receipt indices."""

import sys
from itertools import combinations, product
from pathlib import Path
from random import Random

import numpy as np
from q48_data import digest, save
from q50_data import D as OLD
from q50_data import keys

D = OLD.parent / "coverage"
# Approximate paraphrase pairs for neutral and factorial banks, not equivalences.
PAIRS = [
    s.split()
    for s in """
chastised castigated
outscored outplayed
outshone eclipsed
subsidized bankrolled
outbid outspent
unchained untied
satirized lampooned
dethroned unseated
hindered hampered
immunized inoculated
disowned disinherited
texted messaged
abominated detested
jolted rattled
saddened dismayed
nagged hounded
outran outdistanced
oppressed persecuted
beguiled entranced
registered signed
unsettled unnerved
disconcerted discomfited
devastated shattered
astounded floored
confounded perplexed
exasperated maddened
vexed irked
snared ensnared
spurned shunned
provoked needled
degraded demeaned
outdid outclassed
misquoted misrepresented
enlightened edified
venerated revered
idolized lionized
transported ferried
deluded hoodwinked
sustained bolstered
bypassed sidestepped
affronted slighted
prodded nudged
traced tracked
trounced routed
lauded hailed
revisited visited
categorized grouped
twinned paired
sketched depicted
misinformed misdirected
outmaneuvered outfoxed
resisted fought
""".strip().splitlines()
]
N = len(PAIRS)


def roster():
    names = [
        a + b
        for a, b in product(
            [
                "Bera",
                "Cavi",
                "Diri",
                "Evra",
                "Fira",
                "Gavi",
                "Hura",
                "Jovi",
                "Kala",
                "Lumi",
                "Meri",
                "Neva",
                "Omi",
                "Pavi",
            ],
            [
                "bel",
                "cal",
                "del",
                "fen",
                "gin",
                "haz",
                "kan",
                "lan",
                "mon",
                "ner",
                "pon",
                "ras",
                "til",
                "ves",
                "wur",
            ],
        )
    ]
    Random(51080).shuffle(names)
    return names[: 4 * N]


def block(i):
    rng = Random(519000 + i)
    v, w = PAIRS[i]
    pairs = list(combinations(roster()[4 * i : 4 * i + 4], 2))
    rng.shuffle(pairs)
    pairs = [p[:: rng.choice([-1, 1])] for p in pairs]
    state = ["yes"] * 3 + ["unknown", "conflict", "missing"]
    rng.shuffle(state)
    vis = [j for j in range(6) if state[j] != "missing"]
    rng.shuffle(vis)
    bank = []
    returns = []
    slots = []
    events = [(p[0], v, p[1]) for pair in pairs for p in (pair, pair[::-1])]
    for j in vis:
        first, second = pairs[j]
        if rng.getrandbits(1):
            first, second = second, first
        bank.extend(keys(first, w, second))
        for a, b in [(first, second), (second, first)]:
            slots.append(events.index((a, v, b)))
            returns.append(f"Report — {b} was {v} by {a}.")
    queries = []
    for t, (a, verb, b) in enumerate(events):
        for lead, passive, last in product(
            ("By sunset, ", "The paper reports that "), range(2), range(2)
        ):
            left, right = (b, a) if last else (a, b)
            subject, obj = ("the latter", "the former") if last else ("the former", "the latter")

            def say(s, o, passive=passive, verb=verb):
                return f"{o} was {verb} by {s}." if passive else f"{s} {verb} {o}."

            prefix = lead + f"{left} and {right} met, and "
            queries.append((prefix + say(subject, obj), prefix + say(a, b), t))
    rng.shuffle(queries)
    a, _, b = rng.choice(events)
    c = next(u for pair in pairs for u in pair if u not in (a, b))
    extra = [
        f"It is false that {a} {v} {b}.",
        f"{b} was {v}.",
        f"{c} denied that {a} {v} {b}.",
        f"Did {a} really do that to {b}?",
    ]
    rows = bank + [q[0] for q in queries] + extra + returns + [q[1] for q in queries]
    assert len(rows) == len(set(rows)) == 306
    return rows, events, state, np.array(slots), np.array([q[2] for q in queries] + [-1] * 4)


def generate(root):
    import re

    here = Path(__file__).parent
    prior = set(
        re.findall(
            "[a-z]+",
            " ".join(
                (here / (n + "_data.py")).read_text().lower()
                for n in [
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
                ]
            ),
        )
    )
    from q50_data import names, order_names, people
    from q50_data import previous as older
    from q50_data import roster as previous

    verbs = [w for pair in PAIRS for w in pair]
    assert len(set(verbs)) == 2 * N and not prior.intersection(verbs)
    assert len(set(roster())) == N * 4 and not set(roster()).intersection(
        people() + previous() + names() + order_names() + older()
    )
    seen = set()
    hashes = {}
    for i in range(N):
        rows, *_ = block(i)
        assert not seen.intersection(rows)
        seen.update(rows)
        path = root / f"{i}.json"
        save(path, rows)
        hashes[str(i)] = digest(path)
    save(
        root / "manifest.json",
        {
            "rows": len(seen),
            "text": hashes,
            "q50": digest(OLD / "model.json"),
            "q48": digest(OLD.parent / "q48/model.json"),
        },
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
