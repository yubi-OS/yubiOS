"""Independent Q65d algebra, dispatch and candidate restrictions."""

import shutil
from pathlib import Path

import numpy as np
import pytest
from q56_select import Selector
from q65_reader import CHECKPOINT, ROOT
from q65d_fit import PEOPLE, fit, supervision
from q65d_reader import Reader, constrained, parameters
from test_q65_reader import menu


@pytest.fixture()
def reader(tmp_path):
    for p in (
        ROOT.parent / "weights/direction.npz",
        CHECKPOINT.parent / "q64b-sign.json",
    ):
        shutil.copyfile(p, tmp_path / p.name)
    return Reader(tmp_path)


@pytest.mark.parametrize("width", [9, 29])
@pytest.mark.parametrize("mass", [0.49, 0.5])
def test_restricted_menu(reader, width, mass):
    rng = np.random.default_rng(65034)
    proposal = menu(width)
    row = rng.normal(size=1024)
    keys = rng.normal(size=(width, 1024))
    reader.fields[:, 40:] = 0
    reader.intercept[40:] = [mass, 0, 0, 0, 0, 0]
    stock = Selector.select(reader, row, proposal, keys)
    chosen = reader.select(row, proposal, keys)
    assert not chosen["verified"] and chosen["selector"] == "q65d"
    assert chosen["stock_index"] == stock["index"]
    assert chosen["sender_locked"] == (
        mass >= 0.5 and max(chosen["stock_margins"]) >= 0
    )
    assert chosen["verb_fraction"] == (0.25 if mass < 0.5 else 0.5)
    if chosen["sender_locked"]:
        assert chosen["frame"]["actor"] == stock["frame"]["actor"]
    assert chosen["index"] == reader.select(row * 5, proposal, keys * 4)["index"]
    assert chosen["frame"] == proposal["options"][chosen["index"]]["frame"]
    assert reader.select(keys[2], proposal, keys)["index"] == 2
    with pytest.raises(ValueError):
        reader.select(row, proposal, keys[:-1])


def test_ties_and_negative_scores():
    args = (np.array([-3.0, -1.0, -2.0]), ["a", "b", "a"], 0)
    for i in range(3):
        signs = -np.ones(3)
        signs[i] = 0
        assert constrained(*args, signs, False) == (2, True)
        assert constrained(*args, signs, True) == (1, False)
    assert constrained(*args, [-1, -1, -1], False) == (1, False)
    with pytest.raises(ValueError):
        constrained(*args, [1, np.nan, -1], False)


def test_dual_equals_pair_design_and_residual_satisfies_normal_equation():
    rng = np.random.default_rng(550)
    x = rng.normal(size=(15, 4))
    y = np.zeros((15, 40))
    for i in range(15):
        y[i, i] = 1
        y[i, i + 1] = -1
    y[:, 39] = rng.choice([-1, 1], 15)
    base = rng.normal(size=(4, 7))
    offset = rng.normal(size=7)
    out = fit(x, y, np.zeros(4), base, offset)
    a = (x[:, :, None] * y[:, None, :16]).reshape(len(x), -1)
    expected = np.linalg.solve(
        a.T @ a + 0.05 * np.eye(64), a.T @ np.column_stack([np.ones(15), y[:, 39]])
    )
    np.testing.assert_allclose(out["roles"].reshape(2, -1), expected.T, atol=1e-11)
    weights = base + out["delta"]
    supplied = x @ weights + offset + out["bias"]
    residual = supplied - y[:, [*range(32, 38), 39]]
    within = supplied - np.repeat(supplied.reshape(5, 3, 7).mean(1), 3, axis=0)
    np.testing.assert_allclose(
        x.T @ (residual + within) + 0.08 * out["delta"], 0, atol=1e-11
    )
    np.testing.assert_allclose(residual.sum(0), 0, atol=1e-11)


def test_background_verbs_and_mentions():
    a, b = PEOPLE[:2]
    r = {"actor": a, "recipient": b, "verb": "sell"}
    assert supervision([(f"mail or send {b} before {a}", r)])[0, 39] == -1
    with pytest.raises(ValueError):
        supervision([(f"{a} {b} {a}", r)])


def test_model_digest(tmp_path):
    path = Path(tmp_path) / "pair.npz"
    np.savez(path, roles=[1])
    with pytest.raises(ValueError, match="checkpoint"):
        parameters(path)
