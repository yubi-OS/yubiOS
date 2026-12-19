"""Score signed side evidence on one query at a time, before and after text."""
import argparse
from itertools import product
import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from decoder import lift
from reciprocal import CHECKPOINT, DATA, direction, load_bank, save

GAMMA = 10.0
TIE = 1e-12


def side_scores(queries, b_refs, a_refs):
    def log_mass(refs):
        squared_chord = np.maximum(0.0, 2.0 - 2.0 * queries @ refs.T)
        return np.logaddexp.reduce(-GAMMA * squared_chord, axis=1) - np.log(len(refs))
    return (log_mass(b_refs) - log_mass(a_refs)) / np.log(2.0)


def signs(values):
    return np.where(np.abs(values) <= TIE, 0, np.sign(values)).astype(int)


def evaluate(refs, queries, cases, texts):
    # Establish the anchor orientation from reference labels only.
    indices = {(case["a"], case["b"]): i for i, case in enumerate(cases)}
    expected_order = {(1,1), *((1,k) for k in (8,12,24)), *((k,1) for k in (8,12,24))}
    if len(cases) != 7 or set(indices) != expected_order:
        raise ValueError("Q16 requires both directions at each strength and the equality control")
    plus = np.array([indices[1,k] for k in (8,12,24)])
    minus = np.array([indices[k,1] for k in (8,12,24)])
    scores = side_scores(queries, refs[plus], refs[minus])
    predicted = signs(scores)
    truth = np.sign([c["b"] - c["a"] for c in cases]).astype(int)
    correct = (predicted == truth) & (truth != 0)
    swaps = correct[plus] & correct[minus]
    null = []
    for mask in product((False, True), repeat=3):
        b = np.where(mask, minus, plus)
        a = np.where(mask, plus, minus)
        guesses = signs(side_scores(queries, refs[b], refs[a]))
        null.append(int(np.sum((guesses == truth) & (truth != 0))))
    records = [dict(a=c["a"], b=c["b"], expected=int(t), score_log2=float(s),
                    prediction={1:"B",-1:"A",0:"abstain"}[int(g)], text=text)
               for c,t,s,g,text in zip(cases, truth, scores, predicted, texts, strict=True)]
    return dict(rows=records, correct_sides=int(correct.sum()), complete_swaps=int(swaps.sum()),
                correct_strengths=[k for k,ok in zip((8,12,24), swaps) if ok],
                equality_score=float(scores[indices[1,1]]),
                identical_swap_texts=[k for k in (8,12,24) if texts[indices[1,k]] == texts[indices[k,1]]],
                reference_swap_null=null, exact_tail=sum(v>=correct.sum() for v in null)/len(null))


def measure(root, checkpoint, historical):
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != CHECKPOINT:
        raise ValueError("expected frozen Q15 reference frame")
    ck = torch.load(checkpoint, weights_only=True, map_location="cpu")
    cases = json.loads((DATA / "input.json").read_text())
    source = load_bank(root, "source", [r[k] for k in ("reference","probe") for r in cases])
    n = len(cases)
    stages = {"probe": (source[n:], [r["probe"] for r in cases])}
    text_outcomes = {}
    digests = {"source": hashlib.sha256((root / "source.f32").read_bytes()).hexdigest()}
    for arm in (["powered"] if historical else ["native","powered"]):
        file = "generations.json" if historical else arm+"-generations.json"
        stem = "returned" if historical else arm+"-returned"
        generated = json.loads((root / file).read_text())
        if [(r["a"],r["b"]) for r in generated] != [(c["a"],c["b"]) for c in cases]:
            raise ValueError("generated pair order changed")
        texts = [r[k] for k in ("direct","profile") for r in generated]
        returned = load_bank(root, stem, texts)
        digests[stem] = hashlib.sha256((root / (stem+".f32")).read_bytes()).hexdigest()
        for j,path in enumerate(("direct","profile")):
            key = arm+"_"+path
            selection = slice(j*n,(j+1)*n)
            stages[key] = returned[selection], texts[selection]
            text_outcomes[key] = [direction(t) for t in texts[selection]]
    charts = {}
    for name in ("native","powered"):
        def chart(x):
            return x if name == "native" else lift(x, ck["pole"].numpy(), ck["power"])
        references = chart(source[:n])
        charts[name] = {stage: evaluate(references, chart(x), cases, texts)
                        for stage,(x,texts) in stages.items()}
    # Use the same three label flips across all returned arms and both readout charts.
    returned_nulls = [result["reference_swap_null"] for arms in charts.values()
                      for stage, result in arms.items() if stage != "probe"]
    max_counts = np.max(returned_nulls, axis=0).tolist()
    selection = dict(max_correct_by_reference_swap=max_counts,
                     tail=sum(k >= max_counts[0] for k in max_counts) / len(max_counts))
    return dict(gamma=GAMMA, tie_tolerance=TIE, source_hashes=digests, best_return_control=selection,
                power=ck["power"], charts=charts, explicit_text=text_outcomes)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkpoint", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--folder", type=Path, default=DATA / "signed")
    p.add_argument("--historical", action="store_true", help="use the Q15 generation and return filenames")
    a = p.parse_args()
    save(a.output, measure(a.folder, a.checkpoint, a.historical))
