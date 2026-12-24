"""Separate development, paid decision and readback stages. No test gold."""

from pathlib import Path
import argparse
import numpy as np
from q45_data import save, digest
from q46_model import (
    OUT,
    load,
    dev,
    fit,
    pilot,
    calibrate,
    historical,
    restore,
    proposal,
    purchase,
    receiver,
    matrix,
    bank,
)


def simple(a):
    if isinstance(a, dict):
        return {str(k): simple(v) for k, v in a.items()}
    if isinstance(a, np.ndarray):
        return a.tolist()
    return a


def manifest(root, indices):
    files = [
        root / "group" / (k + "." + ext)
        for k in ["frames", "cross"]
        for ext in ["json", "f32"]
    ]
    for i in indices:
        files.extend(
            sorted(
                f
                for f in (root / str(i)).iterdir()
                if f.name != "gold.json" and f.suffix in (".f32", ".json")
            )
        )
    return {str(p.relative_to(root)): digest(p) for p in files}


def lock(model, root, out):
    blocks = [dev(model, root / str(i)) for i in range(6)]
    size = pilot(model, root, blocks)
    policy = calibrate(
        fit(model, blocks), [dev(model, root / str(i)) for i in range(6, 10)]
    )
    save(
        out / "lock.json",
        dict(size=size, policy=simple(policy), inputs=manifest(root, range(10))),
    )
    print(size, policy["scale"])


def bind(w, plan, logs, sent):
    texts = load(w / "returns.json")
    ids = plan["ids"]
    result = {}
    for i, (t, s, n) in sent.items():
        a = int(np.flatnonzero(ids == t)[0])
        voice = int(plan["forecast"][a, :, 3].argmax())
        b = load(w / "bank.json")["events"][t]
        expected = [
            f"Report — {b[0]} {b[1]} {b[2]}.",
            f"Report — {b[2]} was {b[1]} by {b[0]}.",
        ]
        assert texts[2 * t : 2 * t + 2] == expected and s == expected[0]
        if n > 8192 or max(len(u.encode()) for u in expected) > 128:
            raise ValueError("packet budget")
        result[str(i)] = [t, voice, n]
    return dict(logs=logs, sent=result, texts=texts)


def freeze(model, root, out, indices, policy):
    plans = {}
    paid = {}
    for i in indices:
        w = root / str(i)
        plan = proposal(model, w, policy)
        logs, sent = purchase(w, plan)
        paid[str(i)] = bind(w, plan, logs, sent)
        plans[str(i)] = simple(plan)
    save(out / "predictions.json", plans)
    save(out / "paid.json", paid)


def readback(model, root, out, indices, policy):
    table = {}
    for i in indices:
        w = root / str(i)
        k, ids = bank(w)
        x = matrix(w, "returns")

        def read(rows, keys, order):
            a, p = receiver(model, rows, keys, policy["coef"], policy["scale"])
            return {name: order[val] for name, val in a.items()}, p

        base, confidence = read(x, k, ids)
        reverse, _ = read(x, k[::-1], ids.reshape(-1, 2)[::-1].ravel())
        exchange, _ = read(x, k[:, [2, 3, 0, 1]], ids ^ 1)
        for name in base:
            np.testing.assert_array_equal(reverse[name], base[name])
            np.testing.assert_array_equal(exchange[name], base[name])
        # Use same visible receipt population under the two destructive bank controls.
        controls = {}
        for tag in ["remove", "unrelated"]:
            groups = []
            for t in ids[::2]:
                mask = (
                    ids[::2] != t
                    if tag == "remove"
                    else (ids[::2] // 2) % 2 != (t // 2) % 2
                )
                rows = x[2 * t : 2 * t + 4]
                y, _ = read(rows, k[mask], ids.reshape(-1, 2)[mask].ravel())
                groups.append(y)
            controls[tag] = {
                name: np.concatenate([g[name] for g in groups]) for name in base
            }
        raw = np.fromfile(w / "returns.f32", "<f4").reshape(-1, 1024)
        from hashlib import sha256

        table[str(i)] = simple(
            dict(
                readers=base,
                confidence=confidence,
                controls=controls,
                binding=[sha256(r.tobytes()).hexdigest() for r in raw],
            )
        )
    save(out / "back.json", table)
    save(out / "inputs.json", manifest(root, [*indices, "external"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["lock", "freeze", "readback"])
    ap.add_argument("root", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    model = historical(a.root / "group")
    if a.stage == "lock":
        lock(model, a.root, a.out)
    else:
        frozen = load(a.out / "lock.json")
        indices = range(10, 10 + frozen["size"]["blocks"])
        (freeze if a.stage == "freeze" else readback)(
            model, a.root, a.out, indices, restore(frozen["policy"])
        )
