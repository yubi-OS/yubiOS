"""Run at PR root. Contrast a synthetic growth operator and learned response structure."""

from pathlib import Path
from importlib import import_module
from itertools import product
import json
import sys
import numpy as np

sys.path.insert(0, str(Path("tools/rbf-field").resolve()))
d = import_module("corroborate-discover")
sc = import_module("corroborate-link-score")
q = d.q
src = q.data.read(q.ROOT / "discovery-policy.json")
names = "WDE"
bits = np.array(list(product((0, 1), repeat=3)))
S = ["".join(c for c, on in zip(names, t) if on) or "constant" for t in bits]
H = (-1.0) ** (bits @ bits.T)
L = 3 * np.eye(8) - (np.abs(bits[:, None] - bits[None, :]).sum(2) == 1)
levels = 2 * bits.sum(1)
assert np.allclose(L @ H, H * levels)
J = np.array([[1.0, -1.0], [2.0, -1.5]])


def dispersion(a, b):
    B = np.diag([a, b])
    rate = lambda A: float(np.linalg.eigvals(A).real.max())
    rates = [rate(J - l * B) for l in (0, 2, 4, 6)]
    A = np.kron(np.eye(8), J) - np.kron(L, B)
    assert abs(max(rates) - rate(A)) < 1.0e-12
    return rates


growth = dispersion(0.085, 0.395)
equal = dispersion(0.085, 0.085)
assert [r > 0 for r in growth] == [False, False, True, False] and max(equal) < 0
P = np.array([[row[k] for k in d.PATTERNS] for row in src["probabilities"]])
coeff = np.log(P[0] / P[1]) @ H / 8
assert np.allclose(coeff @ H.T, np.log(P[0] / P[1]))
power = coeff**2
fractions = power / (power[1:].sum())


# Replace exactly one pair by its product conditional on the third field
# and the actor. Preserve both two-way margins involving the third field.
def cut(pair):
    A, B = [names.index(c) for c in pair]
    C = 3 - A - B

    def marg(cols):
        m = np.all(bits[:, None, cols] == bits[None, :, cols], axis=2)
        return P @ m.T

    new = marg([A, C]) * marg([B, C]) / marg([C])
    assert np.allclose(new.sum(1), 1)
    for cols in [[A, C], [B, C], [A], [B], [C]]:
        assert np.allclose(
            new @ np.all(bits[:, None, cols] == bits[None, :, cols], axis=2).T,
            marg(cols),
        )
    return new


def rebuild(weights):
    prob = [dict(zip(d.PATTERNS, row)) for row in weights.tolist()]
    return [
        q.solve(src["fit"], k, a, "joint", d.marginalize(prob), 0.05)
        for k in range(4)
        for a in (0, 1)
    ]


tables = {"intact": rebuild(P)}
assert tables["intact"] == src["tables"]["joint"]
for pair in ("DE", "WE", "WD"):
    tables["cut" + pair] = rebuild(cut(pair))
# Also remove one signed Walsh coefficient from both log probability tables.
for pair in ("DE", "WE", "WD"):
    j = S.index(pair)
    log = np.log(P)
    log -= np.outer(log @ H[:, j] / 8, H[:, j])
    p = np.exp(log)
    tables["drop" + pair] = rebuild(p / p.sum(1, keepdims=True))
out = dict(
    growth=growth,
    equal=equal,
    coefficients=dict(zip(S, coeff.tolist())),
    nonconstant_energy=dict(zip(S[1:], fractions[1:].tolist())),
)
print(out)
for split in ("test", "transfer", "q40"):
    arms = sc.score(
        dict(tables=tables, fit=src["fit"]), split, dict.fromkeys(tables, 0.05)
    )["arms"]
    assert (
        arms["intact"] == q.data.read(q.ROOT / "discovery.json")[split]["arms"]["joint"]
    )
    out[split] = arms
    for key, row in arms.items():
        print(split, key, row["exact"], row["checks"], row["utility"])
Path(__file__).with_suffix(".json").write_text(json.dumps(out, indent=2) + "\n")
