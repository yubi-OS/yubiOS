"""Authored challenge. Materialize before running the prediction-only process."""

import hashlib, itertools, json, random, sys
from pathlib import Path
from group_bank import variants, TRAIN, TEST
from group_transfer import NAMES, VERBS

SPLITS = {
    "fit": (
        "Ada Theo Iris Malik Otto Lila",
        "called coached backed warned",
        ("At the harbor, {} before lunch.", "The diary confirms that {} in March."),
    ),
    "cal": (
        "Omar Vera Nadia Drew Caleb Pia",
        "advised contacted defended selected",
        ("As the doors opened, {}.", "The report that {} surprised the committee."),
    ),
    "test": (
        "Sasha Roman Talia Boris Gwen Idris",
        "assisted consulted notified encouraged",
        (
            "It was during the rehearsal that {}.",
            "Despite a long delay, {} just as the hall emptied.",
        ),
    ),
}


def save(path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def receipt(triple):
    return "Report — " + " ".join(triple) + "."


def create(w):
    used = set(NAMES + VERBS) | set(itertools.chain.from_iterable(TRAIN + TEST))
    for index, (split, (names, verbs, frames)) in enumerate(SPLITS.items()):
        words = (names + " " + verbs).split()
        assert len(set(words)) == 10 and used.isdisjoint(words)
        used.update(words)
        rng = random.Random(45001 + index)
        cases = [
            (a, v, b)
            for a, b in itertools.combinations(names.split(), 2)
            for v in verbs.split()
        ]
        directed = [tr[::s] for tr in cases for s in [1, -1]]
        order = rng.sample(range(60), 60)
        masks = ["missing"] * 12 + ["unknown"] * 6 + ["conflict"] * 6 + ["single"] * 36
        status = [masks[order.index(i)] for i in range(60)]
        prompts = []
        source = []
        expected = []
        for f in frames:
            for i, event in enumerate(cases):
                for j, s in enumerate(variants(event)):
                    k = 2 * i + j // 2
                    a, v, b = directed[k]
                    prompts.append(f.format(s))
                    facts = [
                        dict(event="Report", actor=a, verb=v, patient=b, negative=False)
                    ]
                    if status[i] == "unknown":
                        facts = []
                    if status[i] == "conflict":
                        facts.append(dict(facts[0], actor=b, patient=a))
                    source.append(facts)
                    expected.append(dict(target=k, state=status[i], voice=j % 2))
        save(w / (split + ".source"), source)
        save(w / (split + ".gold"), expected)
        save(
            w / (split + ".bank"),
            dict(
                events=directed,
                visible=[i for i, s in enumerate(status) if s != "missing"],
            ),
        )
        for suffix, rows in [
            ("keys", sum(map(variants, cases), [])),
            ("queries", prompts),
            ("returns", list(map(receipt, directed))),
        ]:
            assert len(rows) == len(set(rows))
            save(w / f"{split}-{suffix}.json", rows)


if __name__ == "__main__":
    create(Path(sys.argv[1]))
