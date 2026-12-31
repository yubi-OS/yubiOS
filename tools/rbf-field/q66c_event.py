"""Q66c number binding. Generate the event first and leave the field reader frozen."""

import argparse
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_frames import VALUES
from q55_freeze import digest
from q55b_generate import Generator, parse
from q63_predicate import AllVerbs
from q66_switch import matrix
from q66_switch_run import head, probabilities
from q66b_vectors import training
from q66c_keys import replace, sealed
from q66c_scenarios import TRIAL, train
from q66c_switch import COST, previous_rows

RIDGE = 0.03
START = sum(map(len, VALUES[:3]))


def regression(x, y):
    center = x.mean(0)
    design = x - center
    target = y - y.mean(0)
    slope = np.linalg.solve(design.T @ design + RIDGE * np.eye(1024), design.T @ target)
    return np.vstack([slope, y.mean(0) - center @ slope])


def predict(x, beta):
    return x @ beta[:-1] + beta[-1]


def original(x, gen):
    w = gen.revised
    return ((x - w["mean"]) @ w["weights"] + w["offset"])[:, START : START + 10]


def comparison(a, b):
    """Native and event totals, plus evidence each number is incidental."""
    event, other = np.split(b, 2, axis=1)
    ix = np.arange(len(a))
    left = a.argmax(1)
    right = event.argmax(1)
    columns = []
    for values in (a, event, other):
        top = values.max(1)
        l = values[ix, left]
        r = values[ix, right]
        columns.extend(
            [top, top - np.partition(values, -2, axis=1)[:, -2], l, r, r - l]
        )
    return left, right, np.column_stack(columns)


def fit(work, weights, prior, primary):
    learn = train()
    if [r["text"] for r in learn] != load(work / "learn.json"):
        raise ValueError("training order")
    sealed(prior, "train")
    dates = training()
    if [r["text"] for r in dates] != load(prior / "train.json"):
        raise ValueError("dated order")
    archive, ref = previous_rows(primary)
    x = unit(
        np.vstack(
            (
                matrix(work / "learn.f32", len(learn)),
                matrix(prior / "train.f32", len(dates)),
                archive,
            )
        )
    )
    facts = [r["fact"] for r in learn + dates] + ref
    counts = np.array([r["count"] - 2 for r in facts])
    nuisance = np.array(
        [r["distractor"] for r in learn] + [r["day"] for r in dates] + [0] * len(ref)
    )
    # An absent or out-of-range nuisance has zero target in all ten columns.
    y = np.column_stack([np.eye(10)[counts], nuisance[:, None] == np.arange(2, 12)])
    folds = np.array(
        [
            int(digest(" ".join(sorted((r["actor"], r["recipient"]))))[:8], 16) % 5
            for r in facts
        ]
    )
    oof = np.empty_like(y)
    for fold in range(5):
        hold = folds == fold
        oof[hold] = predict(x[hold], regression(x[~hold], y[~hold]))
    gen = Generator(weights)
    a, b, z = comparison(original(x, gen), oof)
    router = gen.router
    routes = ((x - router["mean"]) @ router["weights"] + router["offset"]).argmax(
        1
    ) == 0
    keep = routes & (a != b)
    labels = (counts == b).astype(int) + 2 * (counts == a).astype(int)
    fitted = head(z[keep], labels[keep])
    np.savez_compressed(work / "event.npz", beta=regression(x, y))
    meta = {
        "ridge": RIDGE,
        "cost": COST,
        "observations": len(x),
        "eligible": int(routes.sum()),
        "classes": np.bincount(labels[keep], minlength=3).tolist(),
        "gate": fitted,
        "roles": sha(weights / "roles.npz"),
        "router": sha(weights / "event.npz"),
        "parameters": sha(work / "event.npz"),
        "learn": sha(work / "learn.f32"),
        "dated": sha(prior / "train.f32"),
        "primary": sha(primary / "panel.json"),
    }
    save(work / "event-fit.json", meta)
    print(meta["observations"], meta["eligible"], meta["classes"], meta["parameters"])


class Event:
    """Pre-purchase switch. No text, second query, candidate vector or evaluation label."""

    def __init__(self, weights, folder=TRIAL):
        self.meta = load(folder / "event-fit.json")
        if (
            self.meta["cost"] != COST
            or self.meta["ridge"] != RIDGE
            or self.meta["parameters"] != sha(folder / "event.npz")
            or self.meta["roles"] != sha(weights / "roles.npz")
            or self.meta["router"] != sha(weights / "event.npz")
        ):
            raise ValueError("wrong checkpoint")
        self.base = Generator(weights)
        self.wide = AllVerbs(self.base)
        with np.load(folder / "event.npz", allow_pickle=False) as saved:
            self.beta = saved["beta"]
        if self.beta.shape != (1025, 20) or not np.isfinite(self.beta).all():
            raise ValueError("invalid number heads")

    def details(self, row):
        x = unit(row)
        if len(x) != 1:
            raise ValueError("one observation required")
        scores = predict(x, self.beta)
        a, b, z = comparison(original(x, self.base), scores)
        old, alt = int(a[0]) + 2, int(b[0]) + 2
        p = probabilities(self.meta["gate"], z)[0].tolist() if old != alt else None
        change = p is not None and p[1] > COST * p[2]
        return {
            "original": old,
            "event": alt,
            "count": alt if change else old,
            "p": p,
            "ranking": (np.argsort(-scores[0, :10], kind="stable") + 2).tolist(),
        }

    def read(self, row):
        return self.details(row)["count"]

    def propose(self, row):
        raw = self.wide.propose(row)
        if raw["route"] != "event":
            return raw
        items = raw["options"]
        texts = replace([o["text"] for o in items], self.read(row))
        return {
            **raw,
            "options": [
                {**o, "text": t, "frame": parse(t)}
                for o, t in zip(items, texts, strict=True)
            ],
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "weights", "prior", "primary"):
        parser.add_argument(name, type=Path)
    fit(**vars(parser.parse_args()))
