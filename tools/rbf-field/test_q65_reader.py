"""Public Q65 ranking invariants, using synthetic vectors and closed captions."""

import shutil

import numpy as np
import pytest
import q65_reader as q
from q55_frames import PEOPLE
from q55b_generate import alternatives
from q60_acquire import expand, swap
from q63_predicate import extend

F = {
    "actor": "Aria",
    "recipient": "Hugo",
    "verb": "send",
    "count": 2,
    "item": "maps",
    "negative": False,
}


def test_roles_are_not_mentions():
    direct = "Aria sent 2 maps to Hugo."
    passive = "2 maps were sent to Hugo by Aria."
    revised = "Hugo sent 2 maps to Aria."
    y = q.targets([(direct, F), (passive, F), (revised, swap(F))])
    np.testing.assert_array_equal(y[0, :16], y[1, :16])
    np.testing.assert_array_equal(y[1, :16], -y[2, :16])
    np.testing.assert_array_equal(y[1, 16:32], y[2, 16:32])
    np.testing.assert_array_equal(y[:, 39], [1.0, -1.0, 1.0])
    np.testing.assert_array_equal(y[:, :16], y[:, 16:32] * y[:, 39, None])


def test_opposing_negations_and_predicates():
    p = "A proposal not to lend the maps failed. Aria sent 2 maps to Hugo."
    n = "A proposal to lend the maps failed. Aria did not send 2 maps to Hugo."
    y = q.targets([(p, F), (n, dict(F, negative=True))])
    np.testing.assert_array_equal(y[:, 38], [-1.0, 1.0])
    assert np.all(y[:, 32:38].argmax(1) == q.VERBS.index("send"))
    assert np.all(y[:, 40:].argmax(1) == q.VERBS.index("lend"))
    with pytest.raises(ValueError):
        q.targets([(p + " Hugo repeated the request.", F)])
    with pytest.raises(ValueError):
        q.targets([(p + " Another proposal was to sell the maps.", F)])


def test_parity_and_direction():
    scores = np.zeros(46)
    frames = [F, swap(F)]
    scores[16 + PEOPLE.index("Aria")] = 1.0
    for sign, j in [(1.0, 0), (-1.0, 1), (-2.0, 1), (0.0, 0)]:
        scores[39] = sign
        index, info = q.rank(scores, np.zeros(16), 0.0, frames, np.zeros(2))
        assert index == j and abs(info["order_margin"]) <= 1


def test_competing_verb_mass_is_a_gate():
    scores = np.zeros(46)
    scores[32] = 0.3
    frames = [F, dict(F, verb="lend")]
    for mass, j in [(0.49, 1), (0.5, 0), (0.85, 0)]:
        scores[41] = mass
        index, details = q.rank(scores, np.zeros(16), 0.0, frames, np.zeros(2))
        assert index == j and details["proposal_score"] == mass


def test_restrict_combinations_to_offered_frames():
    scores = np.zeros(46)
    scores[32 + q.VERBS.index("show")] = 1.0
    frames = [F, dict(F, negative=True)]
    offered = frames + [dict(F, negative=True, verb="show")]
    for menu, idx in [(frames, 1), (offered, 2)]:
        index, _ = q.rank(scores, np.zeros(16), 0.7, menu, np.zeros(len(menu)))
        assert index == idx


@pytest.fixture
def kit(tmp_path):
    for name, p in [
        ("direction.npz", q.ROOT.parent / "weights/direction.npz"),
        ("q64b-sign.json", q.CHECKPOINT.parent / "q64b-sign.json"),
    ]:
        shutil.copyfile(p, tmp_path / name)
    np.savez(
        tmp_path / "q65.npz", **{k: np.zeros(shape) for k, shape in q.SHAPES.items()}
    )
    return tmp_path


def menu(width):
    roles = {
        "centers": np.zeros((16, 1024)),
        "axes": np.zeros((16, 1024)),
        "bias": np.zeros(16),
    }
    p = {"route": "event", "options": alternatives(np.zeros(62), np.ones(1024), roles)}
    if width == 29:
        p["options"] = extend(expand(p)["options"])
    return p


@pytest.mark.parametrize("width", [9, 29])
def test_selection_and_anchor(kit, width):
    reader = q.Reader(kit)
    proposal = menu(width)
    bank = np.eye(width, 1024)
    for row, anchored in [(np.ones(1024), False), (bank[-1], True)]:
        answer = reader.select(row, proposal, bank)
        assert answer["selector"] == "q65" and not answer["verified"]
        index = answer["index"]
        assert answer["caption"] == proposal["options"][index]["text"]
        assert answer["frame"] == proposal["options"][index]["frame"]
        if anchored:
            assert answer["reason"] == "near-match" and index == width - 1
        else:
            assert answer["reason"] == "field-fusion"
    with pytest.raises(ValueError):
        reader.select(bank[:2], proposal, bank)
    with pytest.raises(ValueError):
        reader.select(bank[0], proposal, bank[:-1])
    proposal["options"][0]["text"] = "an unrelated caption"
    with pytest.raises(ValueError):
        reader.select(bank[0], proposal, bank)


def test_non_event_stays_unverified(kit):
    reader = q.Reader(kit)
    proposal = {"route": "prose", "options": [{"text": "Dormant.", "frame": None}]}
    answer = reader.select(np.ones(1024), proposal, np.ones((1, 1024)))
    assert (
        answer["route"] == "prose"
        and answer["frame"] is None
        and not answer["verified"]
    )


def test_no_unsafe_parameters(kit):
    for invalid in [np.zeros((1, 46)), np.full((1024, 46), np.nan), np.array([{}])]:
        np.savez(
            kit / "q65.npz", axes=invalid, center=np.zeros(1024), offset=np.zeros(46)
        )
        with pytest.raises(ValueError):
            q.Reader(kit)
