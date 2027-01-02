"""Exact CPU-specific references for public source-model refits.

The published receipts were computed with NumPy 2.3.5 and OpenBLAS SkylakeX.
Only the seven fitted float64 weight digests have Haswell counterparts.
No expected value comes from a live fit. The archive stays read-only.
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "papers/data/rbf-field"
PINS = json.loads((HERE / "refit_profiles.json").read_bytes())


def reference(path, *, avx2=False):
    """Verify the whole original record before selecting any AVX2 digest."""
    name = path.relative_to(DATA).as_posix()
    spec = PINS["records"][name]
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != spec["archive"]:
        raise ValueError(f"Changed archived refit record: {name}")
    for key in spec["weights"]:
        pair = PINS["weights"][key]
        original = pair["avx512"].encode("ascii")
        if raw.count(original) != 1:
            raise ValueError(f"Expected one {key} digest in {name}")
        if avx2:
            raw = raw.replace(original, pair["avx2"].encode("ascii"))
    return raw


def profile(features, exp_kernel):
    if not all(features.get(f) for f in ("AVX2", "FMA3")):
        raise RuntimeError("No validated public refit profile for this CPU")
    if exp_kernel == "AVX512_SKX" and features.get("AVX512_SKX"):
        return "avx512"
    if exp_kernel == "AVX2":
        return "avx2"
    raise RuntimeError(f"Unvalidated NumPy exp kernel: {exp_kernel}")


def current_profile():
    from numpy._core._multiarray_umath import __cpu_features__
    from numpy.lib.introspect import opt_func_info

    exp = opt_func_info(func_name="^exp$", signature="float64")
    return profile(__cpu_features__, exp["exp"]["dd"]["current"])


def stage(dest, selected):
    # Q65c–e fingerprint the Q65 and Q65b replay programs. They and Q64
    # read design files at fixed relative paths. Give these programs a
    # separate reference tree without altering code or any archived file.
    designs = {
        name: reference(DATA / name, avx2=selected == "avx2")
        for name in PINS["records"]
        if name.endswith("design.json")
    }
    if selected == "avx2":
        dest.mkdir()
        shutil.copytree(HERE, dest / "tools/rbf-field")
        data = dest / "papers/data/rbf-field"
        shutil.copytree(DATA, data)
        for name, raw in designs.items():
            (data / name).write_bytes(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    selected = current_profile()
    stage(args.dest, selected)
    print(selected)
