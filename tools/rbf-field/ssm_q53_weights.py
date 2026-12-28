"""Q53 control networks. Release learned layers only, recompute scalers privately."""

import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

# Width of the projection input and the separate engineered feature block.
WIDTHS = {
    "cosine": (0, 15),
    "claim": (1024, 0),
    "vector": (3072, 15),
    "text": (0, 54),
    "hybrid": (3072, 69),
}


def shapes():
    for arm, (z, t) in WIDTHS.items():
        if z:
            yield f"{arm}/wz", (z, 24)
            yield f"{arm}/bz", (24,)
        yield f"{arm}/w1", (t + (24 if z else 0), 40)
        yield f"{arm}/b1", (40,)
        yield f"{arm}/w2", (40, 4)
        yield f"{arm}/b2", (4,)
        yield f"{arm}/temperature", ()
        yield f"{arm}/cut", ()


def validate(params):
    expected = dict(shapes())
    if set(params) != set(expected):
        raise ValueError("Expected only Q53 learned layers and calibration scalars")
    for key, shape in expected.items():
        a = params[key]
        if (
            a.shape != shape
            or a.dtype != ("<f4" if shape else "<f8")
            or not np.isfinite(a).all()
        ):
            raise ValueError(f"Unexpected parameter {key}")
        if key.endswith("/temperature") and not a > 0:
            raise ValueError("Invalid temperature")
        if key.endswith("/cut") and not 0 <= a <= 1.01:
            raise ValueError("Invalid threshold")


def learned_only(refit):
    # Select the parameter names explicitly. Never copy a complete training archive.
    with np.load(refit, allow_pickle=False) as f:
        layers = {name: f[name] for name, _ in shapes()}
    validate(layers)
    return layers


def restore(params, features, train):
    """Recreate the original byte order and fitted statistics using training rows only."""
    from q53_model import design

    validate(params)
    arrays = {}
    for arm in WIDTHS:
        for prefix, block in zip(("z", "t"), design(features, arm), strict=True):
            if block is not None:
                sample = block[train]
                arrays[f"{arm}/{prefix}m"] = sample.mean(0)
                arrays[f"{arm}/{prefix}s"] = sample.std(0).clip(1e-6)
        for key, _ in shapes():
            if key.startswith(arm + "/"):
                arrays[key] = params[key]
    out = io.BytesIO()
    np.savez(out, **arrays)
    return out.getvalue()


def check_folds(folder, private):
    """Use the extracted private Q53 replay as read-only input. Keep scalers in memory."""
    from q53_data import FILES, D, inventory, rows, vectors
    from q53_fit import featurize, panels

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in FILES:
            (root / name).symlink_to((private / name).resolve(strict=True))
        batches = inventory(root)["batches"]
        if (root / "inventory.json").read_bytes() != (
            D / "inventory.json"
        ).read_bytes():
            raise ValueError("Q53 inventory drift")
        for batch in batches:
            if batch.startswith("s"):
                name = batch + ".f32"
                (root / name).symlink_to((private / name).resolve(strict=True))
        pairs, folds, _ = panels(rows(root))
        f = featurize(pairs["train"] + pairs["trial"], vectors(root, "s"))
    expected = json.loads((D / "fit.json").read_bytes())["fits"]
    for fold in range(-1, 5):
        train = np.flatnonzero(folds[: len(pairs["train"])] != fold)
        with np.load(folder / f"parameters{fold}.npz", allow_pickle=False) as z:
            raw = restore(dict(z), f, train)
        if hashlib.sha256(raw).hexdigest() != expected[str(fold)]["weights"]:
            raise ValueError(f"Q53 fold {fold} drift")
    return len(expected)
