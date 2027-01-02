"""Generate Q40 records separately from scoring or BGE return lookup."""

import csv
import hashlib
import importlib
import json
from pathlib import Path
import sys

import numpy as np
import torch

import condition as c
import reciprocal as ratio
from grounded import DATA, Grounded, expand, fingerprint, comparisons

workbook = importlib.import_module("ratio-calibration")


def read(p):
    return json.loads(p.read_text())


def panel():
    cards = read(DATA / "cards.json")
    with (c.ROOT / "ratios-review/fact-rubric.tsv").open() as f:
        assert [z["term"] for z in cards] == [
            z["term"] for z in csv.DictReader(f, delimiter="\t")
        ]
    rows, raw, _, field = c.bank()
    lookup = {rows[i]["term"]: j for j, i in enumerate(field)}
    ix = [lookup[z["term"]] for z in cards]
    for i, z in zip(field[ix], cards, strict=True):
        assert (
            hashlib.sha256(rows[i]["text"].encode()).hexdigest() == z["source_sha256"]
        )
    return cards, ix, raw[field[ix]]


def banks():
    cases = read(ratio.DATA / "input.json")
    prompts = [r[k] for k in ("reference", "probe") for r in cases]
    return cases, {
        key: ratio.load_bank(folder, "source", prompts)
        for key, folder in (("q15", ratio.DATA), ("q16", ratio.DATA / "signed"))
    }


def example():
    cases, x = banks()
    v = x["q16"][7]
    return dict(
        vector=v.tolist(),
        evidence=dict(
            source="Q16 probe 1",
            vector_sha256=fingerprint(v),
            a=cases[0]["a"],
            b=cases[0]["b"],
        ),
    )


def contrast(g, vectors, index, concepts, templates):
    # No term ID, verified index or return bank enters the score.
    lines = expand(concepts, templates)
    s = g.scores(vectors, lines, concepts)
    centered = (s - s.mean(0)) * len(s) / (len(s) - 1)
    shifted = (index + 1) % len(s)
    known, missing = g.memory(concepts)
    return dict(
        raw=s[index].tolist(),
        centered=centered[index].tolist(),
        shifted=centered[shifted].tolist(),
        memory=known,
        unseen=missing,
        soft=g.reader([vectors[index]], verified=known)[0],
    )


def measurement(g, v, src, a, b):
    record = dict(source=src, vector_sha256=fingerprint(v), a=str(a), b=str(b))
    return g.respond(v, record)["text"]


def generate(arm):
    g = Grounded(arm)
    cards, ix, vectors = panel()
    old = read(c.ARCHIVE / (arm + ".json"))
    assert [old["terms"][i] for i in ix] == [r["term"] for r in cards]
    baseline = old["direct"]
    assert g.reader(vectors) == [baseline["field"][i] for i in ix]
    audit = []
    for j, z in enumerate(cards):
        record = contrast(g, vectors, j, z["concepts"], z["templates"])
        bound = dict(
            source=z["source_sha256"],
            vector_sha256=fingerprint(vectors[j]),
            concepts=z["concepts"],
            templates=z["templates"],
        )
        assert g.respond(vectors[j], bound)["status"] == "abstain"

        def licensed(k):
            return g.respond(vectors[j], dict(bound, verified=k))["text"]

        audit.append(
            dict(
                term=z["term"],
                **record,
                licensed=licensed(z["verified"]),
                flipped=licensed(1 - z["verified"]),
            )
        )
    cases, banks_by_key = banks()
    probes = {}
    for name, bank in banks_by_key.items():
        assert g.reader(bank[7:]) == baseline[name]
        out = []
        for v, r in zip(bank[7:], cases, strict=True):
            a, b = r["a"], r["b"]
            lo, hi = sorted([a, b])
            concepts = list(map(str, [lo, hi]))
            memory, _ = g.memory(concepts)
            # Two possible assignments for unequal amounts. Equality is already determined.
            lines = [comparisons(lo, hi)[0], comparisons(hi, lo)[0]]
            scores = g.scores([v], lines, concepts)[0]
            guess = (
                lines[int(scores.argmax())]
                if lo == hi or abs(scores[0] - scores[1]) > 1e-7
                else ""
            )
            out.append(
                dict(
                    soft=g.reader([v], verified=memory)[0],
                    unordered=guess,
                    scores=scores.tolist(),
                    ordered=measurement(g, v, name, a, b),
                    reversed=measurement(g, v, name, b, a),
                )
            )
        probes[name] = out
    # Workbook rows have no language embeddings. Hold the vector fixed for serialization.
    fixed = banks_by_key["q16"][-1]
    book = workbook.inspect(c.ROOT.parents[1] / "ratios-of-ratios.xlsx")[0]
    rows = [
        dict(sheet=s, row=i, text=measurement(g, fixed, f"{s}!{i}", a, b))
        for s, i, a, b in book
    ]
    return dict(arm=arm, audit=audit, probes=probes, workbook=rows)


def prompts(records):
    return list(
        dict.fromkeys(
            row["ordered"]
            for run in records
            for bank in run["probes"].values()
            for row in bank
        )
    )


def choices():
    return [s for z in panel()[0] for s in expand(z["concepts"], z["templates"])]


if __name__ == "__main__":
    torch.set_num_threads(1)
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    ratio.save(dest / "example.json", example())
    runs = [generate(a) for a in "DE"]
    for run in runs:
        ratio.save(dest / (run["arm"] + ".json"), run)
    for name, strings in (("choices", choices()), ("returns", prompts(runs))):
        ratio.save(dest / (name + ".txt"), strings)
