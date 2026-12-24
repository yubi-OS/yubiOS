"""Fresh block generator for the Q46 passive replication. No predictions."""

from pathlib import Path
from itertools import combinations
import random
import sys

from group_bank import variants, TRAIN, TEST
from group_transfer import NAMES, VERBS
from q45_data import SPLITS, save
from q46_data import VOCAB

BLOCKS = """Bridget Wesley Amina Rhys consoled endorsed
Lorenzo Camille Elsie Amos influenced assessed
Keira Harold Molly Stefan chaperoned tutored
Fiona James Uma Wallace shadowed hugged
Beatrice Elio Sara Mark cheered pursued
Seth Maya Arthur Priya impressed scolded
David Sophie Rachel Gideon succeeded convinced
Raymond Fatima Jack Lucy sued joined
Liam Norah Bennett Dahlia interrogated misled
Wanda Gabriel Amelia Everett surpassed empowered
Arlo Sydney Ruth Andrew outperformed outpaced
Marcus Yara Rosa August lectured distracted
Ines Sebastian Tatiana Philip fascinated imprisoned
Ronan Delia Matteo Miriam startled directed
Mallory Eugene Rafael Lily pardoned attacked
Leila Edith Erica Margaret annoyed cited
Keith Audrey Paul Luis located acquitted
Carol Dora Kevin Billy outwitted fined
Lewis Hannah Tara Elliot reprimanded outlasted
Daphne Isaiah Anya Frank insulted deceived
Asha Calvin Helen Zach celebrated scared
Adrian Nina Terry Joseph saved detained
Naomi Curtis Marshall Annette intercepted disliked
Elias Ellen Meg Reid overlooked nursed""".splitlines()
CONTEXTS = [
    (
        "The log confirms that {} before breakfast.",
        "On the second day, {} near the main entrance.",
    ),
    (
        "While the crew waited outside, {}.",
        "It was only later that we learned that {}.",
    ),
    (
        "According to the afternoon bulletin, {}.",
        "The witnesses recalled how {} by the fountain.",
    ),
    (
        "After a short break, {} in the courtyard.",
        "The director has since confirmed that {}.",
    ),
    (
        "The clerk noted that {} during the visit.",
        "At the end of the ceremony, {} backstage.",
    ),
    ("Once the room was quiet, {}.", "The written account says that {} on Tuesday."),
]
N = 24


def check():
    old = set(" ".join(VOCAB).lower().split())
    old.update(x.lower() for t in TRAIN + TEST for x in t)
    old.update(x.lower() for x in NAMES + VERBS)
    for a, b, _ in SPLITS.values():
        old.update((a + " " + b).lower().split())
    words = " ".join(BLOCKS).lower().split()
    assert len(BLOCKS) == N and len(set(words)) == 6 * N
    assert not old.intersection(words), old.intersection(words)


def block(i):
    people = BLOCKS[i].split()
    cases = [(a, v, b) for a, b in combinations(people[:4], 2) for v in people[4:]]
    rng = random.Random(401402 + i)
    state = ["single"] * 8 + ["missing"] * 2 + ["unknown", "conflict"]
    rng.shuffle(state)
    visible = [j for j, s in enumerate(state) if s != "missing"]
    rng.shuffle(visible)
    events = [tr[::s] for tr in cases for s in (1, -1)]
    keys = sum(map(variants, cases), [])
    rows = {
        "keys": keys,
        "queries": [f.format(k) for f in CONTEXTS[i % 6] for k in keys],
        "returns": ["Report — " + k + "." for k in keys],
        "alternate": ["The record confirms that " + k + "." for k in keys],
    }
    facts = []
    for t, (a, v, b) in enumerate(events):
        claim = dict(event="Report", actor=a, verb=v, patient=b, negative=False)
        st = state[t // 2]
        facts.append(
            []
            if st == "unknown"
            else (
                [claim, dict(claim, actor=b, patient=a)]
                if st == "conflict"
                else [claim]
            )
        )
    return (
        rows,
        dict(events=events, visible=visible),
        [f for f in facts for _ in range(2)] * 2,
        state,
    )


def write(root):
    check()
    for i in range(N):
        folder = root / str(i)
        folder.mkdir(parents=True, exist_ok=True)
        rows, bank, source, _ = block(i)
        for name, texts in rows.items():
            assert len(set(texts)) == len(texts)
            save(folder / (name + ".json"), texts)
        save(folder / "bank.json", bank)
        save(folder / "source.json", source)


if __name__ == "__main__":
    write(Path(sys.argv[1]))
