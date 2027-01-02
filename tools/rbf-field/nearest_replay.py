"""Regenerate text from the public protocol and compare all fresh artifacts in isolation."""

import argparse, tempfile, zipfile
from pathlib import Path
from contextlib import nullcontext
import numpy as np
from nearest_data import OUT, make
from nearest_freeze import freeze, nearest
from nearest_audit import audit
from nearest_keys import controls
from q46_audit import report
from q45_freeze import load
from q45_data import digest
from q47_data import block as original, N as ORIGINAL


def recount(archive=None):
    """Recount only the 36 historical primary blocks. An optional ZIP checks all old vectors."""
    old = OUT.parent / "q47"
    back = load(old / "back.json")
    with zipfile.ZipFile(archive) if archive else nullcontext() as z:

        def get(file, index):
            from hashlib import sha256

            data = z.read(file)
            assert sha256(data).hexdigest() == load(old / (index + ".json"))[file]
            return np.frombuffer(data, dtype="<f4").reshape(24, 2, 1024)

        cases = []
        for i in range(ORIGINAL):
            _, bank, source, _ = original(i)
            ids = np.array([2 * j + d for j in bank["visible"] for d in (0, 1)])
            signed = back[i]["returns"]
            answer = np.array(signed["nearest"][1::2])
            if z is not None:
                k = get(f"fresh/{i}/keys.f32", "inputs")[ids].reshape(-1, 4, 1024)
                x = get(f"hold47/{i}/returns.f32", "returns")[:, 1]
                np.testing.assert_array_equal(ids[nearest(x, k)[0]], answer)
            for j in ids:
                if len(source[2 * j]) != 1:
                    continue
                n, p = [signed[r][2 * j + 1] for r in ("native", "phase")]
                cases.append(
                    [
                        1,
                        answer[j] == j,
                        n == p != j,
                        n == p != j and answer[j] == j,
                        n == p == j and answer[j] != j,
                    ]
                )
    totals = np.sum(cases, 0).tolist()
    if totals != [576, 569, 16, 13, 1]:
        raise ValueError(totals)
    print("Q47 original", totals)


def replay(archive):
    with tempfile.TemporaryDirectory() as t:
        root = Path(t) / "inputs"
        out = Path(t) / "recomputed"
        assert make(root) == load(OUT / "texts.json")
        manifest = load(OUT / "vectors.json")
        with zipfile.ZipFile(archive) as z:
            assert sorted(z.namelist()) == sorted(manifest)
            z.extractall(root)
        for f, expected in manifest.items():
            if digest(root / f) != expected:
                raise ValueError(f)
        freeze(root, out)
        for k in ("vectors", "requests", "predictions"):
            f = k + ".json"
            if (out / f).read_bytes() != (OUT / f).read_bytes():
                raise ValueError("replay mismatch " + f)
            print("Verified", f)
        report(out, "results", audit(out), True)
        if digest(out / "results.json") != digest(OUT / "results.json"):
            raise ValueError("statistics")
        print("Verified results.json")
        report(out, "bank_control", controls(root, out), True)
        if digest(out / "bank_control.json") != digest(OUT / "bank_control.json"):
            raise ValueError("bank control")
        print("Verified bank_control.json")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", type=Path)
    ap.add_argument("--fresh", type=Path)
    args = ap.parse_args()
    recount(args.original)
    if args.fresh:
        replay(args.fresh)
