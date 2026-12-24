"""Secondary independent-panel comparison. Neither old point is known without error."""

import argparse
import numpy as np
from q45_freeze import load
from q46_audit import report
from q47_data import block as original, N as PRIMARY
from nearest_data import OUT, block, N


def counts(historical):
    name = "q47/back.json" if historical else "nearest/predictions.json"
    tables = load(OUT.parent / name)
    result = []
    for i, row in enumerate(tables[: PRIMARY if historical else N]):
        if historical:
            _, bank, source, _ = original(i)
            ids = [
                2 * j + d
                for j in bank["visible"]
                for d in [0, 1]
                if len(source[4 * j]) == 1
            ]
            index = {
                t: tuple(
                    row["returns"][r][2 * t + 1] for r in ("nearest", "native", "phase")
                )
                for t in ids
            }
        else:
            _, _, state, bank, order = block(i)
            index = {
                token // 3: tuple(bank[v] for v in local)
                for token, local in zip(order, row["local"], strict=True)
                if token % 3 == 0 and state[token // 6] == "single"
            }
        assert len(index) == 16
        result.append(
            np.sum(
                [
                    [
                        z == t,
                        n == p != t,
                        n == p != t and z == t,
                        n == p == t and z != t,
                    ]
                    for t, (z, n, p) in index.items()
                ],
                axis=0,
            )
        )
    return np.array(result)


def compare():
    old, new = counts(True), counts(False)
    assert old.sum(0).tolist() == [569, 16, 13, 1]
    np.testing.assert_array_equal(new, load(OUT / "results.json")["blockCounts"])
    rng = np.random.default_rng(470062)

    def panel(a):
        b = a[rng.integers(len(a), size=(50000, len(a)))].sum(1)
        return np.column_stack(
            (np.vstack((a.sum(0), b)), np.full(len(b) + 1, 16 * len(a)))
        )

    x, y = panel(old), panel(new)

    def diff(n, d):
        a, b = n(x), n(y)
        c, e = d(x), d(y)
        take = (c > 0) & (e > 0)
        assert take[0]
        dif = b[take] / e[take] - a[take] / c[take]
        return dict(
            delta=dif[0],
            ci=np.quantile(dif[1:], [0.025, 0.975]),
            undefined=(~take).sum(),
        )

    def total(a):
        return a[:, 4]

    return dict(
        accuracy=diff(lambda a: a[:, 0], total),
        recovery=diff(lambda a: a[:, 2], lambda a: a[:, 1]),
        sameWrong=diff(lambda a: a[:, 1], total),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    report(OUT, "comparison", compare(), ap.parse_args().write)
