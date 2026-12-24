"""Post-hoc localization of errors in the locked product of two signed projections."""

import json
import sys
from pathlib import Path

import numpy as np
from axis_audit import components, dot, interval, unit
from axis_data import OUT, N, digest, encode


def factors(root):
    lock = json.loads((OUT / "frozen.json").read_text())
    assert digest((root / "calls.npz").read_bytes()) == lock["calls"]
    votes = np.load(root / "calls.npz")
    ix = np.random.default_rng(49504).integers(N, size=(20000, N))
    results = {}
    for j, panel in enumerate(("former", "repeat")):
        table = []
        for i in range(N):
            raw = (root / f"{i}.f32").read_bytes()
            assert digest(raw) == lock["inputs"][i]
            data = unit(np.frombuffer(raw, dtype="<f4").reshape(5, 54, 1024).astype(float))
            ref = data[:, 6:22].reshape(5, 2, 2, 2, 2, -1)[:, j].mean(2)
            center = ref.mean((1, 2))[:, None]
            query = data[:, 22:].reshape(5, 2, 16, -1)[:, j] - center
            _, order, pointer = components(ref)
            so = dot(query, unit(order)[:, None])
            sp = dot(query, unit(pointer)[:, None])
            assert min(abs(so).min(), abs(sp).min()) > 1e-10
            key = f"{i}_{panel}_"
            product = votes[key + "product"].reshape(5, 16)
            np.testing.assert_array_equal(product, 2 * np.arange(5)[:, None] + (so * sp < 0))
            last = np.arange(16) % 2
            reversed_role = np.arange(16) // 8
            order_ok = (so < 0) == (last ^ reversed_role)
            pointer_ok = (sp < 0) == last
            joint = np.bincount((2 * order_ok + pointer_ok).ravel(), minlength=4).reshape(2, 2)
            close = votes[key + "matchedNearest"].reshape(5, 16)
            win = product == 2 * np.arange(5)[:, None] + reversed_role
            hit = close == 2 * np.arange(5)[:, None] + reversed_role
            assert joint.trace() == win.sum()
            table.append(
                [*joint.ravel().tolist(), int((win & ~hit).sum()), int((~win & hit).sum())]
            )
        counts = np.array(table)
        results[panel] = {
            "columns": [
                "bothWrong",
                "orderWrongOnly",
                "positionWrongOnly",
                "bothRight",
                "productOnly",
                "matchedOnly",
            ],
            "byBlock": table,
            "totals": counts.sum(0).tolist(),
            "orderAccuracy": interval(counts[:, 2:4].sum(1) / 80, ix),
            "positionAccuracy": interval(counts[:, [1, 3]].sum(1) / 80, ix),
            "productMinusMatched": interval((counts[:, 4] - counts[:, 5]) / 80, ix),
        }
    return results


if __name__ == "__main__":
    result = factors(Path(sys.argv[1]))
    path = OUT / "factors.json"
    if "--write" in sys.argv:
        path.write_bytes(encode(result))
    else:
        assert result == json.loads(path.read_text())
    for k, v in result.items():
        print(k, {label: val for label, val in v.items() if label != "byBlock"})
