"""Freeze one fitted Q60 mixed reader before any independent validation.

Fit both components on all four historical panels and the two earlier Q60
panels. Only the added panels receive background augmentation. Source arrays
are the archived Q60 recollection, including the changed primary source192.
No evaluation panel, menu, selected caption or evaluation label is an input.
"""

from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import batches
from q56v_acquire import verify
from q57_cache import stream
from q60_adapt import _background_loss, _targets
from q60_context import inventory
from q60_head import PANELS, RIDGE, _training, validate
from q60_matched import balanced
from q60_panel import ROOT
from q60_replay import SOURCES, restore, sources

ADDED = (("primary", ROOT, 512), ("replica", ROOT / "replica", 256))
CODE = ("q60v_fit", "q60_matched", "q60_adapt", "q60_head", "q60_mix", "q56_select")


def _expected(root):
    original = load(root / "lists.json")["source"]
    background = load(root / "context.json")["batches"]
    receipt = load(root / "recollection.json")
    expected = {
        k: v
        for k, v in receipt["batches"].items()
        if k.startswith(("source", "background"))
    }
    if (
        expected.keys() != original.keys() | background.keys()
        or any(expected[k] != v for k, v in background.items())
        or any(expected[k][0] != v[0] for k, v in original.items())
    ):
        raise ValueError("source or background receipt drift")
    return expected


def _manifest(raw):
    """Recheck the inputs on load without refitting the heads."""
    training = {}
    for tag, name in zip(SOURCES, PANELS, strict=True):
        root = ROOT.parent / name
        training[tag] = {
            "panel": sha(root / "panel.json"),
            "batches": load(root / "lists.json")["source"],
        }
    for tag, root, _ in ADDED:
        training[tag] = {
            "panel": sha(root / "panel.json"),
            "batches": _expected(root),
            "background": sha(root / "background-lock.json"),
        }
    for tag, inputs in training.items():
        for key, (_, expected) in inputs["batches"].items():
            if sha(raw / tag / (key + ".f32")) != expected:
                raise ValueError("training array drift " + tag + "/" + key)
    return {
        "recipe": "Q60 balanced background, adapted Q56 direction and Q60 fields",
        "order": [*SOURCES, "primary", "replica"],
        "history": 1536,
        "added": 768,
        "rows_with_views": 3072,
        "weights": {"history": 1, "added": 0.5, "background_edit": 0.5},
        "q56_pair_gain": 2,
        "q56_prior": 0.05,
        "q60_ridge": RIDGE,
        "q56": sha(raw / "weights" / "direction.npz"),
        "code": {k: sha(Path(__file__).with_name(k + ".py")) for k in CODE},
        "inputs": training,
    }


def _added(raw, scratch):
    rows, originals, alternates = [], [], []
    for tag, root, n in ADDED:
        folder = scratch / tag
        mapping, keys, lock = inventory(root)
        if len(keys) != n or lock != load(root / "background-lock.json"):
            raise ValueError("changed background pairs")
        sources(folder, root)
        batches(folder, "background", keys)
        expected = _expected(root)
        for key in expected:
            (folder / (key + ".f32")).symlink_to(raw / tag / (key + ".f32"))
        full, meta = stream(folder, "source")
        edited, other = stream(folder, "background")
        if (
            meta | other != expected
            or full.keys() != mapping.keys()
            or list(edited) != keys
        ):
            raise ValueError("reordered training batch")
        for row in load(folder / "panel.json"):
            text = row["text"]
            rows.append(row)
            originals.append(full[text])
            alternates.append(edited[mapping[text]])
    return rows, unit(np.stack(originals)), unit(np.stack(alternates))


def freeze(raw, dest):
    """Save only the manifest publicly. The two NPZ files remain private."""
    raw, dest = Path(raw).resolve(), Path(dest)
    base = verify(raw / "weights")
    manifest = _manifest(raw)
    with TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        reference = _training(restore(raw, scratch))
        labels, x, alt = _added(raw, scratch)
    history, x0 = reference
    if {r["group"] for r in history} & {r["group"] for r in labels}:
        raise ValueError("historical dyad overlap")
    role = balanced(reference, base, labels, x, alt)
    state = {k: getattr(base, k) for k in ("mean", "voice", "offset", "axes")}
    joint = _background_loss(state, x0, x, alt, _targets(history + labels))
    validate(joint)
    validate(dict(joint, axes=role.axes))
    dest.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(dest / "role.npz", axes=role.axes)
    np.savez_compressed(dest / "joint.npz", **joint)
    manifest["models"] = _models(dest)
    save(dest / "fit.json", manifest)
    return manifest


def _models(dest):
    return {k: sha(dest / k) for k in ("role.npz", "joint.npz")}


def readers(raw, dest):
    """Load original Q56, adapted Q56 and Q60 without a new fit."""
    raw, dest = Path(raw), Path(dest)
    base = verify(raw / "weights")
    if load(dest / "fit.json") != {**_manifest(raw), "models": _models(dest)}:
        raise ValueError("changed fit or inputs")
    role = copy(base)
    with np.load(dest / "role.npz", allow_pickle=False) as f:
        if f.files != ["axes"]:
            raise ValueError("unexpected role parameters")
        role.axes = f["axes"]
    with np.load(dest / "joint.npz", allow_pickle=False) as f:
        joint = dict(f)
    validate(joint)
    validate(dict(joint, axes=role.axes))
    if any(
        not np.array_equal(joint[k], getattr(base, k))
        for k in ("mean", "voice", "offset", "axes")
    ):
        raise ValueError("Q60 prior drift")
    return base, role, joint
