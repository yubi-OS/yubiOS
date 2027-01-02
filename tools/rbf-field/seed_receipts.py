"""Record rowwise paired scores and decision margins from the final checkpoints."""

import hashlib, json, sys
from pathlib import Path
import numpy as np
import torch
from paired_training import ARMS, SEEDS, f1, Grounded, expand
from integration_data import c, get, save


def audit(root):
    torch.set_num_threads(1)
    rows, x, _, held = c.bank()
    cards = get("grounded/cards.json")
    where = {rows[i]["term"]: i for i in held}
    out = {}
    for seed in SEEDS:
        folder = root / str(seed)
        obj = json.loads((folder / "result.json").read_text())
        log = {}
        for arm in ARMS:
            texts = obj["answers"][arm]
            scores = [
                f1(rows[i]["text"], line) for i, line in zip(held, texts, strict=True)
            ]
            new = dict(
                f1=scores,
                answersSha256=hashlib.sha256(json.dumps(texts).encode()).hexdigest(),
            )
            ref = obj["scores"][arm]
            np.testing.assert_allclose(np.mean(scores), ref["f1"])
            if seed != SEEDS[0] and arm != "E":
                new["checkpoint"] = hashlib.sha256(
                    (folder / (arm + ".state")).read_bytes()
                ).hexdigest()
            if arm in ("D", "E"):
                g = Grounded(arm)
                if seed != SEEDS[0]:
                    g.reader = c.Reader(folder, arm)
                z = []
                for card in cards:
                    terms = card["concepts"]
                    lines = expand(terms, card["templates"])
                    left, right = g.scores(x[[where[card["term"]]]], lines, terms)[0]
                    z.append(float(right - left))
                assert sum(abs(v) <= 1e-7 for v in z) == ref["ties"]
                assert (
                    sum(
                        abs(v) > 1e-7 and int(v > 0) == item["verified"]
                        for item, v in zip(cards, z, strict=True)
                    )
                    == ref["cardCorrect"]
                )
                new["rightMinusLeft"] = z
            log[arm] = new
        out[seed] = log
    save(
        "seed-audit.json",
        dict(
            field=[rows[i]["term"] for i in held],
            cards=[i["term"] for i in cards],
            bySeed=out,
        ),
    )


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
