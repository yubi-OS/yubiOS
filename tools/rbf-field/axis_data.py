"""Fresh fixed Q49 replication. All examples, references and contrasts are specified before encoding."""

import hashlib
import json
import sys
from itertools import combinations, product
from pathlib import Path
from random import Random

OUT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/axis"
# Authored local paraphrase menus. Only the first verb appears in the probes.
MENU = [
    line.split()
    for line in """
abducted kidnapped
abused mistreated
acknowledged credited
adored cherished
ambushed waylaid
roused awakened
deported exiled
taunted derided
betrayed double-crossed
blackmailed extorted
bullied intimidated
cautioned forewarned
placated reassured
confronted faced
confused bewildered
appeased pacified
reproached condemned
crowned enthroned
cured healed
defeated vanquished
denounced censured
despised loathed
investigated scrutinized
doubted distrusted
eliminated ousted
enlisted enrolled
suspected mistrusted
evaded dodged
acquitted absolved
frustrated thwarted
ignored disregarded
interrupted disrupted
liberated freed
misled fooled
murdered killed
paid remunerated
pushed shoved
sheltered housed
handcuffed cuffed
terrified horrified
""".strip().splitlines()
]
OPEN = ("Before noon, ", "The bulletin states that ")
N = len(MENU)
FROZEN = "b46d9660182e42bb451d6fa153f901cb7e0f64d151c9d4ed8a085772396a3ed4"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(x):
    return (json.dumps(x, separators=(",", ":"), allow_nan=False) + "\n").encode()


def names():
    first = [
        "Aven",
        "Bero",
        "Cady",
        "Dena",
        "Erlo",
        "Farae",
        "Gavo",
        "Hina",
        "Ista",
        "Jaro",
        "Kevo",
        "Lyra",
        "Mael",
        "Nilo",
        "Orla",
        "Pano",
    ]
    last = ["bay", "cor", "dels", "fam", "gres", "hik", "jax", "koe", "lur", "mes"]
    people = [x + y for x, y in product(first, last)]
    Random(49501).shuffle(people)
    return people


def clause(a, b, v, voice, last, repeat):
    x, y = (b, a) if last else (a, b)
    agent, patient = (
        (a, b)
        if repeat
        else (("the latter", "the former") if last else ("the former", "the latter"))
    )
    tail = f"{patient} was {v} by {agent}" if voice else f"{agent} {v} {patient}"
    return f"{x} and {y} met, and {tail}."


def rows(i):
    probe, key = MENU[i]
    bank = list(combinations(names()[4 * i : 4 * i + 4], 2))
    rng = Random(49502 + i)
    rng.shuffle(bank)
    out = []
    for pair in bank[:5]:
        a, b = pair[:: rng.choice([-1, 1])]
        out.extend(
            [f"{a} {key} {b}", f"{b} was {key} by {a}", f"{b} {key} {a}", f"{a} was {key} by {b}"]
        )
        out.extend([f"{a} and {b} met.", f"{b} and {a} met."])
        for verb, openings in [(key, ("After lunch, ",)), (probe, OPEN)]:
            for repeat, (u, v), opening, voice, last in product(
                (False, True), ((a, b), (b, a)), openings, range(2), range(2)
            ):
                out.append(opening + clause(u, v, verb, voice, last, repeat))
    assert len(out) == len(set(out)) == 270
    return out


def prepare(root):
    from order_data import VERBS
    from order_data import names as order_names
    from q48_data import FAMILIES
    from q48_data import names as prev_names
    from q49_data import ACTIONS, roster

    old = (
        set(" ".join(FAMILIES).replace("|", " ").split())
        | set(VERBS)
        | {v for pair in ACTIONS for v in pair}
    )
    vs = {v for pair in MENU for v in pair}
    assert len(vs) == 80 and not vs & old, vs & old
    assert len(set(names())) == 160 and not set(names()) & set(
        order_names() + prev_names() + roster()
    )
    root.mkdir(parents=True, exist_ok=True)
    seen = set()
    hashes = []
    for i in range(N):
        group = rows(i)
        assert seen.isdisjoint(group)
        seen.update(group)
        raw = encode(group)
        (root / f"{i}.json").write_bytes(raw)
        hashes.append(digest(raw))
    return {"blocks": N, "texts": hashes, "maps": FROZEN, "total": len(seen)}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    (root / "manifest.json").write_bytes(encode(prepare(root)))
