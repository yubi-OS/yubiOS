"""Q49. Fixed acquisition order. No access to scores or test outcomes."""

import hashlib
import json
import re
import sys
from itertools import combinations, product
from pathlib import Path
from random import Random

import numpy as np
import order_data
from q48_data import FAMILIES, clause, digest, neutral, save
from q48_data import D as OLD
from q48_data import block as previous

D = OLD.parent / "q49"
# Local equivalences in the simulation, without a claim of general synonymy.
ACTIONS = [
    s.split()
    for s in """
abandoned deserted
accused charged
disguised camouflaged
admonished rebuked
tormented plagued
bribed corrupted
alerted warned
amazed astonished
introduced presented
assessed evaluated
insulted offended
charmed captivated
cheated swindled
blocked obstructed
bothered disturbed
calmed soothed
captured seized
celebrated acclaimed
coached trained
copied imitated
delayed stalled
disliked resented
educated tutored
enraged infuriated
discouraged disheartened
expelled banished
fascinated intrigued
favored preferred
filmed recorded
excused pardoned
funded financed
harassed pestered
inspired energized
located discovered
mocked ridiculed
outpaced surpassed
rejected refused
robbed mugged
stunned shocked
respected esteemed
""".strip().splitlines()
]
TEST = range(len(ACTIONS))
EWT = "c59667960ae967636606f47bc35f132a5557ad39"
OPEN = ("Before noon, ", "The bulletin states that ")


def roster():
    names = [
        a + b
        for a, b in product(
            [
                "Alo",
                "Bira",
                "Celu",
                "Daro",
                "Enu",
                "Fino",
                "Gali",
                "Huro",
                "Isla",
                "Jova",
                "Kori",
                "Leya",
                "Mino",
                "Neva",
                "Oren",
                "Pavo",
            ],
            [
                "beck",
                "dael",
                "fant",
                "gell",
                "hart",
                "kerr",
                "lune",
                "musk",
                "nyx",
                "pine",
                "rist",
                "voss",
            ],
        )
    ]
    Random(4901).shuffle(names)
    return names


def block(i):
    rng = Random(49020 + i)
    pairs = list(combinations(roster()[4 * i : 4 * i + 4], 2))
    rng.shuffle(pairs)
    states = ["yes"] * 3 + ["conflict", "unknown", "missing"]
    rng.shuffle(states)
    visible = [j for j in range(6) if states[j] != "missing"]
    rng.shuffle(visible)
    v, w = ACTIONS[i]
    keys, spare, queries, transfer, messages, events = [], [], [], [], [], []
    for pair in pairs:
        for a, b in (pair, pair[::-1]):
            events.append((a, v, b))
            keys.extend(neutral(a, w, b))
            spare.extend(neutral(a, "telephoned", b))
            messages.append(f"Report — {b} was {v} by {a}.")
            for op, voice, last in product(range(2), repeat=3):
                s = clause(a, v, b, voice, last, True)
                first, second = (b, a) if last else (a, b)
                assert s.index(first) < s.index(second)
                queries.append(OPEN[op] + s + ".")
                agent, patient = ("latter", "former") if last else ("former", "latter")
                tail = (
                    f"the {patient} was {v} by the {agent}"
                    if voice
                    else f"the {agent} {v} the {patient}"
                )
                transfer.append(OPEN[op] + f"{first} and {second} met, and {tail}.")
    a, v, b = events[0]
    c = next(x for pair in pairs for x in pair if x not in (a, b))
    queries.extend(
        [
            f"It is false that {a} {v} {b}.",
            f"{b} was {v}.",
            f"{c} denied that {a} {v} {b}.",
            f"Did {a} really do that to {b}?",
        ]
    )
    return keys + spare + queries + transfer + messages, events, states, visible


def prose(path):
    raw = path.read_bytes()
    if hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != EWT:
        raise ValueError("UD English EWT r2.16 test")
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
                    items.append((doc, sid, int(a[0]) > int(b[0]), text, a[1], v[1], b[1]))
    return items


def power():
    # Variability from Q48, now entirely development data.
    old = json.loads((OLD / "back.json").read_text())["blocks"]
    paid = json.loads((OLD / "paid.json").read_text())
    rows = []
    for i, z, p in zip(range(18, 54), old, paid, strict=True):
        ids = (2 * np.asarray(previous(i)[3])[:, None] + [0, 1]).ravel()

        def pair(n, z=z, ids=ids):
            a = np.array(z["pred"][n][:96]).reshape(12, 8)[ids]
            return (a == np.arange(10)[:, None]).reshape(5, 2, 8).all(1).mean()

        def delivered(n, z=z, ids=ids, p=p):
            return (
                sum(
                    a == "yes" and ids[z["returns"]["nearest"][t * 2 + 1]] == t
                    for j, t, a, _ in p[n]
                )
                / 100
            )

        rows.append([pair("nearest") - pair("scalar"), delivered("uniform") - delivered("value")])
    sd = np.std(rows, 0, ddof=1)
    rng = np.random.default_rng(4903)
    n = len(TEST)
    u = rng.normal(size=(20000, n, 2))
    scale = np.maximum(sd, [0.09, 0.035])
    lower = (u.mean(1) - 2.2414 * u.std(1, ddof=1) / np.sqrt(n)) * scale
    # Simulate the six baseline comparisons and voice cells with shared block noise.
    z = (rng.normal(size=(20000, n, 6)) + u[:, :, :1]) * 0.09 / np.sqrt(2) + 0.05
    cells = (
        0.05 + 0.09 * u[:, :, 0].mean(1)[:, None] + rng.normal(size=(20000, 4)) * 0.12 / np.sqrt(n)
    )
    gate = ((z.mean(1) >= 0.05) & (z.mean(1) > 2.2414 * z.std(1, ddof=1) / np.sqrt(n))).all(1)
    return {
        "sd": sd.tolist(),
        "planningSD": scale.tolist(),
        "power": (lower > -0.05).mean(0).tolist(),
        "detectable80": (-np.quantile(lower, 0.2, axis=0)).tolist(),
        "jointReceiverAtFive": float((gate & (cells >= 0).all(1)).mean()),
    }


def bridge():
    # Closed Q44 lexicon. Cross the archived learned output and a fixed rendering
    # on identical positives, separately from the new-verb experiment.
    from grounded import PARTICIPLES, action

    folder = D.parent / "transport"

    def read(name, h):
        f = folder / ("new-" + name + ".json")
        assert digest(f) == h
        return json.loads(f.read_text())

    decisions = read(
        "decisions", "c0fcb03821b7a0c48b375902f67ab194e332c5753d14990c8c2eba8241c0426a"
    )
    cases = read("audit", "66512b42b21e3919f77108b3a408ad570c447ce9d243b4adede27cc681bac53d")
    bank = [
        (a, v, b)
        for v in PARTICIPLES
        for pair in combinations(["Bryn", "Cleo", "Ilan", "Nora"], 2)
        for a, b in (pair, pair[::-1])
    ]
    raw = [s for claim in bank for s in action(*claim)]
    for d, c in zip(decisions, cases, strict=True):
        assert d["hash"] == hashlib.sha256(c["query"].encode()).hexdigest()
        raw += [d["text"]["full"], "Report — " + action(*c["expected"])[1]]
    return raw, bank, decisions, cases


def generate(root, path):
    old = set(" ".join(FAMILIES).replace("|", " ").split()) | set(order_data.VERBS)
    from q48_data import names

    assert set(roster()).isdisjoint(set(names()) | set(order_data.names()))
    vs = [w for pair in ACTIONS for w in pair]
    assert len(set(vs)) == 80 and not old.intersection(vs), old.intersection(vs)
    groups = {str(i): block(i)[0] for i in TEST}
    assert len({x for group in groups.values() for x in group}) == 256 * len(TEST)
    groups["bridge"] = bridge()[0]
    items = prose(path)
    groups["prose"] = [
        s for _, _, _, t, a, v, b in items for s in [t] + neutral(a, v, b) + neutral(b, v, a)
    ]
    root.mkdir(parents=True, exist_ok=True)
    out = {}
    for key, texts in groups.items():
        f = root / (key + ".json")
        save(f, texts)
        out[key] = digest(f)
    return {"texts": out, "ewt": [[d, s, p] for d, s, p, *_ in items], "power": power()}


if __name__ == "__main__":
    result = generate(Path(sys.argv[1]), Path(sys.argv[2]))
    print(result["power"], len(result["ewt"]))
    save(Path(sys.argv[1]) / "manifest.json", result)
