"""Pair-held-out refit for count and threshold, conditional on inherited Q65e."""

import argparse
import hashlib
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_frames import PAST
from q55_freeze import digest
from q66_switch import matrix
from q66_switch_run import head
from q66c_event import Event, comparison, original, predict, regression
from q66c_scenarios import train
from q66d_panel import ROOT, TRIAL, dyad, panel


def challenge():
    rows = []
    for r in panel():
        if r["kind"] != "known":
            continue
        f = r["fact"]
        v = f["verb"]
        rival = list(PAST)[(list(PAST).index(v) + 1) % 6]
        a, b = f["actor"], f["recipient"]
        event = f"{a} {'did not ' + v if f['negative'] else PAST[v]} {f['count']} {f['item']} to {b}"
        code = 2 + (f["count"] + 3) % 10
        # Keep a second verb in the proposal and move it as a unit.
        distractor = f"the proposal to {rival} {f['item']} was withdrawn"
        if len(rows) % 4 < 2:
            text = f"Under docket {code}, {event}. {distractor.capitalize()}."
        else:
            text = f"{distractor.capitalize()}. The clerk recorded that {event}."
        rows.append(dict(r, report=text))
    # Dissimilar people and actions. Their literal absence from the alphabet
    # is fixed, independently of any decision of the fitted heads.
    for i, v in enumerate(
        (
            "bequeath",
            "consign",
            "relinquish",
            "donate",
            "supply",
            "distribute",
            "courier",
            "convey",
        )
    ):
        a, b = [
            ["Salma Iven", "Tobias Bale"],
            ["Dev Sen", "Mina Ahn"],
            ["Emil Haas", "Bea Low"],
            ["Lara Ko", "Adrian Nunez"],
            ["Nia Dove", "Lynn Rees"],
            ["Jules Noor", "Rowan Ng"],
            ["Marta Wu", "Erin King"],
            ["Kenji Ito", "Imani Dell"],
        ][i]
        for j in range(4):
            x, y = (a, b) if j < 2 else (b, a)
            neg = bool(j % 2)
            f = {
                "actor": x,
                "recipient": y,
                "item": "maps",
                "verb": v,
                "count": 2 + i,
                "negative": neg,
            }
            text = f"From the signed testimony of the steward, {x} did {'not ' if neg else ''}{v} {i + 2} maps to {y}."
            rows.append(
                {
                    "group": "evaluation",
                    "pair": 120 + i,
                    "kind": "novel",
                    "fact": f,
                    "report": text,
                }
            )
    old = set(load(TRIAL / "reports.json")) | {r["report"] for r in panel()}
    assert len({r["report"] for r in rows} - old) == 288
    return rows


def refit(reader, trial):
    rows = train()
    if (
        load(trial / "learn.json") != [r["text"] for r in rows]
        or sha(trial / "learn.f32") != reader.meta["learn"]
    ):
        raise ValueError("wrong training set")
    facts = [r["fact"] for r in rows]
    folds = np.array([int(digest(" ".join(dyad(f)))[:8], 16) % 5 for f in facts])
    x = unit(matrix(trial / "learn.f32", len(rows)))
    count = np.array([f["count"] - 2 for f in facts])
    other = np.array([r["distractor"] - 2 for r in rows])
    target = np.hstack([np.eye(10)[count], np.eye(10)[other]])
    oof = np.empty_like(target)
    for i in range(5):
        test = folds == i
        oof[test] = predict(x[test], regression(x[~test], target[~test]))
    a, b, z = comparison(original(x, reader.base), oof)
    r = reader.base.router
    valid = (((x - r["mean"]) @ r["weights"] + r["offset"]).argmax(1) == 0) & (a != b)
    labels = (count == b).astype(int) + 2 * (count == a).astype(int)
    reader.meta = dict(reader.meta, gate=head(z[valid], labels[valid]))
    reader.beta = regression(x, target)
    return {
        "learn": reader.meta["learn"],
        "fit": len(rows),
        "eligible": int(valid.sum()),
        "beta": hashlib.sha256(reader.beta.astype("<f8").tobytes()).hexdigest(),
        "gate": reader.meta["gate"],
        "classes": np.bincount(labels[valid]).tolist(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("weights", type=Path)
    args = parser.parse_args()
    data = challenge()
    save(ROOT / "transfer-panel.json", data)
    save(args.work / "queries.json", [r["report"] for r in data])
    fit = refit(Event(args.weights), args.work.parent / "trial")
    save(ROOT / "transfer-fit.json", fit)
    print(fit["fit"], fit["eligible"], fit["classes"])
