"""Q47 synthetic blocks. Transfer changes both the queries and the two openings."""

from pathlib import Path
from itertools import combinations
import random
from group_bank import variants, TRAIN, TEST
from group_transfer import NAMES, VERBS
from q45_data import SPLITS, save
from q46_data import VOCAB
from passive_data import BLOCKS
from q47_model import D, load

PEOPLE = """Abel Abigail Abraham Adaiah Adela Ahmed Aileen Aisha Alan Alexandra Alexis Alfonso Alfred Ali Alison Allan Anand Andrea Angela Anita Ann Anna Anthony Antonio Aprilia Archie Ariana Arnold Ashley Aubrey Austin Barbara Barry Bella Benjamin Beverly Bill Bobby Bonnie Brandon Brenda Brian Briony Bruce Bryant Byron Cadence Carmen Caroline Casey Catherine Cecilia Celeste Chelsea Cheryl Christine Christopher Cindy Claire Claudia Clayton Clifford Connie Crystal Cynthia Daniel Danielle Dennis Donna Douglas Edward Edwin Elaine Eleanor Elizabeth Emily Emma Enrique Estelle Ethan Evan Frances Francesca Francis Gary George Gerald Gilbert Grace Gregory Hailey Harry Hassan Heather Heidi Hubert Hunter Isabella Ivana Jacob Jamie Jane Janet Janice Jasmine Jason Jeffrey Jennifer Jeremy Jessica Jim Joan Jocelyn John Jonathan Jordan Joshua Joyce Julia Justin Karen Katherine Kathleen Kayla Kendra Kim Kimberly Lane Lara Laura Lauren Lawrence Leslie Linda Lionel Lisa Malcolm Matthew Megan Melissa Michael Michelle Miranda Morgan Nancy Natalie Nathaniel Neil Nelson Nicole Patricia Patrick Ravi Richard Ronald Ross Ryan Scott Sean Stephen Susan Thomas Timothy Vanessa William Xavier Zachary Zoe""".split()
ACTIONS = """abducted abused accosted adopted aggravated angered antagonized astonished avoided calmed baffled betrayed blackmailed blessed bribed bullied carried chased cheated classified compensated condemned confused conquered cornered defeated defied delighted deserted despised disarmed disciplined disobeyed drugged elected eliminated embraced envied evicted befuddled favored feared filmed fired fooled funded grabbed guarded hated healed hunted injured irritated kicked kidnapped kissed pushed loved named obeyed outranked overpowered painted passed penalized quoted raised respected robbed searched slapped stopped tackled targeted tempted tested threatened trapped tricked underestimated valued watched worshipped wounded""".split()
CONTEXTS = [
    ("Shortly after sunrise, {}.", "A note on file indicates that {} last Friday."),
    ("In the final hour, {}.", "The narrator explains that {} on the way home."),
    ("When the inquiry resumed, {}.", "At the station, a witness reported that {}."),
    ("During the trip, {}.", "We have since established that {} on arrival."),
    ("A recent statement reveals that {}.", "Just before the meeting ended, {}."),
    ("On a rainy evening, {}.", "A brief entry mentions that {} in November."),
]
TRANSFER = (
    "Only after the hearing did it emerge that {}.",
    "By the time we arrived, it was clear that {}.",
)
OPEN = (
    ("Report — ", "The record confirms that "),
    ("Update — ", "Witnesses stated that "),
)
N = 36
TOTAL = N + 6


def vocabulary():
    old = set(" ".join(VOCAB + BLOCKS).lower().split())
    old.update(x.lower() for t in TRAIN + TEST for x in t)
    old.update(x.lower() for x in NAMES + VERBS)
    for a, b, _ in SPLITS.values():
        old.update((a + " " + b).lower().split())
    rng = random.Random(47342)
    values = []
    for pool, count in [(PEOPLE, 4), (ACTIONS, 2)]:
        words = sorted(set(x for x in pool if x.lower() not in old))
        rng.shuffle(words)
        assert len(words) >= TOTAL * count, (len(words), count)
        values.append([words[i * count : (i + 1) * count] for i in range(TOTAL)])
    assert len({x.lower() for pool in values for b in pool for x in b}) == 6 * TOTAL
    return list(zip(*values))


def block(i):
    names, verbs = vocabulary()[i]
    cases = [(a, v, b) for a, b in combinations(names, 2) for v in verbs]
    rng = random.Random(471000 + i)
    state = ["single"] * 8 + ["missing"] * 2 + ["unknown", "conflict"]
    rng.shuffle(state)
    visible = [j for j, s in enumerate(state) if s != "missing"]
    rng.shuffle(visible)
    events = [tr[::s] for tr in cases for s in (1, -1)]
    keys = sum(map(variants, cases), [])
    contexts = TRANSFER if i >= N else CONTEXTS[i % 6]
    rows = dict(keys=keys, queries=[f.format(k) for f in contexts for k in keys])
    for name, p in zip(("returns", "alternate"), OPEN[i >= N]):
        rows[name] = [p + k + "." for k in keys]
    if i >= N:
        rows["extra"] = [
            p + k + "." for p in ("Update – ", "Update today — ") for k in keys
        ]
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


if __name__ == "__main__":
    lock = load(D / "lock.json")
    assert (N, TOTAL - N) == (lock["size"]["blocks"], lock["transfer"])
    for i in range(TOTAL):
        folder = Path("fresh", str(i))
        folder.mkdir(parents=True, exist_ok=True)
        rows, bank, source, _ = block(i)
        for name, texts in rows.items():
            assert len(set(texts)) == len(texts)
            save(folder / (name + ".json"), texts)
        save(folder / "bank.json", bank)
        save(folder / "source.json", source)
