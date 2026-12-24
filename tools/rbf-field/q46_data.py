"""Deterministic block manifests. No model selection or embedding calls."""

from pathlib import Path
from itertools import combinations
import random, sys
from group_bank import variants, TRAIN, TEST
from group_transfer import NAMES, VERBS
from q45_data import SPLITS, save

VOCAB = """Cora Niko Basil Elena applauded nominated
Hana Finn Junia Remy welcomed criticized
Isaac Petra Cleo Quentin challenged honored
Ivy Dorian Maeve Grant introduced examined
Milo Lyra Eden Blake recognized confronted
Jade Hugh Stella Derek befriended surprised
Nolan Greta Miles Yasmin acknowledged entertained
Jules June Leah Finnian trusted recruited
Luca Amira Diego Ellis accompanied discouraged
Alice Shawn Zara Micah evaluated promoted
Wyatt Violet Lloyd April supported rewarded
Lola Heath Juneau Silas commended supervised
Clara Louis Sadie Anton discharged guided
Holly Dean Tessa Xander reminded rejected
Ruby Joel Bianca Simon trained comforted
Wren Oscar Gia Martin admired educated
Elise Wade Opal Clark prepared reassured
Mason Irene Phoebe Dale dismissed instructed
Erin Saul Agnes Jude appointed protected
Giles Hazel Colin Beth captivated employed
Samara Perry Diana Jake enlisted persuaded
Leon Maisie Troy Farah recommended detected
Emil Brooke Walt Nora informed replaced
Owen Dawn Kian Astrid offended sponsored
Graham Pearl Logan Ezra arrested observed
Mabel Jasper Ingrid Oliver hosted inspired
Evelyn Soren Olive Ralph teased summoned
Rita Desmond Freya Kyle urged aided
Melody Henry Thea Robert opposed approached
Penny Vincent Nathan Elsa considered complimented
Esther Alvin Mary Wayne telephoned discovered
Hector Isabel Kelly Lars represented addressed
Toby Vivian Cara Warren monitored amused
Duncan Alina Callum Maddie embarrassed interrupted
Sierra Robin Ian Hollis remembered pleased
Sabrina Devon Rose Peter awarded included
Matilda Carter Aaron Amber blamed motivated
Flora Kenneth Georgia Cliff disappointed excluded
Paula Ben Mona Victor enabled sheltered
Gloria Norman Alma Zane counseled ignored
""".splitlines()

FRAMES = [
    ["Before the workshop began, {}.", "The minutes indicate that {} at noon."],
    ["At the end of the week, {} near the gate.", "The audience learned that {}."],
    [
        "During the {place} session, {} in private.",
        "It emerged after the {place} gathering that {}.",
    ],
]
PLACES = "garden campus lakeside studio summer museum winter riverside morning evening school village spring downtown weekend civic theatre town autumn county library office holiday stadium coastal desert university January gallery hotel council April hospital retreat hillside charity railroad banquet summit exhibition".split()


def manifests(index):
    row = VOCAB[index].split()
    split = 0 if index < 6 else 1 if index < 10 else 2
    frames = [s.replace("{place}", PLACES[index]) for s in FRAMES[split]]
    events = [(a, v, b) for a, b in combinations(row[:4], 2) for v in row[4:]]
    rng = random.Random(4600 + index)
    status = ["single"] * 8 + ["missing"] * 2 + ["unknown", "conflict"]
    rng.shuffle(status)
    visible = [i for i, s in enumerate(status) if s != "missing"]
    rng.shuffle(visible)
    forms = sum(map(variants, events), [])
    texts = {
        "keys": forms,
        "queries": [f.format(t) for f in frames for t in forms],
        "returns": ["Report — " + t + "." for t in forms],
    }
    bank = dict(events=[tr[::s] for tr in events for s in (1, -1)], visible=visible)
    gold = []
    source = []
    for _ in frames:
        for k, (a, v, b) in enumerate(bank["events"]):
            st = status[k // 2]
            claims = [dict(event="Report", actor=a, verb=v, patient=b, negative=False)]
            if st == "unknown":
                claims = []
            if st == "conflict":
                claims.append(dict(claims[0], actor=b, patient=a))
            for voice in (0, 1):
                gold.append(dict(target=k, state=st, voice=voice))
                source.append(claims)
    return texts, bank, gold, source


def write(root, start, end):
    words = " ".join(VOCAB).split()
    used = set(NAMES + VERBS) | set(sum((list(t) for t in TRAIN + TEST), []))
    for a, b, _ in SPLITS.values():
        used.update((a + " " + b).split())
    assert len(words) == len(set(words)) and not used.intersection(words)
    for i in range(start, end):
        w = root / str(i)
        w.mkdir(parents=True, exist_ok=True)
        texts, bank, gold, source = manifests(i)
        for k, rows in texts.items():
            assert len(set(rows)) == len(rows)
            save(w / (k + ".json"), rows)
        save(w / "bank.json", bank)
        save(w / "gold.json", gold)
        save(w / "source.json", source)


if __name__ == "__main__":
    write(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
