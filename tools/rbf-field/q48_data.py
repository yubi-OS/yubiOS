"""Q48 fixed sample. Authored text, no inference or response to results."""

import hashlib
import json
from itertools import combinations, product
from pathlib import Path
from random import Random

D = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q48"
FIT, CAL, TEST = range(12), range(12, 18), range(18, 54)
PUD = "828f827759e7a9f89a8c42bfe79402dd65db71c3"
# Local paraphrases for this scenario, not universal synonym assertions.
FAMILIES = [
    "helped assisted|called phoned|praised commended|questioned queried|"
    "employed hired|rescued saved|chased pursued|informed notified",
    "taught instructed|guided directed|contacted reached|"
    "welcomed greeted",
    "comforted consoled|hugged embraced|defended protected|arrested apprehended|"
    "criticized faulted|deceived tricked|rewarded compensated|"
    "detained held|embarrassed flustered|followed trailed|"
    "interviewed quizzed|attacked assaulted|injured hurt|"
    "annoyed irritated|scolded reprimanded|examined inspected|"
    "frightened scared|amused entertained|obeyed heeded|"
    "supported backed|distracted diverted|watched observed|"
    "encouraged motivated|surprised startled",
]
# Regular transitive past and passive participle, including the irregular forms above.
FRAMES = [
    ("At dawn, {}.", "The log notes that {}."),
    ("On Tuesday, {}.", "A witness says that {}."),
    ("After the gathering, {}.", "The minutes indicate that {}."),
]


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def save(f, obj):
    f.parent.mkdir(exist_ok=True, parents=True)
    f.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False,
                            separators=(",", ":")) + "\n")


def names():
    pool = [a + b for a, b in product(
        "Azu Beli Cora Davi Eri Fara Geni Havi Ivo Jori Kela Luma Mavi Nira Ovi Peli".split(),
        "bel den fin gan lis mon nel rin sel tin ven win zan vor dor ket".split())]
    Random(48001).shuffle(pool)
    assert len(set(pool)) >= 216
    return pool


def clause(a, v, b, passive, actor_last, test):
    if not test:
        if passive:
            return (f"it was {b} who was {v} by {a}" if actor_last
                    else f"it was by {a} that {b} was {v}")
        return (f"it was {b} whom {a} {v}" if actor_last else f"it was {a} who {v} {b}")
    if passive:
        return (f"{b} was the one who was {v} by {a}" if actor_last
                else f"{a} was the one by whom {b} was {v}")
    return (f"{b} was the one whom {a} {v}" if actor_last
            else f"{a} was the one who {v} {b}")


def neutral(a, v, b):
    return [f"{a} {v} {b}", f"{b} was {v} by {a}"]


def block(i):
    split = 0 if i in FIT else 1 if i in CAL else 2
    rng = Random(480200 + i)
    people = names()[4*i:4*i+4]
    verbs = [p.split() for p in FAMILIES[split].split("|")]
    # Cycle through a disjoint menu in each split.
    actions = [verbs[(2*i+j) % len(verbs)] for j in (0, 1)]
    labels = ["yes"] * 3 + ["missing", "unknown", "conflict"]
    rng.shuffle(labels)
    pairs = list(combinations(people, 2))
    rng.shuffle(pairs)
    events, keys, synonyms, messages, queries = [], [], [], [], []
    for j, pair in enumerate(pairs):
        v, w = actions[j % 2]
        for a, b in (pair, pair[::-1]):
            events.append((a, v, b))
            keys.extend(neutral(a, v, b))
            synonyms.extend(neutral(a, w, b))
            messages.extend("Report — " + s + "." for s in neutral(a, v, b))
            for op, voice, last in product(range(2), repeat=3):
                s = clause(a, v, b, voice, last, split == 2)
                queries.append(FRAMES[split][op].format(s))
    a, v, b = events[0]
    c = next(p for p in people if p not in (a, b))
    queries += [f"It is false that {a} {v} {b}.", f"{b} was {v}.",
                f"{c} denied that {a} {v} {b}.", f"Did {a} really do that to {b}?"]
    visible = [j for j in range(6) if labels[j] != "missing"]
    rng.shuffle(visible)
    # An alternate predicate on the same participants replaces an event in deletion tests.
    spare = []
    for j, (a, _, b) in enumerate(events):
        spare.extend(neutral(a, actions[1-(j//2) % 2][1], b))
    groups = dict(keys=keys, synonyms=synonyms, spare=spare, queries=queries,
                  messages=messages)
    assert len(set(sum(groups.values(), []))) == 196
    return groups, events, labels, visible


def prose(path):
    raw = path.read_bytes()
    assert hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == PUD
    cases = []
    for s in raw.decode().strip().split("\n\n"):
        rows = [l.split("\t") for l in s.splitlines()
                if "\t" in l and l.split("\t")[0].isdigit()]
        for w in rows:
            if w[3] != "VERB" or w[4] not in ("VBD", "VBN"):
                continue
            children = {r[7]: r[1] for r in rows if r[6] == w[0] and r[3] == "PROPN"}
            if "nsubj" in children and "obj" in children:
                sent = s.split("# text = ")[1].splitlines()[0]
                sid = s.split("# sent_id = ")[1].splitlines()[0]
                a, b = children["nsubj"], children["obj"]
                cases.append((sid, sent, f"{a} {w[1]} {b}", f"{b} {w[1]} {a}"))
    assert len(cases) == 15
    return cases


def rows(i):
    return sum(block(i)[0].values(), [])


def gen(pud):
    for i in range(54):
        yield str(i), rows(i)
    yield "prose", [s for _, *triple in prose(pud) for s in triple]


if __name__ == "__main__":
    import sys
    directory = Path(sys.argv[1])
    manifest = {}
    for k, texts in gen(Path(sys.argv[2])):
        f = directory / (k + ".json")
        save(f, texts)
        manifest[k] = digest(f)
    save(directory / "texts.json", manifest)
