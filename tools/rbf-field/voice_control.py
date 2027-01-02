"""Matched voice/order control for the six surface verbs. No truth in the reader."""

import sys
from pathlib import Path
import re
import numpy as np
from external_readers import records, prepare, bank, r, names, data, Transport
from integration_data import save
from review_bank import record


def new_queries(dest):
    # All six selected surface forms are also past participles.
    queries = []
    for _, a, v, b, _ in records(dest / "ewt"):
        if not v.endswith("ed"):
            raise ValueError("check participle")
        queries.extend(
            [
                f"{a} {v} {b}.",
                f"{b} was {v} by {a}.",
            ]
        )
    markers = sorted({s for q in queries for s in r.probes(q, r.bind(q, names))})
    data.save(dest / "voice.json", queries + markers)
    return queries


def score(dest):
    _, actions, triples = prepare(dest)
    q = new_queries(dest)
    words = data.read(dest / "voice.json")
    table = dict(zip(words, bank(dest, "voice", 1024), strict=True))
    other = dict(
        zip(
            data.read(dest / "external.json"), bank(dest, "external", 1024), strict=True
        )
    )
    A = np.stack([other[t] for t in data.anchors(names)])
    proposals = Transport().infer(q, np.stack([table[t] for t in q]), table, A, names)
    anchor, received = np.split(bank(dest, "independent", 768), 2)
    chosen = (received @ anchor.T).argmax(1)
    predicted = []
    for line, item in zip(q, proposals, strict=True):
        hit = [w for w in actions if re.search(r"\b" + w + r"\b", line)]
        first, second = sorted((s for s in names if s in line), key=line.index)
        t = item["proposals"]["full"]
        if len(hit) != 1:
            raise ValueError("action lexicon")
        vote = [t[0], hit[0], t[2]] if t else None
        prediction = triples[chosen[triples.index(vote)]] if vote else None
        predicted.append((vote, prediction, [first, hit[0], second]))
    gold = records(dest / "ewt")
    counts = {}
    for offset, label in enumerate(["active", "passive"]):
        counts[label] = [
            sum(
                entry[k] == [a, v, b]
                for entry, (_, a, v, b, _) in zip(
                    predicted[offset::2], gold, strict=True
                )
            )
            for k in range(3)
        ]
    save(
        "voice.json",
        dict(
            counts=counts,
            columns=["sender", "receiver", "firstMention"],
            nPerVoice=len(gold),
            receipt=record(dest / "voice.json", True),
            predictions=predicted,
        ),
    )


if __name__ == "__main__":
    {"prepare": new_queries, "score": score}[sys.argv[1]](Path(sys.argv[2]))
