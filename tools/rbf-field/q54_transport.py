"""Byte fidelity and semantic stability are independent measurements."""

import sys
from pathlib import Path

import numpy as np
import vector_codec as codec
from q53_data import load, save
from q53_model import LABELS, unit
from q54_data import TEST, panel, read, triplet
from q54_freeze import key, models
from ssm_codec import armor, pack, unarmor, unpack
from ssm_pair import infer, write_pair


def cosine(a, b):
    x, y = a.astype(float), b.astype(float)
    return (x * y).sum(1) / (np.linalg.norm(x, axis=1) * np.linalg.norm(y, axis=1))


def run(old, root):
    hybrid, fits = models(old, root)
    calls = load(root / "calls.json")
    frames = []
    peak_error = 0.0
    changes = 0
    exact = compact = printable = flips = 0
    n = 0
    raw, restored = [], []
    for name in TEST:
        bank = read(root, name)
        for t, x in bank.items():
            full = pack(t, x)
            frames.append(len(full))
            text, y = unpack(full)
            exact += int(text.encode() == t.encode() and x.tobytes() == y.tobytes())
            printable += int(unarmor(armor(x)).tobytes() == x.tobytes())
            fixed = pack(t, x, True)
            text, z = unpack(fixed)
            compact += int(text.encode() == t.encode() and len(fixed) == 4096)
            raw.append(x)
            restored.append(z)
            peak_error = max(peak_error, float(np.abs(x.astype(float) - z).max()))
            changes += int(x.tobytes() != z.tobytes())
        for row in panel(name):
            for p, h in triplet(row):
                ref = calls[key(p, h)]["contrast"]
                for mode in (False, True):
                    result = infer(
                        write_pair(p, h, bank, mode), hybrid, fits["contrast"]
                    )
                    assert result["passage"] == p and result["claim"] == h
                    if mode:
                        flips += int(LABELS.index(result["decision"]) != np.argmax(ref))
                    else:
                        assert list(result["learned"]["scores"].values()) == ref
                n += 1
    a, b = np.stack(raw), np.stack(restored)
    assert exact == compact == printable == len(a) and n == 324
    # Old supervised lattice modes expect bounded inputs. Fit only to development rows.
    train = read(root, "train")
    dev = panel("train")
    fit = codec.fit(
        unit(np.stack([train[r["claim"]] for r in dev])), [r["skill"] for r in dev]
    )
    u = unit(a)
    legacy = {}
    for mode in ("float", "grid", "task"):
        payload = codec.encode(u, mode, fit)
        v = codec.decode(payload, fit)
        legacy[mode] = {
            "bytes": len(payload),
            "cosine": float(cosine(u, v).mean()),
            "exact_f32": int((v.astype("<f4").view("u4") == u.view("u4")).all(1).sum()),
            "exact_grid16": int((codec.grid(u, 16) == codec.grid(v, 16)).all(1).sum()),
        }
    assert legacy["float"]["exact_f32"] == legacy["grid"]["exact_grid16"] == len(a)
    result = {
        "n": len(a),
        "exact": exact,
        "compact": compact,
        "printable": printable,
        "full_bytes": [min(frames), float(np.mean(frames)), max(frames)],
        "compact_vectors_changed": changes,
        "compact_cosine": float(cosine(a, b).mean()),
        "min_cosine": float(cosine(a, b).min()),
        "peak_error": peak_error,
        "calls": n,
        "flips": flips,
        "legacy_on_unit_inputs": legacy,
    }
    save(root / "transport.json", result)
    print(result)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
