"""Post-score Q67 diagnostics. Inspect the backgrounds only after decisions are saved."""

import gzip
import json
import re
from collections import Counter

import numpy as np
from q54_decoder import unit
from q55_generate import evidence
from q55b_generate import Generator, alternatives
from q60_acquire import expand
from q63_predicate import extend
from q65_reader import VERBS
from q67_replay import choice
from q67_trace import ARCHIVE, OUT, ROOT


def inspect(tag, gen, model):
    live = tag.startswith("live-")
    panel = ARCHIVE / ("paired" if tag == "paired" else "")
    rows = json.loads(
        (OUT / "challenge.json" if live else panel / "panel.json").read_bytes()
    )
    stream = (
        OUT / ("qa.npz" if tag == "live-1" else "qb.npz")
        if live
        else panel / "queries.npz"
    )
    with np.load(stream, allow_pickle=False) as f:
        vectors = f["vectors" if live else "queries"].astype("<f4")
    records = json.loads(gzip.decompress((OUT / (tag + ".json.gz")).read_bytes()))[
        "records"
    ]
    c = Counter()
    no_route = []
    for i, (r, row, x) in enumerate(zip(records, rows, vectors, strict=True)):
        gold = row["fact"]
        picked = choice(r, "policy", "q65e")[0]
        alt = choice(r, "policy", "contrast")[0]
        if picked is None:
            # Ignore only routing. No forced choice and no credit toward delivery.
            opts = alternatives(evidence(x, gen.revised), x, gen.roles)
            wide = extend(expand({"route": "event", "options": opts})["options"])
            offered = gold in [o["frame"] for o in wide]
            no_route.append(
                {
                    "row": i,
                    "route": r["route"],
                    "form": row["form"],
                    "view": row["view"],
                    "forced_offer": offered,
                }
            )
            continue
        if row["view"] == "clean":
            c["clean_wrong_verb"] += int(picked["fields"]["verb"] != gold["verb"])
            continue
        clean = rows[i - i % 3]
        if (
            clean["view"] != "clean"
            or clean["fact"] != gold
            or clean["text"] not in row["text"]
        ):
            raise ValueError("unmatched view")
        words = set(re.findall(r"\w+", row["text"].replace(clean["text"], "", 1)))
        (rival,) = set(VERBS) & words
        if rival == gold["verb"]:
            raise ValueError("ambiguous background")
        c["routed_competitors"] += 1
        head = (unit(x)[0] - model["center"]) @ model["axes"] + model["offset"]
        top = VERBS[int(head[40:].argmax())]
        c["proposal_top_rival"] += int(top == rival)
        c["proposal_top_target"] += int(top == gold["verb"])
        verb = picked["fields"]["verb"]
        if verb != gold["verb"]:
            c["wrong_verb"] += 1
            c["wrong_is_rival"] += int(verb == rival)
            c["wrong_and_proposal_top_target"] += int(top == gold["verb"])
        if picked["fields"] == gold and alt["fields"] != gold:
            c["harm"] += 1
            c["harm_and_proposal_top_target"] += int(top == gold["verb"])
        if row["view"] == "cue":
            for arm in ("q65e", "contrast"):
                left = choice(records[i - 1], "policy", arm)[0]
                if left:
                    c[arm + "_changes_when_both_routed"] += int(
                        left["fields"] != choice(r, "policy", arm)[0]["fields"]
                    )
    return {"counts": dict(c), "unrouted": no_route}


def run():
    gen = Generator(ROOT / "weights")
    with np.load(ROOT / "q65/q65.npz", allow_pickle=False) as f:
        model = dict(f)
    return {
        tag: inspect(tag, gen, model) for tag in ("first", "paired", "live-1", "live-2")
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
