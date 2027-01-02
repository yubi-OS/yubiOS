"""Public tests of Q65b's scoring, provenance and Q56 protections."""

import shutil

import numpy as np
import pytest
import q65_reader as q65
import q65b_reader as q
from q56_select import Selector
from test_q65_reader import menu


@pytest.fixture
def weights(tmp_path):
    for path in (
        q.PUBLIC.parent / "weights/direction.npz",
        q65.CHECKPOINT.parent / "q64b-sign.json",
    ):
        shutil.copyfile(path, tmp_path / path.name)
    return tmp_path


@pytest.mark.parametrize("width", [9, 29])
@pytest.mark.parametrize("mass", [0.3999, 0.4, 0.45, 0.501])
def test_gate_and_geometry(width, mass):
    fields = np.arange(46, dtype=float) / 100
    fields[40:] = mass, 0, 0, 0, 0, 0
    prior = np.ones(16)
    expert = np.arange(6, dtype=float)
    inputs = fields.copy()
    scores, role, low = q.adapt(fields, prior, expert, width)
    np.testing.assert_array_equal(fields, inputs)
    assert low == (mass < 0.4)
    np.testing.assert_array_equal(scores[38:40], fields[38:40])
    assert scores[40:].sum() >= 0.5
    np.testing.assert_array_equal(
        scores[32:38],
        expert * (2 if width == 29 else 1) if low else fields[32:38],
    )
    np.testing.assert_array_equal(role, prior * (1.5 if low else 1))
    np.testing.assert_array_equal(scores[:32], fields[:32] * (0.5 if low else 1))


@pytest.mark.parametrize("width", [9, 29])
def test_menu_integrity_and_anchor(weights, width):
    reader = q.Reader(weights)
    bank = np.eye(width, 1024)
    proposal = menu(width)
    anchor = reader.select(bank[-1], proposal, bank)
    assert anchor["reason"] == "near-match" and anchor["index"] == width - 1
    assert anchor["selector"] == "q65b" and not anchor["verified"]
    with pytest.raises(ValueError):
        reader.select(bank[0], proposal, bank[:-1])
    proposal["options"][0]["text"] = "Malformed."
    with pytest.raises(ValueError):
        reader.select(bank[0], proposal, bank)


@pytest.mark.parametrize("width", [9, 29])
def test_restrict_sender_only_on_narrow_and_preserve_trace(weights, width):
    reader = q.Reader(weights)
    rng = np.random.default_rng(160)
    proposal = menu(width)
    for mass in (-0.2, 0.4, 0.5, 0.9):
        reader.fields[:, 40:] = 0
        reader.intercept[40:] = mass, 0, 0, 0, 0, 0
        bank = rng.normal(size=(width, 1024))
        x = rng.normal(size=1024)
        result = reader.select(x, proposal, bank)
        assert not result["verified"]
        assert result["proposal_score"] == mass
        assert result["specialist"] is (mass < 0.4)
        assert result["frame"] == proposal["options"][result["index"]]["frame"]
        if width == 9:
            base = Selector.select(reader, x, proposal, bank)
            assert result["frame"]["actor"] == base["frame"]["actor"]
        elif mass >= 0.5:
            base = q65.Reader.select(reader, x, proposal, bank)
            assert result["index"] == base["index"]


def test_reject_replaced_or_reordered_specialist(weights):
    np.savez(weights / "q65b.npz", axes=np.zeros((1024, 6)))
    with pytest.raises(ValueError, match="checkpoint mismatch"):
        q.Reader(weights)
