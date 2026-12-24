"""Q50 fixed sample and historical covariance simulation."""

import hashlib
import json
import re
import sys
from itertools import combinations, product
from pathlib import Path
from random import Random

import numpy as np
from axis_data import MENU, clause, names
from order_data import VERBS
from order_data import names as order_names
from q48_data import FAMILIES, digest, neutral, save
from q48_data import D as OLD
from q48_data import names as previous
from q49_data import ACTIONS, roster

D = OLD.parent / "q50"
EWT = "a994b6990643429070ecc6e236d26ad6a04bfefb"
# Authored event labels and approximate local paraphrases, not universal equivalences.
PAIRS = [
    line.split()
    for line in """
admitted accepted
accompanied shadowed
awarded decorated
removed ejected
banned barred
baffled puzzled
belittled disparaged
blessed sanctified
hypnotized mesmerized
caressed stroked
coerced compelled
commanded ordered
complimented flattered
concealed masked
conned duped
parodied mimicked
cornered trapped
snubbed rebuffed
cursed damned
delighted pleased
demoted downgraded
described portrayed
discharged released
discredited disqualified
disillusioned disappointed
disobeyed defied
dressed clothed
elected designated
enchanted bewitched
outraged angered
enthralled transfixed
evicted displaced
exposed unmasked
failed flunked
nurtured nourished
constrained restricted
glorified exalted
medicated treated
humiliated shamed
identified named
jailed imprisoned
kicked booted
licensed authorized
married wedded
misjudged misinterpreted
overpowered subdued
outsmarted outwitted
permitted allowed
swayed influenced
plundered looted
poisoned drugged
probed searched
publicized advertised
punctured pierced
ranked rated
restrained immobilized
retained kept
revived resuscitated
ruined destroyed
sacked fired
satisfied gratified
scanned surveyed
bumped jostled
silenced quieted
slandered defamed
slapped smacked
strengthened fortified
sued prosecuted
tested graded
threatened menaced
towed hauled
changed transformed
troubled distressed
trusted believed
whipped lashed
wounded maimed
""".strip().splitlines()
]
N = len(PAIRS)
OPEN = ("By sunset, ", "The paper reports that ")


def people():
    pool = [
        a + b
        for a, b in product(
            [
                "Ava",
                "Brello",
                "Cira",
                "Dano",
                "Elri",
                "Freya",
                "Garo",
                "Heri",
                "Imla",
                "Jeru",
                "Keno",
                "Lero",
                "Moya",
                "Neri",
                "Ofra",
                "Pina",
                "Rina",
                "Seska",
                "Turo",
            ],
            [
                "bryn",
                "chay",
                "dorn",
                "farn",
                "gath",
                "hoon",
                "jinn",
                "kelt",
                "lorn",
                "minn",
                "nash",
                "pell",
                "qir",
                "roff",
                "sud",
                "tel",
            ],
        )
    ]
    Random(5001).shuffle(pool)
    return pool


def keys(a, w, b):
    lines = neutral(a, w, b) + neutral(b, w, a)
    for repeat, (u, v), voice, last in product([False, True], [(a, b), (b, a)], range(2), range(2)):
        lines.append("In the morning, " + clause(u, v, w, voice, last, repeat))
    return lines


def block(i):
    verb, w = PAIRS[i]
    rng = Random(50200 + i)
    pairs = list(combinations(people()[4 * i : 4 * i + 4], 2))
    rng.shuffle(pairs)
    pairs = [p[:: rng.choice([1, -1])] for p in pairs]
    states = ["yes"] * 3 + ["conflict", "unknown", "missing"]
    rng.shuffle(states)
    vis = [j for j in range(6) if states[j] != "missing"]
    rng.shuffle(vis)
    bank, wrong, events, primary, repeat, transfer, messages = [], [], [], [], [], [], []
    for j in vis:
        a, b = pairs[j]
        bank.extend(keys(a, w, b))
        wrong.extend(neutral(a, "telephoned", b) + neutral(b, "telephoned", a))
    for j, pair in enumerate(pairs):
        for a, b in (pair, pair[::-1]):
            events.append((a, verb, b))
            for opening, voice, last in product(OPEN, range(2), range(2)):
                primary.append(opening + clause(a, b, verb, voice, last, False))
    a, v, b = events[0]
    c = next(n for pair in pairs for n in pair if n not in (a, b))
    primary.extend(
        [
            f"It is false that {a} {v} {b}.",
            f"{b} was {v}.",
            f"{c} denied that {a} {v} {b}.",
            f"Did {a} really do that to {b}?",
        ]
    )
    ids = [j * 2 + k for j in vis for k in range(2)]
    for t in ids:
        a, v, b = events[t]
        messages.append(f"Report — {b} was {v} by {a}.")
        for opening, voice, last in product(OPEN, range(2), range(2)):
            repeat.append(opening + clause(a, b, v, voice, last, True))
            x, y = (b, a) if last else (a, b)
            actor, patient = ("second", "first") if last else ("first", "second")
            tail = (
                f"the {patient} arrival was {v} by the {actor} arrival"
                if voice
                else f"the {actor} arrival {v} the {patient} arrival"
            )
            transfer.append(opening + f"{x} arrived first and {y} arrived second, and {tail}.")
    rows = bank + wrong + primary + repeat + transfer + messages
    assert len(rows) == len(set(rows)) == 390
    return rows, events, states, np.array(ids)


def prose(path):
    raw = path.read_bytes()
    if hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != EWT:
        raise ValueError("UD English EWT r2.16 dev")
    items = []
    for para in raw.decode().strip().split("\n\n"):
        lines = para.splitlines()
        for line in lines:
            if line.startswith("# newdoc id = "):
                doc = line.split(" = ", 1)[1]
        text = next(l[9:] for l in lines if l.startswith("# text = "))
        rows = [l.split("\t") for l in lines if l.split("\t")[0].isdigit()]
        if len(rows) > 42 or re.search(r"\d{3}[-.) ]\d{3}|@|https?://", text):
            continue
        for v in rows:
            if v[3] != "VERB" or v[4] not in ("VBD", "VBN") or not v[1].endswith("ed"):
                continue
            ch = {a[7]: a for a in rows if a[6] == v[0]}
            for agent, patient in [("nsubj", "obj"), ("obl:agent", "nsubj:pass")]:
                if not {agent, patient} <= ch.keys():
                    continue
                a, b = ch[agent], ch[patient]
                if {a[3], b[3]} <= {"NOUN", "PROPN"} and a[1] != b[1]:
                    sid = next(l[12:] for l in lines if l.startswith("# sent_id = "))
                    items.append(
                        (doc, sid, int(a[0]) > int(b[0]), text, a[1], v[1], b[1], a[4], b[4])
                    )
    return items


def power():
    b = json.loads((D.parent / "axis/blocks.json").read_text())["former"]

    def stats(arm):
        def values(a):
            return np.r_[
                a["complete"] / 40,
                a["hits"] / 80,
                a["swap"] / 40,
                np.array(a["cells"]).flatten() / 20,
            ]

        return np.array([values(z["arms"][arm]) for z in b])

    # Preserve covariance of product and matched contrasts with one common historical reader.
    a = stats("full")
    differences = np.hstack([a - stats(n) for n in ("product", "matchedNearest")])
    sd = differences.std(0, ddof=1)
    rng = np.random.default_rng(50012)
    count = 20000
    ix = rng.integers(40, size=(count, N))
    delta = (differences - differences.mean(0))[ix].mean(1)
    out = {}
    for effect in [0.05, 0.08, 0.10]:
        # Gain in complete pairs plus a 1 pp reduction in swaps implies this call gain.
        h = (effect + 0.01) / 2
        d = delta + np.tile([effect, h, -0.01, h, h, h, h], 2)
        clear = d > 2.2414 * sd / np.sqrt(N)
        joint = np.ones(count, bool)
        for k in (0, 7):
            joint &= (
                clear[:, k]
                & clear[:, k + 1]
                & (d[:, k] >= 0.05)
                & (d[:, k + 2] <= 0)
                & (d[:, k + 3 : k + 7] >= 0).all(1)
            )
        out[str(effect)] = {
            "excludeZero": clear[:, [0, 7]].mean(0).tolist(),
            "joint": float(joint.mean()),
        }
    return {"n": N, "sd": sd.tolist(), "planning": out}


def generate(root, path):
    old = (
        set(" ".join(FAMILIES).replace("|", " ").split())
        | set(VERBS)
        | {v for pair in MENU + ACTIONS for v in pair}
    )
    new = {v for pair in PAIRS for v in pair}
    assert len(new) == 2 * N and not new & old, new & old
    assert len(set(people())) == 4 * N and not set(people()) & set(
        previous() + order_names() + names() + roster()
    )
    root.mkdir(exist_ok=True, parents=True)
    hashes = {}
    seen = set()
    for i in range(N):
        rows = block(i)[0]
        assert seen.isdisjoint(rows)
        seen.update(rows)
        f = root / f"{i}.json"
        save(f, rows)
        hashes[str(i)] = digest(f)
    former = {a[0] for a in json.loads((D.parent / "q49/manifest.json").read_text())["ewt"]}
    items = [r for r in prose(path) if r[0] not in former and r[4].isalpha() and r[6].isalpha()]
    lines = []
    for _, _, _, txt, a, v, b, at, bt in items:
        strings = keys(a, v, b)
        for head, pos in [(a, at), (b, bt)]:
            if pos in ("NNS", "NNPS"):
                strings = [z.replace(head + " was ", head + " were ") for z in strings]
        lines.extend([txt] + strings)
    save(root / "prose.json", lines)
    hashes["prose"] = digest(root / "prose.json")
    save(root / "manifest.json", {"text": hashes, "ewt": [r[:3] for r in items], "power": power()})
    print(N, len(lines), power())


if __name__ == "__main__":
    generate(Path(sys.argv[1]), Path(sys.argv[2]))
