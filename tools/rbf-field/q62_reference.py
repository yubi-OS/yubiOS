"""Only the within-half dyads train the Q62 vector readouts."""

import itertools
import random

from q53_data import HERE
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import PART, phrase

ROOT = HERE.parents[1] / "papers/data/rbf-field/q62"
STYLES = ("active", "passive", "dative", "recipient")
TRAIN = ("quietly", "promptly", "personally", "finally", "actually", "")
SEED = 620031


def core(f, style, word):
    tokens = phrase(f, style)[:-1].split()
    if word:
        v = f["verb"]
        index = tokens.index(
            v
            if f["negative"] and style in ("active", "dative")
            else PART[v]
            if style in ("recipient", "passive")
            else PAST[v]
        )
        tokens.insert(index, word)
    return " ".join(tokens)


def references():
    """Each group fixes a base transfer, pairing sign, reversal and two background signs."""
    rng = random.Random(SEED)
    rows = []
    for half in (PEOPLE[:8], PEOPLE[8:]):
        for a, b in itertools.combinations(half, 2):
            for style in STYLES:
                for place in ("before", "after"):
                    v, w = rng.sample(tuple(PAST), 2)
                    count, item = rng.choice(NUMBERS), rng.choice(ITEMS)
                    word = rng.choice(TRAIN)
                    for noise, neg, flip in itertools.product(
                        ("clean", "yes", "no"), (False, True), (False, True)
                    ):
                        actor, recipient = (b, a) if flip else (a, b)
                        fact = {
                            "actor": actor,
                            "recipient": recipient,
                            "verb": v,
                            "count": count,
                            "item": item,
                            "negative": neg,
                        }
                        body = core(fact, style, word)
                        text = f"The file reports that {body}."
                        if noise != "clean":
                            proposal = (
                                f"{'not ' if noise == 'no' else ''}to {w} the {item}"
                            )
                            if place == "before":
                                text = f"Despite a suggestion {proposal}, the file reports that {body}."
                            else:
                                text = f"The file reports that {body}, despite a proposal {proposal}."
                        rows.append({"text": text, "gold": fact, "style": style})
    if len({r["text"] for r in rows}) != 5376:
        raise ValueError("duplicate reference")
    return rows


def prepare(folder):
    texts = sorted((r["text"] for r in references()), key=digest)
    batches(folder, "train", texts)
    return digest("\n".join(texts))
