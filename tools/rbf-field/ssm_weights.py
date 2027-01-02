"""Check the public SSM checkpoints offline and optionally assemble a fresh kit."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import ssm_q53_weights

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
EXISTING = {
    "q64b-sign.json": "q64b/q64b-sign.json",
    "archive/q64/router.json": "q64/router.json",
}
SPLIT = {"language.npz", "archive/q61/q61-slots.npz"}
ALIASES = {
    "archive/q51b/means.npy": "archive/q51/means.npy",
    "archive/q51b/axes-native.npy": "archive/q51b/weights.npy",
    "archive/q51b/axes-mass.npy": "archive/q51b/weights.npy",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked_path(name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != name:
        raise ValueError(f"Invalid relative path {name}")
    if path.suffix not in {".npz", ".npy", ".json"}:
        raise ValueError(f"Unexpected file type {name}")
    return path


def parts(name, data=DATA):
    file = checked_path(name)
    if name in EXISTING:
        return [data / EXISTING[name]]
    if name in SPLIT:
        return [
            data / "weights" / (name + suffix) for suffix in (".part-00", ".part-01")
        ]
    return [data / "weights" / file]


def receipt(key, data):
    path, _, fields = key.partition("#")
    ref = json.loads((data / checked_path(path)).read_bytes())
    for field in fields.split("/") if fields else ():
        ref = ref[field]
    return ref


def read_arrays(name, raw):
    if name.endswith(".json"):
        return json.loads(raw)
    loaded = np.load(io.BytesIO(raw), allow_pickle=False)
    if isinstance(loaded, np.ndarray):
        arrays = {"array": loaded}
    else:
        with loaded:
            arrays = dict(loaded)
    for key, x in arrays.items():
        if x.dtype.kind == "U" and key in {
            "vocabulary",
            "people",
            "vocab1",
            "vocab2",
            "states1",
            "states2",
        }:
            continue
        if x.dtype.kind not in "buif" or not np.isfinite(x).all():
            raise ValueError(f"Invalid parameters in {name} / {key}")
    return arrays


def array_receipt(name, model):
    """Reproduce pre-export receipts in the original field order."""
    if name.endswith("q61-scope.json"):
        heads = []
        for side in ("left", "both"):
            w = model[side]
            raw = (
                "\n".join(w).encode()
                + np.asarray(list(w.values()), dtype="<f8").tobytes()
            )
            heads.append({"features": len(w), "sha256": sha(raw)})
        return heads
    if name.endswith("q62-context.npz"):
        return [
            {
                "rows": int(model[f"examples{i}"]),
                "columns": len(model[f"vocab{i}"]),
                "states": len(model[f"states{i}"]),
                "sha256": sha(model[f"weights{i}"].astype("<f8", copy=False).tobytes()),
            }
            for i in (1, 2)
        ]
    keys = (
        ("center", "target", "coef")
        if name.endswith("q61-slots.npz")
        else ("boundary", "scope")
    )
    h = hashlib.sha256()
    for k in keys:
        h.update(model[k].astype("<f8", copy=False).tobytes())
    return h.hexdigest()


def verify_one(name, info, data=DATA):
    raw = b"".join(path.read_bytes() for path in parts(name, data))
    if len(raw) != info["bytes"] or sha(raw) != info["sha256"]:
        raise ValueError(f"Checkpoint drift in {name}")
    model = read_arrays(name, raw)
    expected = receipt(info["receipt"], data)
    if info["check"] == "file":
        actual = sha(raw)
    elif info["check"] == "arrays":
        actual = array_receipt(name, model)
    elif info["check"] == "layers":
        ssm_q53_weights.validate(model)
        if len(expected) != 64:
            raise ValueError(f"Missing Q53 reference for {name}")
        return raw
    elif info["check"] == "decisions":
        # No checkpoint existed in the original study. The behavior test
        # reloads these exports and reruns their original public evaluations.
        if not expected or not model:
            raise ValueError(f"Missing source evidence for {name}")
        return raw
    else:
        raise ValueError(f"Unknown receipt type for {name}")
    if actual != expected:
        raise ValueError(f"Original receipt mismatch for {name}")
    return raw


def verify(output=None, data=DATA, *, replay=False):
    manifest = json.loads((data / "weights/manifest.json").read_bytes())
    if len(manifest) != 50 or not (SPLIT | EXISTING.keys()) <= manifest.keys():
        raise ValueError("Incomplete checkpoint inventory")
    # Q63–Q64b deliberately lock the exact set of top-level NumPy files.
    required = set(receipt("q63/fit.json#weights", data)) | {"q64b-sign.json"}
    if not required <= manifest.keys():
        raise ValueError("Missing Q64b dependencies")
    for name, info in manifest.items():
        raw = verify_one(name, info, data)
        if output is not None and (not replay or name in required):
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
            if sha(path.read_bytes()) != info["sha256"]:
                raise ValueError(f"Write failed for {name}")
    if output is not None and not replay:
        for alias, original in ALIASES.items():
            with (output / alias).open("xb") as f:
                f.write((output / original).read_bytes())
    return len(manifest)


def install(dest, data=DATA, *, replay=False, q65=False, q65b=False):
    """Reject existing kits and keep partial writes outside the destination."""
    q65 = q65 or q65b
    if q65 and replay:
        raise ValueError("Q65 is outside the historical replay inventory")
    if os.path.lexists(dest):
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as scratch:
        kit = Path(scratch) / "kit"
        count = verify(kit, data, replay=replay)
        if q65:
            raw = (data / "q65/q65.npz").read_bytes()
            if sha(raw) != receipt("q65/fit.json#model", data):
                raise ValueError("Q65 fit mismatch")
            arrays = read_arrays("q65.npz", raw)
            if {k: v.shape for k, v in arrays.items()} != {
                "center": (1024,),
                "offset": (46,),
                "axes": (1024, 46),
            }:
                raise ValueError("Unexpected Q65 readout")
            (kit / "q65.npz").write_bytes(raw)
            count += 1
        if q65b:
            fit = receipt("q65b/fit.json", data)
            if sha((kit / "q65.npz").read_bytes()) != fit["base"]:
                raise ValueError("Q65b base mismatch")
            raw = (data / "q65b/q65b.npz").read_bytes()
            if sha(raw) != fit["model"]:
                raise ValueError("Q65b fit mismatch")
            arrays = read_arrays("q65b.npz", raw)
            if set(arrays) != {"axes"} or arrays["axes"].shape != (1024, 6):
                raise ValueError("Unexpected Q65b readout")
            (kit / "q65b.npz").write_bytes(raw)
            count += 1
        kit.rename(dest)
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--install", type=Path, help="Create a new directory for --weights"
    )
    parser.add_argument(
        "--q53-inputs",
        type=Path,
        help="Optionally verify all six control networks against the original fit hashes with an extracted, private Q53 replay",
    )
    parser.add_argument(
        "--replay-layout",
        action="store_true",
        help="Install only the files accepted by the frozen Q63 through Q64b numerical replays",
    )
    parser.add_argument(
        "--q65", action="store_true", help="Include the Q65 reader in a new full kit"
    )
    parser.add_argument(
        "--q65b",
        action="store_true",
        help="Include the Q65 reader and Q65b verb specialist in a new full kit",
    )
    args = parser.parse_args()
    if args.q65b and (not args.install or args.replay_layout):
        parser.error("--q65b needs --install without --replay-layout")
    if args.q65 and (not args.install or args.replay_layout):
        parser.error("--q65 needs --install without --replay-layout")
    if args.replay_layout and not args.install:
        parser.error("--replay-layout requires --install")
    count = (
        install(args.install, replay=args.replay_layout, q65=args.q65, q65b=args.q65b)
        if args.install
        else verify()
    )
    print(f"Verified {count} release checksums. See manifest.json for evidence types.")
    if args.q53_inputs:
        folder = (
            args.install
            if args.install and not args.replay_layout
            else DATA / "weights"
        ) / "archive/q53"
        checked = ssm_q53_weights.check_folds(folder, args.q53_inputs)
        print(f"Reconstructed {checked} original Q53 control checksums in memory.")
    if args.install:
        print(f"Ready for --weights {args.install}")
