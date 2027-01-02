"""Exploratory post-lock test, separate from the frozen Q60 comparison.

Eight folds per panel. Assign every 16-row dyad to block index modulo eight.
Train on the 1,536 references plus seven eighths of the original panel, without
using background toggles. Two one-factor changes are measured separately:
(1) append twice the role half-difference loss on the additional training rows
and leave the other output columns fixed, or (2) give training originals and
their background toggles half weight each. Neither change alters Q60 scoring.
Only the primary panel has enough constructions for a further two-fold check
training on the other family, again without toggles. No held-out source or
toggle contributes to a fit. Original nine-caption menus throughout.

All labels in the additional training folds are supervision. The evaluation
holds out dyads, not unseen predicates or a new domain. Its intervals are
descriptive block resamples conditional on overlapping fits.
"""

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q55_frames import PAST, PEOPLE
from q55_freeze import digest
from q56v_acquire import verify
from q57_cache import stream
from q60_ablate import _draws, _paired
from q60_acquire import read
from q60_context import inventory
from q60_head import RIDGE, _fit, _training, predict
from q60_panel import ROOT, check
from q60_replica import check as check_replica
from q60_score import counts, frame


def splits(rows, family=False):
    n = len(rows)
    if n not in (256, 512) or (family and n != 512):
        raise ValueError("invalid panel")
    dyads = np.array([r["group"] for r in rows])
    if len(set(dyads)) != n // 16 or not (dyads == np.repeat(dyads[::16], 16)).all():
        raise ValueError("expected one block per dyad")
    f = np.arange(n) // 256 if family else (np.arange(n) // 16) % 8
    for j in range(2 if family else 8):
        train, test = np.flatnonzero(f != j), np.flatnonzero(f == j)
        if set(dyads[train]) & set(dyads[test]):
            raise ValueError("dyad crossed folds")
        yield train, test


def _targets(rows):
    out = np.zeros((len(rows), len(PEOPLE) + len(PAST) + 1))
    for i, row in enumerate(rows):
        g = row["gold"]
        out[i, PEOPLE.index(g["actor"])] = 1
        out[i, PEOPLE.index(g["recipient"])] = -1
        out[i, len(PEOPLE) + tuple(PAST).index(g["verb"])] = 1
        out[i, -1] = 1 if g["negative"] else -1
    return out


def _role_loss(state, all_x, domain, targets):
    """Add matched differences only for the new supervised event blocks."""
    if len(domain) % 16 or not len(domain):
        raise ValueError("incomplete event blocks")
    roles = targets[:, : len(PEOPLE)]
    y = roles[-len(domain) :]
    a = np.flatnonzero((np.arange(len(domain)) & 4) == 0)
    if not np.array_equal(y[a], -y[a + 4]):
        raise ValueError("role pairing drift")
    d = (domain[a] - domain[a + 4]) / 2
    z = all_x - state["center"]
    lhs = z.T @ z + 2 * (d.T @ d) + RIDGE * np.eye(z.shape[1])
    rhs = z.T @ roles + 2 * (d.T @ y[a])
    coef = state["coef"].copy()
    coef[:, : len(PEOPLE)] = np.linalg.solve(lhs, rhs)
    return dict(state, coef=coef)


def _background_loss(state, reference, domain, alternate, targets):
    """Keep the total additional weight fixed while varying the background."""
    if domain.shape != alternate.shape or len(targets) != len(reference) + len(domain):
        raise ValueError("background alignment")
    x = np.vstack([reference, domain, alternate])
    labels = np.vstack([targets, targets[len(reference) :]])
    weight = np.repeat((1.0, 0.5), (len(reference), 2 * len(domain)))
    center = np.average(x, axis=0, weights=weight)
    z = x - center
    w = z.T * weight
    coef = np.linalg.solve(w @ z + RIDGE * np.eye(z.shape[1]), w @ labels)
    return dict(state, center=center, coef=coef)


def models(reference, base, train_rows, train_x, train_background):
    """Model construction receives the current training fold only."""
    history, x = reference
    labels = history + train_rows
    vectors = np.vstack([x, train_x])
    joint = _fit(labels, vectors, base)
    if train_background is None:
        return {"other_family": joint}
    y = _targets(labels)
    return {
        "added": joint,
        "matched_roles": _role_loss(joint, vectors, train_x, y),
        "balanced_background": _background_loss(joint, x, train_x, train_background, y),
    }


def summarize(rows, choices):
    flags = {}
    draws = _draws(len(rows))
    result = {}
    for tag, texts in choices.items():
        if len(texts) != len(rows) or any(t is None for t in texts):
            raise ValueError("out-of-fold coverage")
        pred = list(map(frame, texts))
        flags[tag] = {}
        for key, fields in (
            ("direction", ("actor", "recipient")),
            ("fact", tuple(rows[0]["gold"])),
            ("verb", ("verb",)),
            ("polarity", ("negative",)),
        ):
            flags[tag][key] = np.array(
                [
                    f is not None and all(f[k] == r["gold"][k] for k in fields)
                    for r, f in zip(rows, pred, strict=True)
                ]
            )
        result[tag] = {name: counts(hits) for name, hits in flags[tag].items()}
    changes = {}
    pairs = [
        ("added", "q56"),
        ("added", "joint60"),
        ("matched_roles", "added"),
        ("balanced_background", "added"),
    ]
    if "other_family" in choices:
        pairs.extend([("added", "other_family"), ("other_family", "joint60")])
    for a, b in pairs:
        changes[a + "__" + b] = {
            key: _paired(hits, flags[b][key], draws) for key, hits in flags[a].items()
        }
    return {
        "arms": result,
        "paired": changes,
        "choice_sha256": {tag: digest("\n".join(out)) for tag, out in choices.items()},
    }


def report(folders, weights, folder):
    rows = load(folder / "panel.json")
    n = len(rows)
    (check if n == 512 else check_replica)(rows)
    root = ROOT if n == 512 else ROOT / "replica"
    lock = load(folder / "return-lock.json")
    for name in ("selected", "menu", "model", "lists"):
        if sha(folder / (name + ".json")) != lock[name]:
            raise ValueError("unsealed " + name)
    mapping, texts, metadata = inventory(folder)
    src, groups, bank, receipts = read(folder)
    toggles, background = stream(folder, "background")
    if (
        load(root / "background-lock.json") != metadata
        or texts != list(toggles)
        or set(mapping) != set(src)
        or bank.keys() & toggles.keys()
        or receipts != lock["batches"]
    ):
        raise ValueError("input drift")
    baseline = verify(weights)
    reference = _training(folders)
    if {r["group"] for r in reference[0]} & {r["group"] for r in rows}:
        raise ValueError("historical dyad seen")
    frozen = load(folder / "selected.json")
    inputs = [r["text"] for r in rows]
    ids = list(map(digest, inputs))
    if frozen.keys() != set(ids):
        raise ValueError("unsealed row")
    x = unit(np.stack([src[t] for t in inputs]))
    predictions = {tag: [frozen[i][tag] for i in ids] for tag in ("q56", "joint60")}
    for family in [False, True] if n == 512 else [False]:
        for train, test in splits(rows, family):
            alt = (
                None
                if family
                else unit(np.stack([toggles[mapping[inputs[i]]] for i in train]))
            )
            readers = models(
                reference, baseline, [rows[i] for i in train], x[train], alt
            )
            for i in test:
                proposal = groups[ids[i]]
                opts = proposal["options"]
                vectors = np.stack([bank[o["text"]] for o in opts])
                for tag, model in readers.items():
                    chosen = predictions.setdefault(tag, [None] * n)
                    if chosen[i] is not None:
                        raise ValueError("duplicate out-of-fold prediction")
                    j = predict(model, src[inputs[i]], proposal, vectors)
                    chosen[i] = opts[j]["text"]
    return {
        "rows": n,
        "folds": 8,
        "added_per_training_fold": 7 * n // 8,
        "history": len(reference[0]),
        "other_family_training_rows": 256 if n == 512 else None,
        "background_batches": background,
        **summarize(rows, predictions),
    }
