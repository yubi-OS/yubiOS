"""Reconstruct the mixed choice by chord cost through the SSM decode interface."""

import ssm
from nexus_blind import Offline
from q53_data import load
from q54_decoder import unit
from q55_frames import PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import Generator
from q57_cache import stream
from q60_acquire import expand
from q60v_run import WIDTHS, inputs


class MixedCheck:
    """Use the actual adapted Q56 decision. Score fields without q60_mix.select."""

    def __init__(self, direction, state):
        self.direction = direction
        self.state = state

    def select(self, row, proposal, vectors):
        role = self.direction.select(row, proposal, vectors)
        if role["reason"] != "direction":
            return role
        opts = proposal["options"]
        x, v = unit(row)[0], unit(vectors)
        if len(opts) not in WIDTHS or len(opts) != len(v):
            raise ValueError("bad menu")
        y = (x - self.state["center"]) @ self.state["coef"]
        chord = ((v - x) ** 2).sum(axis=1)
        prototype = {opts[i]["frame"]["verb"]: chord[i] for i in (0, 6)}
        actor = role["frame"]["actor"]

        def cost(i):
            f = opts[i]["frame"]
            verb = f["verb"]
            gain = y[len(PEOPLE) + tuple(PAST).index(verb)]
            if f["negative"]:
                gain += y[-1]
            return (25 * prototype[verb] - gain, chord[i], i)

        j = min(
            (i for i, o in enumerate(opts) if o["frame"]["actor"] == actor), key=cost
        )
        return {
            "route": proposal["route"],
            "verified": False,
            "index": j,
            "frame": opts[j]["frame"],
            "caption": opts[j]["text"],
            "cosine": float(v[j] @ x),
            "selector": "mixed-validation",
        }


class Expanded:
    def __init__(self, generator):
        self.generator = generator

    def propose(self, row):
        return expand(self.generator.propose(row))


def report(raw, folder):
    src, _, (_, adapted, state) = inputs(raw, folder)
    bank, meta = stream(folder, "feedback")
    if meta != load(folder / "choices.json")["feedback"]:
        raise ValueError("changed feedback")
    gen = Generator(raw / "weights")
    reader = MixedCheck(adapted, state)
    menus = load(folder / "menu.json")
    frozen = load(folder / "selected.json")
    counts = {}
    for width, generator in zip(WIDTHS, (gen, Expanded(gen)), strict=True):
        name = "mix_" + str(width)
        checked = skipped = 0
        for text, vector in src.items():
            k = digest(text)
            menu = menus[k][:width]
            if not menu:
                if frozen[k][name] is not None:
                    raise ValueError("expected deferral")
                skipped += 1
                continue
            cache = Offline({s: bank[s] for s in menu})
            answer = ssm.decode(vector, generator, cache, selector=reader)
            if (
                answer["verified"]
                or answer["selected"]["verified"]
                or [o["text"] for o in answer["options"]] != menu
                or answer["selected"]["index"] != frozen[k][name]
            ):
                raise ValueError("SSM replay mismatch " + k)
            checked += 1
        counts[name] = {"reproduced": checked, "deferred": skipped}
    return counts
