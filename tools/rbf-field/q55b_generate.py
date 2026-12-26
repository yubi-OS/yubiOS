"""Corrected event renderer for Q55b. Same external Q54 feedback interface."""

import re
from pathlib import Path

import numpy as np
from q54_decoder import unit
from q55_frames import FIELDS, ITEMS, NUMBERS, PAST, PEOPLE, VALUES, fact
from q55_generate import ROUTES, evidence
from q55_generate import Generator as Base

WORDS = (
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
)

PART = {**PAST, "give": "given", "show": "shown"}


def phrase(f, style="active", spell=False):
    a, b, v, n, t, neg = (f[k] for k in FIELDS)
    obj = f"{WORDS[n - 2] if spell else n} {t}"
    verb = f"did not {v}" if neg else PAST[v]
    trailing = ("not " if neg else "") + PART[v]
    if style == "active":
        return f"{a} {verb} {obj} to {b}."
    if style == "passive":
        return f"{obj[0].upper() + obj[1:]} were {trailing} to {b} by {a}."
    if style == "dative":
        return f"{a} {verb} {b} {obj}."
    if style == "recipient":
        return f"{b} was {trailing} {obj} by {a}."
    raise ValueError("unsupported surface")


def parse(s):
    """Recover a frame from controlled English, independently of the generating vector."""
    if not isinstance(s, str) or len(s) > 150:
        return None
    tokens = re.findall(r"\w+", s)
    names = [t for t in tokens if t in PEOPLE]
    nums = [w for w in tokens if w.isdecimal() or w.lower() in WORDS]
    items = [w for w in tokens if w in ITEMS]
    verbs = [v for v in PAST if {v, PAST[v], PART[v]}.intersection(tokens)]
    if (
        len(names) != 2
        or names[0] == names[1]
        or (len(nums), len(items), len(verbs)) != (1, 1, 1)
    ):
        return None
    spell = not nums[0].isdecimal()
    n = WORDS.index(nums[0].lower()) + 2 if spell else int(nums[0])
    if n not in NUMBERS:
        return None
    for style in ("active", "passive", "dative", "recipient"):
        a, b = names if style in ("active", "dative") else names[::-1]
        f = {
            "actor": a,
            "recipient": b,
            "verb": verbs[0],
            "item": items[0],
            "count": n,
            "negative": "not" in tokens,
        }
        if phrase(f, style, spell) == s:
            return f
    return None


def alternatives(scores, row, roles):
    blocks = np.split(scores, np.cumsum([len(a) for a in VALUES])[:-1])
    a, b = np.argsort(-(blocks[0] + blocks[1]), kind="stable")[:2]
    # Positive when the person is the actor. Subtract the two locally centered responses.
    x = unit(row)[0]
    local = np.einsum("ij,ij->i", x - roles["centers"], roles["axes"]) + roles["bias"]
    order_strength = local[a] - local[b]
    if order_strength < 0:
        a, b = b, a
    order = [np.argsort(-z, kind="stable") for z in blocks]
    v, n, t, neg, voice = [
        vals[i[0]] for vals, i in zip(VALUES[2:], order[2:], strict=True)
    ]
    primary = {
        "actor": PEOPLE[a],
        "recipient": PEOPLE[b],
        "verb": v,
        "item": t,
        "count": n,
        "negative": neg,
    }
    reverse = {**primary, "actor": PEOPLE[b], "recipient": PEOPLE[a]}
    other_verb = {**primary, "verb": VALUES[2][order[2][1]]}
    other_sign = {**primary, "negative": not neg}
    opposite = "passive" if voice == "active" else "active"
    surfaces = [
        (primary, voice, False),
        (primary, opposite, False),
        (primary, "dative", False),
        (primary, "recipient", False),
        (primary, voice, True),
        (reverse, voice, False),
        (other_verb, voice, False),
        (other_sign, voice, False),
        (primary, "dative", True),
    ]
    return [
        {"text": phrase(f, style, spell), "frame": fact(f)}
        for f, style, spell in surfaces
    ]


class Generator(Base):
    def __init__(self, directory):
        super().__init__(directory)
        with np.load(Path(directory) / "roles.npz", allow_pickle=False) as d:
            self.revised = {k: d[k] for k in ("mean", "weights", "offset")}
            self.roles = {k: d[k] for k in ("centers", "axes", "bias")}

    def propose(self, row):
        scores = evidence(row, self.router)
        if ROUTES[int(scores.argmax())] != "event":
            return super().propose(row)
        result = alternatives(evidence(row, self.revised), row, self.roles)
        return {"route": "event", "routing_scores": scores.tolist(), "options": result}
