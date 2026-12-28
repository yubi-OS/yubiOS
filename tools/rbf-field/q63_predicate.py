"""Single-vector verb competition. The two-person and payload bindings stay fixed."""

from itertools import product
from pathlib import Path

import numpy as np
from q53_data import load
from q54_decoder import unit
from q55_frames import PEOPLE
from q55b_generate import parse, phrase
from q56_select import ANCHOR, WEIGHT, Selector
from q57_cache import stream
from q60_acquire import expand, swap
from q60_head import _menu
from q62_fusion import GAIN, Fusion
from q62_reference import ROOT, references
from q62_selector import V, ridge


def fit(folder):
    """Reference-only target is the verb after 'to' in the suggestion clause."""
    rows = references()
    data, hashes = stream(folder, "train")
    if hashes != load(ROOT / "fit.json")["batches"]:
        raise ValueError("reference batches changed")
    x = unit(np.stack([data[r["text"]] for r in rows]))
    y = np.zeros((len(rows), len(V)))
    for i, r in enumerate(rows):
        t = r["text"]
        if "Despite a suggestion " in t or "despite a proposal " in t:
            phrase = t.split("suggestion ", 1)[-1].split("proposal ", 1)[-1]
            verb = phrase.removeprefix("not ").split()[1]
            if verb == r["gold"]["verb"] or verb not in V:
                raise ValueError("expected a different verb")
            y[i, V.index(verb)] = 1.0
    if y.sum() != 3584:
        raise ValueError("invalid proposal references")
    return np.vstack((ridge(x - x.mean(0), y - y.mean(0), 0.05), y.mean(0)))


def extend(options):
    frames = _menu({"options": options})
    if len(frames) != 13:
        raise ValueError("need the original thirteen")
    f = frames[0]
    style = "active" if phrase(f) == options[0]["text"] else "passive"
    result = list(options)
    for v in V:
        if v in (f["verb"], frames[6]["verb"]):
            continue
        for direction, sign in product((f, swap(f)), (False, True)):
            g = dict(direction, verb=v, negative=sign)
            result.append({"text": phrase(g, style), "frame": g})
    return result


class AllVerbs:
    def __init__(self, generator):
        self.generator = generator

    def propose(self, row):
        proposal = expand(self.generator.propose(row))
        if proposal["route"] == "event":
            proposal = dict(proposal, options=extend(proposal["options"]))
        return proposal


def checked(options):
    if len(options) not in (13, 29) or (
        len(options) == 29 and options != extend(options[:13])
    ):
        raise ValueError("unexpected predicate menu")
    _menu({"options": options[:13]})
    if len({o["text"] for o in options}) != len(options) or any(
        parse(o["text"]) != o["frame"] for o in options
    ):
        raise ValueError("invalid predicate captions")


class Predicate(Fusion):
    """Frozen Q62b control extended to 29 options, or guarded Q63."""

    def __init__(self, weights, mode="q63"):
        super().__init__(weights)
        if mode not in ("q63", "wide", "plain", "reanchor"):
            raise ValueError("invalid predicate mode")
        self.variant = mode
        self.background = np.load(
            Path(weights) / "q63-background.npy", allow_pickle=False
        )
        if (
            self.background.shape != (1025, len(V))
            or not np.isfinite(self.background).all()
        ):
            raise ValueError("invalid proposal readout")

    def select(self, row, proposal, vectors):
        if proposal["route"] != "event":
            return dict(
                Selector.select(self, row, proposal, vectors), selector=self.variant
            )
        opts = proposal["options"]
        checked(opts)
        x = unit(row)
        keys = unit(vectors)
        if len(x) != 1 or len(keys) != len(opts):
            raise ValueError("one vector and its aligned keys required")
        x = x[0]
        cos = keys @ x
        nearest = int(cos.argmax())
        if cos[nearest] >= ANCHOR:
            return dict(
                Selector.select(self, row, proposal, vectors), selector=self.variant
            )
        z = x - self.state["center"]
        strength = float(z @ self.gate[:-1] + self.gate[-1])
        limit = len(opts) if self.variant in ("wide", "reanchor") else 13
        s = self.state
        _, main, interaction = self.evidence(row)
        k = int(np.argmax(z @ s["style"]))
        role = 0.5 * (main + interaction + (x - s["centers"][k]) @ s["axes"][k])

        def margin(o):
            f = o["frame"]
            return role[PEOPLE.index(f["actor"])] - role[PEOPLE.index(f["recipient"])]

        indices = np.arange(limit)
        anchor = int(
            np.argmax(
                cos[indices] + WEIGHT / 2 * np.array([margin(opts[i]) for i in indices])
            )
        )
        chosen = anchor
        if strength >= 0.5:
            f = opts[anchor]["frame"]
            y = z @ s["field"] + s["offset"]
            other = z @ self.background[:-1] + self.background[-1]
            best = {}
            for i, o in enumerate(opts):
                if self.variant != "wide" and i in (1, 2, 3, 4, 8):
                    continue
                v = V.index(o["frame"]["verb"])
                best[v] = max(best.get(v, -np.inf), cos[i])

            def rank(i):
                v = V.index(opts[i]["frame"]["verb"])
                if self.variant == "wide":
                    score = best[v] + GAIN * y[v]
                else:
                    score = best[v] + 0.06 * y[v]
                    if self.variant != "plain":
                        score -= 0.03 * other[v]
                return score, cos[i], -i

            chosen = max(
                (
                    i
                    for i, o in enumerate(opts)
                    if o["frame"]["actor"] == f["actor"]
                    and o["frame"]["negative"] == f["negative"]
                ),
                key=rank,
            )
        return {
            "selector": self.variant,
            "route": "event",
            "reason": "competition" if strength >= 0.5 else "roles",
            "proposal_score": strength,
            "index": chosen,
            "caption": opts[chosen]["text"],
            "frame": opts[chosen]["frame"],
            "cosine": float(cos[chosen]),
            "verified": False,
        }
