"""Fresh Q47 receiver replication. Generate text, never predictions."""

from pathlib import Path
from itertools import combinations
from random import Random
import sys
from q45_data import save, digest
from q47_data import (
    TRAIN,
    TEST,
    NAMES,
    VERBS,
    VOCAB,
    BLOCKS,
    SPLITS,
    PEOPLE as BEFORE,
    ACTIONS,
)

OUT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/nearest"
N = 72
PEOPLE = """Athena Noah Dimitri Damian Corey Bailey Jan Cassandra Faye Alejandra Caitlin Harvey Eloise Eli Cooper Mackenzie Mario Cassidy Amalia Clint Riya Alden Olga Asher Elliott Cameron Roberto Jackson Daryl Madison Lindsey Jenna Corinne Will Althea Amani Adriano Teresa Blaine Nisha Amara Valerie Annabelle Abe Anouk Sergio Ariadne Alberto Daisy Daniela Bob Doug Clement Tony Becca Matt Samuel Ami Yolanda Marcel Kofi Abbie Levi Dev Lydia Ansel Amir Felicia Yuna Ayla Brittany Damon Brianna Debra Vijay Jesse Azra Alessandra Sonia Annika Joao Blair Anne Fern Monica Katie Kate Arianna Carson Mina Antonia Anastasia Colleen Amanda Alejandro Adelaide Alvaro Cory Victoria Carly Eva Angelina Tariq Clarence Martha Chad Helena Franklin Alana Clyde Beatrix Zain Ahmad Delilah Jacqueline Craig Taylor Josiah Belinda Nikhil Judith Abdul Eliza Ashton Alistair Dexter Kenji Yuri Dylan Farid Don Damien Diane Amy Carl Paolo Juan Alessio Angie Amelie Cary Yuki Aditya Danna Brynn Arturo Dustin Bradley Gladys Gio Steven Amrita Fabian Lucas Britney Miguel Apollo Johnny Kristen Samantha Gordon Caspar Aldo Adriana Nick Haruto Kelsey Pablo Carlos Alyssa Carla Alisha Dalia Jisoo Ananya Bryan Denise Sophia Gustavo Devin Adnan Becky Fernando Olivia Jared Marc Judy Hiroko Kara Brielle Charles Carolyn Peng Emeka Autumn Maggie Ibrahim Zoya Amirah Addison Nala Gail Pierre Luigi Javier Faith Dan Bobbi Beatriz Jamal Alonso Ricardo Eduardo Celina Jorge Florence Gene Alfie Armin Leo Cathy Julius Ava Josie Mike Alonzo Cyrus Axel Jill Freddy Davina Cecily Carlo Earl Atlas Jay Abby Arun Ayesha Edgar Alex Enid Simran Eve Emmett Sanaa Minho Katelyn Gael Philippe Joy Jenny Antonella Genevieve Darnell Jess Luke Pam Albert Kiara Roy Hank Trevor Giselle Barnaby Alberta Courtney Ida Chase Bryce Tim Anwar Darren Erika Carole Brad Neha Elijah Aaliyah Chanel Mateo Bilal Erik Darius Brett Mei Bernie Aidan""".split()
VERBS_NEW = """credited audited diagnosed surrounded bathed badgered licensed banned dispatched crushed matched bored housed begged collected murdered cursed attracted admonished moved exposed sentenced documented humiliated answered analyzed jailed appreciated anointed distressed prosecuted battered served benefited awakened afflicted executed shocked corrected touched displeased removed chided boosted exhausted captured disgraced absolved liked recorded flattered handled censured accepted intimidated briefed dressed alerted booked cautioned killed dazzled depressed cherished charmed mocked covered decorated assured bothered bewildered noticed dominated expelled admitted armed disqualified labeled baptized alarmed suspected asked banished abhorred ambushed doubted adored married engaged buried treated identified amazed excited disturbed released acclaimed belittled bashed deported accused pitied dated disgusted excused equipped assaulted frightened charged intrigued exploited barred framed hospitalized affected judged authorized apprehended dropped abetted commanded punished forced denounced terrified accommodated blacklisted blinded harassed harmed checked frustrated abandoned accredited delayed reported vaccinated cured haunted enticed crowned managed blocked alienated""".split()
CONTEXTS = [
    ("After the ferry docked, {}.", "A field note says that {} in July."),
    ("The evening dispatch reports that {}.", "Late on Wednesday, {} at the fair."),
    ("Just as the bell rang, {}.", "The archivist noted that {} before the trip."),
    ("A week before the elections, {}.", "At the interview we learned that {}."),
    ("The next morning, {} by the river.", "A letter reveals that {} that autumn."),
    ("On the way to the venue, {}.", "Several people said that {} near the park."),
]
FORM = ("passive", "active", "clause")


def check():
    old = set(" ".join(VOCAB + BLOCKS).lower().split())
    old.update(x.lower() for t in TRAIN + TEST for x in t)
    old.update(x.lower() for x in NAMES + VERBS + BEFORE + ACTIONS)
    for a, b, _ in SPLITS.values():
        old.update((a + " " + b).lower().split())
    words = {x.lower() for x in PEOPLE + VERBS_NEW}
    assert not words & old and len(words) == N * 6 and len(PEOPLE) == N * 4
    assert all(v.endswith("ed") for v in VERBS_NEW)


def block(i):
    rng = Random(56916000 + i)
    pairs = [
        (a, v, b)
        for a, b in combinations(PEOPLE[4 * i : 4 * i + 4], 2)
        for v in VERBS_NEW[2 * i : 2 * i + 2]
    ]
    events = [e[::d] for e in pairs for d in (1, -1)]
    state = ["single"] * 8 + ["missing"] * 2 + ["unknown", "conflict"]
    rng.shuffle(state)
    visible = [j for j, s in enumerate(state) if s != "missing"]
    rng.shuffle(visible)
    ids = [2 * j + d for j in visible for d in (0, 1)]
    neutral = [(f"{a} {v} {b}", f"{b} was {v} by {a}") for a, v, b in events]
    keys = [s for j in ids for s in neutral[j]]
    queries = [
        ctx.format(s) for ctx in CONTEXTS[i % 6] for pair in neutral for s in pair
    ]
    order = rng.sample(range(72), 72)
    messages = []
    for token in order:
        t, g = divmod(token, 3)
        a, p = neutral[t]
        messages.append(
            ("Report — " + p, "Report — " + a, "The record confirms that " + p)[g] + "."
        )
    assert len(set(keys + queries + messages)) == 208
    return (
        dict(keys=keys, queries=queries, messages=messages),
        events,
        state,
        ids,
        order,
    )


def make(root):
    check()
    manifest = {}
    for i in range(N):
        folder = root / str(i)
        folder.mkdir(exist_ok=True, parents=True)
        for k, v in block(i)[0].items():
            p = folder / (k + ".json")
            save(p, v)
            manifest[str(p.relative_to(root))] = digest(p)
    return manifest


if __name__ == "__main__":
    save(OUT / "texts.json", make(Path(sys.argv[1])))
