"""Paired Q13/Q39/Q40 seed replay and arm-blind secondary proposition checks."""

import argparse, hashlib, importlib, json, re
from pathlib import Path
from collections import Counter
import numpy as np
import torch
from scipy.stats import t
from integration_data import get, save, c
from grounded import Grounded, expand
from decoder import experiment

SEEDS = [34210, 34211, 34212]
ARMS = ["A", "C", "D", "E"]
f1 = importlib.import_module("decoder-ablation").token_f1


def train(dest, seed):
    dest.mkdir(exist_ok=True, parents=True)
    rows, x, ref, held = c.bank()
    c.SEED = seed
    torch.set_num_threads(1)
    for arm in ["D", "C", "A"]:
        print(seed, arm, flush=True)
        if seed == SEEDS[0]:
            continue
        resume = dest / (arm + ".state")
        if arm == "A":
            outputs = experiment(
                x,
                rows,
                checkpoint=None,
                seed=seed,
                resume=resume,
                all_direct=True,
                token_limit=256,
                coordinates="ambient",
            )
            (dest / "A.json").write_text(json.dumps([r["text"] for r in outputs]))
        else:
            c.fit(dest, arm, resume=resume)
    root = c.ARCHIVE if seed == SEEDS[0] else dest
    scores = {}
    answers = {}
    cards = get("grounded/cards.json")
    for k in ARMS:
        if seed == SEEDS[0]:
            text = get("conditioning/" + k + ".json")["direct"]["field"]
        elif k == "A":
            text = json.loads((dest / "A.json").read_text())
        else:
            reader = c.Reader(root, k)
            text = sum(
                (reader(x[held[j : j + 32]]) for j in range(0, len(held), 32)), []
            )
        answers[k] = text
        scores[k] = dict(
            f1=np.mean(
                [f1(rows[i]["text"], s) for i, s in zip(held, text, strict=True)]
            )
        )
        if k in ["D", "E"]:
            g = Grounded(k)
            g.reader = c.Reader(root, k)
            correct = ties = 0
            for card in cards:
                idx = next(i for i in held if rows[i]["term"] == card["term"])
                lines = expand(card["concepts"], card["templates"])
                left, right = g.scores(x[[idx]], lines, card["concepts"])[0]
                same = abs(left - right) <= 1e-7
                ties += int(same)
                correct += int(not same and int(right > left) == card["verified"])
            scores[k].update(cardCorrect=correct, ties=ties)
    (dest / "result.json").write_text(json.dumps(dict(scores=scores, answers=answers)))


def interval(differences):
    a = np.array(differences)
    h = t.ppf(0.975, len(a) - 1) * a.std(ddof=1) / np.sqrt(len(a))
    return [a.mean(), a.mean() - h, a.mean() + h]


def summary(dest):
    scores = [
        json.loads((dest / str(seed) / "result.json").read_text())["scores"]
        for seed in SEEDS
    ]
    result = {"seeds": SEEDS, "scores": scores, "paired": {}}
    for key, a, b in [
        ("f1", "E", "A"),
        ("f1", "E", "D"),
        ("f1", "C", "A"),
        ("cardCorrect", "E", "D"),
    ]:
        result["paired"][key + a + b] = interval(
            [z[a][key] - z[b][key] for z in scores]
        )
    save("seeds.json", result)


def tokens(x):
    return re.findall("[a-z0-9]+", x.lower())


def blind():
    rows = get("conditioning/D.json")["terms"]
    cards = get("grounded/cards.json")
    tasks = {}
    keys = {}
    for arm in "ABCDE":
        sentences = get("conditioning/" + arm + ".json")["direct"]["field"]
        for card in cards:
            line = sentences[rows.index(card["term"])]
            choices = expand(card["concepts"], card["templates"])
            k = hashlib.sha256((line + json.dumps(choices)).encode()).hexdigest()
            tasks[k] = [line, choices]
            keys.setdefault(k, []).append((arm, card))
    return tasks, keys


def grade(lm, tokenizer, tasks):
    result = {}
    for k in sorted(tasks):
        line, choices = tasks[k]
        prompts = [
            f"Premise: {line} Hypothesis: {hyp} Is this entailed by the premise? Answer yes or no."
            for hyp in choices
        ]
        batch = tokenizer(
            prompts, padding=True, return_tensors="pt", truncation=True, max_length=384
        )
        with torch.no_grad():
            logits = lm(
                **batch, decoder_input_ids=torch.zeros(2, 1, dtype=torch.long)
            ).logits[:, 0]
        ids = [tokenizer.encode(s, add_special_tokens=False)[0] for s in ["no", "yes"]]
        result[k] = logits[:, ids].argmax(1).tolist()
    return result


def audit(path):
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

    torch.set_num_threads(1)
    tasks, keys = blind()
    lm = AutoModelForSeq2SeqLM.from_pretrained(path, local_files_only=True)
    marks = grade(lm, AutoTokenizer.from_pretrained(path, local_files_only=True), tasks)
    result = {k: Counter() for k in "ABCDE"}
    for key, entries in keys.items():
        for arm, card in entries:
            line, choices = tasks[key]
            y = card["verified"]
            flags = marks[key]
            norm = " " + " ".join(tokens(line)) + " "
            contains = lambda t: " " + " ".join(tokens(t)) + " " in norm
            result[arm].update(
                dict(
                    allSlots=int(all(map(contains, card["concepts"]))),
                    exactClause=int(contains(choices[y])),
                    blindOnlyTrue=int(flags[y] and not flags[1 - y]),
                    blindBoth=int(all(flags)),
                    blindWrongOnly=int(flags[1 - y] and not flags[y]),
                )
            )
    save("blind.json", dict(n=len(marks), ratings=marks, counts=result))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["seeds", "blind"])
    p.add_argument("path", type=Path)
    args = p.parse_args()
    if args.cmd == "blind":
        audit(args.path)
    else:
        for seed in SEEDS:
            stage = args.path / str(seed)
            if not (stage / "result.json").exists():
                train(stage, seed)
        summary(args.path)
