"""Q65c tests use only public axes and synthetic vectors."""

import shutil

import numpy as np
import pytest
import q65_reader as original
import q65c_reader as q
from q55b_generate import phrase
from q56_select import Selector
from test_q65_reader import menu


@pytest.fixture()
def reader(tmp_path):
    for path in (
        original.ROOT.parent / "weights/direction.npz",
        original.CHECKPOINT.parent / "q64b-sign.json",
    ):
        shutil.copyfile(path, tmp_path / path.name)
    return q.Reader(tmp_path)


@pytest.mark.parametrize("low", [True, False])
def test_signed_order_is_clipped_and_query_regime_is_shared(low):
    fields = np.zeros(46)
    fields[:16] = np.arange(16)
    fields[16:32] = 4
    fields[39] = -3
    prior = np.ones(16)
    expected = np.arange(16) - 2
    got = q.role_field(prior, fields, low)
    np.testing.assert_allclose(got, (2 + expected) * 2 / 3 if low else 0.5 + expected)
    fields[40:] = 100 if low else -100
    np.testing.assert_array_equal(q.role_field(prior, fields, low), got)


def test_verb_evidence_changes_with_coverage():
    specialist = np.arange(6)
    fields = np.zeros(46)
    fields[32:38] = 2
    fields[40:] = 1
    for w, low, expected in (
        (9, True, specialist / 2 + 0.75),
        (29, True, specialist),
        (9, False, np.full(6, 2)),
        (29, False, 2 + specialist / 2),
    ):
        np.testing.assert_array_equal(
            q.predicates(fields, specialist, low, w), expected
        )


@pytest.mark.parametrize("n,stock,low", [(9, 5, True), (9, 0, False), (29, 5, False)])
def test_no_cap_for_clean_primary_or_full_menu(n, stock, low):
    other = np.zeros(n)
    other[5] = -1
    margins = np.arange(n)
    scores, bonus = q.combine(other, margins, stock, low)
    assert bonus == 0
    np.testing.assert_array_equal(scores, other + 0.0125 * margins)


def test_cap_allows_override_in_both_directions():
    other = np.zeros(9)
    other[5] = -1
    before = other.copy()
    for strength, expected in [(0.25, 0), (0.75, 5)]:
        margins = np.full(9, -strength)
        margins[5] = strength
        scores, bonus = q.combine(other, margins, 5, False)
        assert scores.argmax() == expected
        assert bonus == pytest.approx(1 - 0.0125)
        np.testing.assert_array_equal(other, before)


@pytest.mark.parametrize("width", [9, 29])
@pytest.mark.parametrize("mass", [0.499, 0.5])
def test_recompute_midpoint_and_stock_from_the_two_supplied_keys(reader, width, mass):
    proposal = menu(width)
    rng = np.random.default_rng(937)
    row = rng.normal(size=1024)
    bank = rng.normal(size=(width, 1024))
    reader.fields[:, 40:] = 0
    reader.intercept[40:] = mass, 0, 0, 0, 0, 0
    result = reader.select(row, proposal, bank)
    stock = Selector.select(reader, row, proposal, bank)
    assert result["stock_index"] == stock["index"]
    assert result["selector"] == "q65c" and not result["verified"]
    low = mass < 0.5
    assert result["low_competition"] is low
    assert result["caption"] == proposal["options"][result["index"]]["text"]
    actor = original.PEOPLE.index(result["frame"]["actor"])
    recipient = original.PEOPLE.index(result["frame"]["recipient"])
    key_margins = []
    for i in (0, 5):
        x = bank[i] / np.linalg.norm(bank[i])
        _, main, cross = reader.evidence(x)
        fields = (x - reader.center) @ reader.fields + reader.intercept
        roles = q.role_field(main + cross, fields, low)
        key_margins.append(roles[actor] - roles[recipient])
    assert result["role_correction"] == pytest.approx(
        np.mean(key_margins) * (0.5 if low else 0.25)
    )
    scaled = reader.select(3 * row, proposal, 4 * bank)
    assert scaled["index"] == result["index"]
    assert scaled["ranking_score"] == pytest.approx(result["ranking_score"])


@pytest.mark.parametrize("width", [9, 29])
def test_anchor_and_key_integrity(reader, width):
    proposal = menu(width)
    bank = np.eye(width, 1024)
    anchor = reader.select(bank[-1], proposal, bank)
    assert anchor["index"] == width - 1 and anchor["reason"] == "near-match"
    assert not anchor["verified"]
    with pytest.raises(ValueError):
        reader.select(bank[0], proposal, bank[:-1])
    opts = proposal["options"]
    opts[5]["text"] = phrase(opts[5]["frame"], "dative")
    with pytest.raises(ValueError, match="matched sender keys"):
        reader.select(bank[0], proposal, bank)
