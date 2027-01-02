"""Check the Q65e ranker on label-free synthetic menus."""

import numpy as np
import pytest
import q65e_reader as e
import ssm_weights
from q65_run import DEFAULT
from q65e_fit import construction, ridge
from test_q65_reader import menu


@pytest.mark.parametrize(
    "i,text",
    list(
        enumerate(
            [
                "A sent cards to B.",
                "A sent B cards.",
                "To B, A sent cards.",
                "B was sent cards by A.",
                "Cards were sent by A to B.",
                "Cards were sent to B by A.",
            ]
        )
    ),
)
def test_training_only_style(i, text):
    assert construction(text, {"actor": "A", "recipient": "B"}) == i


def test_penalty_and_ambiguous():
    with pytest.raises(ValueError):
        construction("A sent B to B", {"actor": "A", "recipient": "B"})
    z = np.eye(3)
    np.testing.assert_allclose(ridge(z, z, 0.25), 0.8 * z)
    with pytest.raises(ValueError):
        ridge(z, z, 0.0)


def test_direction_is_not_an_offer_count():
    same = np.array([True, True, False])
    ref = np.array([0.2, 0.2, 0.21])
    scores = np.array([1.0, 2.0, -1.0])
    j1, v1 = e.choose(scores, same, ref, 0.0, 0.0, True)
    j2, v2 = e.choose(scores, ~same, ref, -0.0, -0.0, True)
    assert j1 == j2 == 2 and v1 == -v2
    assert e.choose(scores, same, ref, 0.4, 0.0, True)[0] == 2
    assert e.choose(scores, same, ref, 0.4, 0.0, False)[0] == 1
    with pytest.raises(ValueError):
        e.choose(scores, np.ones(3, bool), ref, 0.4, 0.4, True)
    with pytest.raises(ValueError):
        e.choose(scores, same, ref, np.nan, 0.4, True)


@pytest.fixture(scope="module")
def reader(tmp_path_factory):
    p = tmp_path_factory.mktemp("weights") / "w"
    ssm_weights.install(p, replay=True)
    return e.Reader(p, DEFAULT.root / "q65.npz")


@pytest.mark.parametrize("n", [9, 29])
def test_anchor_and_rank(reader, n):
    rng = np.random.default_rng(6511342)
    keys = rng.normal(size=(n, 1024))
    proposal = menu(n)
    out = reader.select(keys[2], proposal, keys)
    assert out["selector"] == "q65e" and out["index"] == 2 and not out["verified"]
    x = rng.normal(size=1024)
    out = reader.select(x, proposal, keys)
    assert reader.evaluate(x, proposal, keys) == out
    assert out["frame"] == proposal["options"][out["index"]]["frame"]
    for variant in ("reference", "no_reference", "shared"):
        assert not reader.evaluate(x, proposal, keys, mode=variant)["verified"]
    with pytest.raises(ValueError):
        reader.select(x, proposal, keys[:-1])


def test_bad_weights(tmp_path):
    p = tmp_path / "construction.npz"
    p.write_bytes(b"bad")
    with pytest.raises(ValueError, match="mismatch"):
        e.parameters(p)
