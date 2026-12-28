"""Q60 reference ridge and frozen Q56 selector fusion.

Inference uses one source embedding and the supplied menu only. The probe
never sees an opposite report, source text, query label or grammar metadata.
Run with four historical batch folders followed by the Q56 weights directory
to audit the development comparisons. These are tuning data.
"""

import itertools
import json
import sys
from pathlib import Path

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q55_frames import PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import parse
from q56_select import ANCHOR, WEIGHT
from q56v_acquire import verify
from q57_cache import stream

D = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
PANELS = ("turn", "turn/relative", "q59", "q59/full")
VERBS = tuple(PAST)
RIDGE = 0.01
ROLE_GAIN = 10.0
VERB_GAIN = 50.0


def _training(folders):
    rows, vectors = [], []
    for path, name in zip(folders, PANELS, strict=True):
        folder = Path(path)
        for file in ("panel.json", "lists.json"):
            if sha(folder / file) != sha(D / name / file):
                raise ValueError("training receipt drift " + name + "/" + file)
        bank, meta = stream(folder, "source")
        panel = load(folder / "panel.json")
        if meta != load(folder / "lists.json")["source"] or set(bank) != {
            r["text"] for r in panel
        }:
            raise ValueError("training vector drift")
        rows.extend(panel)
        vectors.extend(bank[r["text"]] for r in panel)
    if len(rows) != 1536:
        raise ValueError("unexpected reference size")
    return rows, unit(np.stack(vectors))


def _fit(rows, x, baseline):
    targets = np.zeros((len(rows), len(PEOPLE) + len(VERBS) + 1))
    for i, r in enumerate(rows):
        f = r["gold"]
        targets[i, PEOPLE.index(f["actor"])] = 1
        targets[i, PEOPLE.index(f["recipient"])] = -1
        targets[i, len(PEOPLE) + VERBS.index(f["verb"])] = 1
        targets[i, -1] = 1 if f["negative"] else -1
    center = x.mean(0)
    z = x - center
    coef = np.linalg.solve(z.T @ z + RIDGE * np.eye(z.shape[1]), z.T @ targets)
    return {
        "center": center,
        "coef": coef,
        **{k: getattr(baseline, k) for k in ("mean", "voice", "offset", "axes")},
    }


def fit(folders, weights):
    """Only the four previously locked panels are allowed in the final fit."""
    return _fit(*_training(folders), verify(Path(weights)))


def validate(state):
    shapes = {
        "center": (1024,),
        "coef": (1024, len(PEOPLE) + len(VERBS) + 1),
        "mean": (1024,),
        "voice": (1024,),
        "offset": (),
        "axes": (2, 1024, len(PEOPLE)),
    }
    if set(state) != set(shapes):
        raise ValueError("incomplete Q60 checkpoint")
    for k, shape in shapes.items():
        if np.shape(state[k]) != shape or not np.isfinite(state[k]).all():
            raise ValueError("invalid Q60 checkpoint " + k)


def _menu(proposal):
    opts = proposal["options"]
    frames = [o["frame"] for o in opts]
    if len(frames) not in (9, 13) or any(
        parse(o["text"]) != f or not f for o, f in zip(opts, frames, strict=True)
    ):
        raise ValueError("expected nine or thirteen valid event candidates")
    a = frames[0]
    b = frames[6]
    if (
        b != dict(a, verb=b["verb"])
        or a["verb"] == b["verb"]
        or any(frames[i] != a for i in (1, 2, 3, 4, 8))
        or frames[5] != dict(a, actor=a["recipient"], recipient=a["actor"])
        or frames[7] != dict(a, negative=not a["negative"])
    ):
        raise ValueError("unexpected Q55b layout")
    if len(frames) == 13:
        triples = {(f["actor"], f["verb"], f["negative"]) for f in frames}
        if triples != set(
            itertools.product(
                (a["actor"], a["recipient"]), (a["verb"], b["verb"]), (True, False)
            )
        ) or any(
            {f["actor"], f["recipient"]} != {a["actor"], a["recipient"]}
            or f["count"] != a["count"]
            or f["item"] != a["item"]
            for f in frames
        ):
            raise ValueError("incomplete factorial expansion")
    return frames


def _inputs(row, proposal, vectors):
    x = unit(row)
    keys = unit(vectors)
    if x.shape != (1, 1024) or len(keys) != len(proposal["options"]):
        raise ValueError("one source and one vector per candidate required")
    return x[0], keys @ x[0]


def _scores(state, x, frames, cos):
    # Rebuild Q56 ranks, including the fitted voice interaction.
    a, b = frames[0], frames[6]
    same = np.array([f["actor"] == a["actor"] for f in frames])
    z = x - state["mean"]
    voice = z @ state["voice"] + state["offset"]
    role = z @ state["axes"][0] + voice * (z @ state["axes"][1])
    i, j = PEOPLE.index(a["actor"]), PEOPLE.index(a["recipient"])
    rank = cos + (WEIGHT / 2) * (role[i] - role[j]) * np.where(same, 1.0, -1.0)
    scores = (x - state["center"]) @ state["coef"]
    gap = scores[i] - scores[j] + ROLE_GAIN * (rank[same].max() - rank[~same].max())
    # Matched prototypes 0 and 6 differ only in verb. They are scored
    # identically for both directions so a missing reverse gets no bonus.
    verbs = {
        f["verb"]: scores[len(PEOPLE) + VERBS.index(f["verb"])] + VERB_GAIN * cos[k]
        for k, f in ((0, a), (6, b))
    }
    fields = np.array(
        [
            verbs[f["verb"]] + (0.5 if f["negative"] else -0.5) * scores[-1]
            for f in frames
        ]
    )
    if (
        not np.isfinite(gap)
        or not np.isfinite(rank).all()
        or not np.isfinite(fields).all()
    ):
        raise ValueError("nonfinite Q60 score")
    return float(gap), fields, cos, rank


def margins(state, row, proposal, vectors):
    """Return signed direction for proposal zero, field scores, cosine and Q56 ranks."""
    x, cos = _inputs(row, proposal, vectors)
    return _scores(state, x, _menu(proposal), cos)


def predict(state, row, proposal, vectors, *, expanded=False, mode="joint"):
    """Return an index only. No score authorizes a logical exclusion."""
    if mode not in ("role", "fields", "joint"):
        raise ValueError("invalid Q60 mode")
    x, cos = _inputs(row, proposal, vectors)
    best = int(cos.argmax())
    if proposal["route"] != "event":
        return best
    if len(cos) != (13 if expanded else 9):
        raise ValueError("candidate count")
    frames = _menu(proposal)
    if cos[best] >= ANCHOR:
        return best
    gap, fields, cos, rank = _scores(state, x, frames, cos)
    base = int(rank.argmax())
    if abs(gap) <= 1e-12:
        return base
    actor = frames[base if mode == "fields" else (0 if gap > 0 else 5)]["actor"]
    choices = [i for i, f in enumerate(frames) if f["actor"] == actor]
    if mode == "role":
        return max(choices, key=lambda i: cos[i])
    return max(choices, key=lambda i: (fields[i], cos[i]))


def development(folders, weights):
    """Inspect leave-panel and leave-dyad sensitivity on development references."""
    rows, x = _training(folders)
    baseline = verify(weights)
    inputs = []
    for folder, name in zip(folders, PANELS, strict=True):
        panel = load(folder / "panel.json")
        menu = load(folder / "proposals.json")
        bank, meta = stream(folder, "feedback")
        if (
            sha(folder / "proposals.json") != load(folder / "lists.json")["proposals"]
            or meta != load(D / name / "rank.json")["feedback"]
        ):
            raise ValueError("development input drift")
        for r in panel:
            prop = menu[digest(r["text"])]
            inputs.append((prop, np.stack([bank[o["text"]] for o in prop["options"]])))
    family = np.repeat(np.arange(5), [512, 256, 256, 256, 256])
    pairs = np.array([r["group"] for r in rows])
    # Cohorts contain repeated dyads across panels. Additional holdout
    # folds exclude every training appearance of each test dyad.
    dyad = np.searchsorted(np.unique(pairs), pairs) % 8
    result = {}
    for name, folds in (("panel", family), ("dyad", dyad)):
        tally = {
            mode: np.zeros((5, 4), dtype=int)
            for mode in ("q56", "joint", "role", "fields")
        }
        for fold in np.unique(folds):
            train = folds != fold
            model = _fit(
                [r for i, r in enumerate(rows) if train[i]], x[train], baseline
            )
            for i in np.flatnonzero(~train):
                prop, keys = inputs[i]
                g = rows[i]["gold"]
                for mode, totals in tally.items():
                    pick = (
                        baseline.select(x[i], prop, keys)["index"]
                        if mode == "q56"
                        else predict(model, x[i], prop, keys, mode=mode)
                    )
                    f = prop["options"][pick]["frame"]
                    totals[family[i]] += [
                        f["actor"] == g["actor"] and f["recipient"] == g["recipient"],
                        f == g,
                        f["verb"] == g["verb"],
                        f["negative"] == g["negative"],
                    ]
        result[name] = {
            k: {"total": v.sum(0).tolist(), "groups": v.tolist()}
            for k, v in tally.items()
        }
    return {
        "columns": ["direction", "fact", "verb", "polarity"],
        "groups": [*PANELS[:3], "past perfect", "focused relative"],
        "folds": result,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            development(tuple(map(Path, sys.argv[1:5])), Path(sys.argv[5])), indent=2
        )
    )
