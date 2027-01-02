"""Independent numerical check of Q60's sealed reader outputs.

Rebuild reference targets as disjoint indicator matrices. Fit one inverse in
observation space, predict from the kernel without reusing the primal weights,
then minimize squared chord distances. Read the stored head only for comparison.
No evaluation labels, test grammar metadata or opposite observations are inputs.
"""

from pathlib import Path

import numpy as np
from q53_data import load, sha
from q55_frames import PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import parse
from q57_cache import stream
from q60_acquire import expand, read

RECORDS = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
HISTORY = ("turn", "turn/relative", "q59", "q59/full")
PREDICATES = tuple(PAST)


def normalize(x):
    x = np.asarray(x, dtype=np.float64)
    if x.ndim not in (1, 2) or x.shape[-1] != 1024 or not np.isfinite(x).all():
        raise ValueError("invalid CLS values")
    lengths = np.sqrt(np.sum(x * x, axis=-1, keepdims=True))
    if np.min(lengths) < 1e-8:
        raise ValueError("missing CLS direction")
    return x / lengths


def indicator(records, key, values):
    matrix = np.array(
        [[int(r[key] == v) for v in values] for r in records], dtype=float
    )
    if not (matrix.sum(axis=1) == 1).all():
        raise ValueError("invalid training category")
    return matrix


def dual(x, records, test):
    """Ridge in the n-dimensional observation space on disjoint indicators."""
    labels = np.concatenate(
        [
            indicator(records, "actor", PEOPLE),
            indicator(records, "recipient", PEOPLE),
            indicator(records, "verb", PREDICATES),
            indicator(records, "negative", (False, True)),
        ],
        axis=1,
    )
    if len(labels) != len(x):
        raise ValueError("label count")
    center = x.mean(axis=0)
    z = x - center
    alpha = np.linalg.solve(z @ z.T + 0.01 * np.eye(len(x)), labels)
    i = len(PEOPLE)
    coeff = np.column_stack(
        (
            alpha[:, :i] - alpha[:, i : 2 * i],
            alpha[:, 2 * i : -2],
            alpha[:, -1] - alpha[:, -2],
        )
    )
    return center, z.T @ coeff, ((test - center) @ z.T) @ coeff


def compare_model(folders, weights, folder, test):
    lock = load(folder / "model.json")
    archive = folder / "q60.npz"
    original = weights / "direction.npz"
    if (
        sha(archive) != lock["model"]
        or sha(original) != lock["q56"]
        or sha(original) != load(RECORDS / "q56/fit.json")["direction"]
    ):
        raise ValueError("model receipt mismatch")
    raw, labels = [], []
    for f, name, pinned in zip(folders, HISTORY, lock["training"], strict=True):
        source, meta = stream(f, "source")
        if (
            not (pinned == sha(f / "panel.json") == sha(RECORDS / name / "panel.json"))
            or meta != load(RECORDS / name / "lists.json")["source"]
        ):
            raise ValueError("training panel receipt mismatch")
        mapping = {r["text"]: r["gold"] for r in load(f / "panel.json")}
        if mapping.keys() != source.keys():
            raise ValueError("missing reference")
        # Intentionally reorder each panel relative to the production fit.
        raw.extend(source.values())
        labels.extend(mapping[t] for t in source)
    if len(raw) != 1536:
        raise ValueError("incomplete development archive")
    mean, coef, pred = dual(normalize(raw), labels, test)
    with (
        np.load(original, allow_pickle=False) as h,
        np.load(archive, allow_pickle=False) as saved,
    ):
        if tuple(h["people"]) != PEOPLE:
            raise ValueError("participant labels")
        frozen = {k: h[k] for k in ("axes", "mean", "voice", "offset")}
        if any(not np.array_equal(t, saved[k]) for k, t in frozen.items()):
            raise ValueError("Q56 checkpoint mismatch")
        ref = (test - saved["center"]) @ saved["coef"]
        errors = {
            f"max_{key}_error": float(np.max(np.abs(a - b)))
            for key, a, b in (
                ("center", mean, saved["center"]),
                ("coefficient", coef, saved["coef"]),
                ("scores", pred, ref),
            )
        }
    if not np.isfinite(list(errors.values())).all() or max(errors.values()) > 1e-10:
        raise ValueError("primal and dual disagreement")
    return frozen, pred, errors


def indices(x, vectors, group, q56, pred):
    """Squared-distance version of Q56 and lexicographic Q60 decisions."""
    items = group["options"]
    if len(vectors) != len(items):
        raise ValueError("candidate alignment")
    chord = np.sum((normalize(vectors) - x) ** 2, axis=1)
    nearest = int(chord.argmin())
    if group["route"] != "event" or chord[nearest] <= 0.001:
        return nearest, nearest
    frames = [parse(o["text"]) for o in items]
    if len(items) not in (9, 13) or any(
        f is None or f != o["frame"] for f, o in zip(frames, items, strict=True)
    ):
        raise ValueError("malformed event")
    a, b = (frames[0][k] for k in ("actor", "recipient"))
    z = x - q56["mean"]
    voice = float(q56["voice"] @ z + q56["offset"])
    axis = q56["axes"][0] + voice * q56["axes"][1]

    def loss(i):
        frame = frames[i]
        diff = (
            axis[:, PEOPLE.index(frame["actor"])]
            - axis[:, PEOPLE.index(frame["recipient"])]
        )
        return float(chord[i] - 0.05 * (z @ diff))

    penalties = [loss(i) for i in range(len(items))]
    base = int(np.argmin(penalties))
    sides = {
        actor: [i for i, f in enumerate(frames) if f["actor"] == actor]
        for actor in (a, b)
    }

    def strength(actor):
        return pred[PEOPLE.index(actor)] - 5 * min(penalties[i] for i in sides[actor])

    if abs(strength(a) - strength(b)) <= 1e-12:
        return base, base
    actor = max(sides, key=strength)
    proto = {frames[i]["verb"]: chord[i] for i in (0, 6)}

    def cost(i):
        f = frames[i]
        verb = f["verb"]
        signal = pred[len(PEOPLE) + PREDICATES.index(verb)]
        if f["negative"]:
            signal += pred[-1]
        return 25 * proto[verb] - signal, chord[i], i

    return base, min(sides[actor], key=cost)


def audit(folders, weights, folder):
    """Raise on any mismatch. Return a numerical report for the sealed run."""
    src, groups, bank, _ = read(folder)
    selected = load(folder / "selected.json")
    if not src or selected.keys() != groups.keys():
        raise ValueError("missing sealed choices")
    keys = [digest(t) for t in src]
    x = normalize(list(src.values()))
    frozen, pred, errors = compare_model(folders, weights, folder, x)
    counts = {k: 0 for k in ("q56", "joint60", "q56x", "joint60x")}
    for i, k in enumerate(keys):
        for suffix, g in (("", groups[k]), ("x", expand(groups[k]))):
            captions = [o["text"] for o in g["options"]]
            picks = indices(x[i], [bank[s] for s in captions], g, frozen, pred[i])
            for tag, j in zip(("q56", "joint60"), picks, strict=True):
                name = tag + suffix
                if selected[k].get(name) != captions[j]:
                    raise ValueError(f"selection mismatch {k} {name}")
                counts[name] += 1
    return {"training": 1536, "queries": len(src), "checked": counts, **errors}
