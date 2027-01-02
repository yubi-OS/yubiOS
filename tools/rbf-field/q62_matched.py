"""Cross proposal placement on the same new Q62b transfers."""

import itertools
import random

import numpy as np
from q53_data import HERE, load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST
from q55_freeze import digest
from q60_crop import screen
from q62_fusion import presence
from q62_panel import pair
from q62_reference import ROOT, STYLES, core, references

DEST = ROOT / "placement"


def generate():
    rng = random.Random(621342)
    for i in range(16):
        a, b = pair(3, i)
        verbs = rng.sample(tuple(PAST), 4)
        items, counts = rng.sample(ITEMS, 2), rng.sample(NUMBERS, 2)
        for j, style, neg, flip in itertools.product(
            range(2), STYLES, (False, True), (False, True)
        ):
            actor, recipient = (b, a) if flip else (a, b)
            v, w = verbs[2 * j : 2 * j + 2]
            f = {
                "actor": actor,
                "recipient": recipient,
                "verb": v,
                "count": counts[j],
                "item": items[j],
                "negative": neg,
            }
            fact = core(f, style, "")
            transfer = (
                "the register confirms that " if j else "the review verified that "
            ) + fact
            clean = transfer[0].upper() + transfer[1:]
            for pos, noise in (
                ("clean", "clean"),
                ("prefix", "yes"),
                ("prefix", "no"),
                ("suffix", "yes"),
                ("suffix", "no"),
            ):
                proposed = (
                    (
                        "despite the initial proposal "
                        if j
                        else "despite an earlier request "
                    )
                    + ("not " if noise == "no" else "")
                    + f"to {w} the {items[j]}"
                )
                if pos == "prefix":
                    text = proposed[0].upper() + proposed[1:] + ", " + transfer
                elif pos == "suffix":
                    text = clean + ", " + proposed
                else:
                    text = clean
                yield {
                    "block": i,
                    "panel": pos,
                    "style": style,
                    "noise": noise,
                    "text": text + ".",
                    "gold": f,
                    "proposal": None if noise == "clean" else w,
                }


def prepare(raw, folder):
    rows = list(generate())
    texts = sorted({r["text"] for r in rows}, key=digest)
    audit = screen(texts)
    old = set()
    for p in ("q60/validation", "q61", "q61/modifier", "q62"):
        old.update(r["text"] for r in load(ROOT.parent / p / "panel.json"))
    old.update(r["text"] for r in references())
    if len(texts) != 2560 or old.intersection(texts) or any(audit["overlap"].values()):
        raise ValueError("nonfresh or incomplete panel")
    save(folder / "panel.json", rows)
    batches(folder, "placed", texts)
    gate = presence(raw)
    np.save(folder / "q62-presence.npy", gate, allow_pickle=False)
    lock = {
        "fit": sha(raw / "fit.json"),
        "panel": sha(folder / "panel.json"),
        "gate": sha(folder / "q62-presence.npy"),
        "keys": digest("\n".join(texts)),
        "scripts": {k: sha(HERE / ("q62_" + k + ".py")) for k in ("fusion", "matched")},
        "history": audit,
    }
    save(folder / "freeze.json", lock)
    return lock
