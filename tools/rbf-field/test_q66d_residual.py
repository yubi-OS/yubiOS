"""Tests for the OMN-262 reader, costs, score semantics and public replay."""

import numpy as np
import pytest
from q53_data import load
from q55b_generate import parse
from q66d_residual import LEX, REFS, ROOT, VERBS, edit, pick, rank, refine, setup
from q66d_residual_score import judge, measure, replay, score, target

CAP = "Zane gave 2 posters to Luca."
F = parse(CAP)


def test_exact_stop_only_requires_starting_key():
    x = np.eye(1, 1024)[0]
    assert not list(refine(x, CAP, "residual", None, {CAP: x}.__getitem__))


def test_tie_exclusion_and_bad_evidence():
    scores = np.zeros(len(VERBS))
    assert pick(scores, {0, 1}, 3) == [2, 3, 4]
    scores[0] = np.nan
    with pytest.raises(ValueError, match="rank evidence"):
        pick(scores, set(), 1)


def test_edit_retains_negation_and_arguments():
    assert (
        edit({**F, "negative": True}, "hand off")
        == "Zane did not hand off 2 posters to Luca."
    )
    with pytest.raises(ValueError, match="unavailable edit"):
        edit(F, "invent")


def test_reference_map_and_step_budget():
    basis = np.eye(len(REFS), 1024)
    state = setup(basis)
    old = VERBS.index(F["verb"])
    new = VERBS.index("bequeath")
    r = basis[new] - basis[old]
    for arm in ("residual", "alignment"):
        assert rank(state, arm, r, old).argmax() == new
        exact = edit(F, "bequeath")
        moves = list(
            refine(
                basis[new],
                CAP,
                arm,
                state,
                {CAP: basis[old], exact: basis[new]}.__getitem__,
            )
        )
        assert len(moves) == 1 and moves[0][-1] == exact
        tied = list(refine(basis[new], CAP, arm, state, lambda _: basis[old]))
        assert len({m[-1] for m in tied}) == 3
        assert all(m[2] == 0 for m in tied)


def test_unavailable_predicate_remains_wrong():
    assert (
        target({"fact": {**F, "verb": None}, "action": "bequeathed"})["verb"]
        == "bequeath"
    )
    unknown = target({"fact": {**F, "verb": None}, "action": "wrote"})
    assert unknown["verb"] is None
    stats = measure((F, CAP, CAP), {}, F, "source", unknown)
    assert (stats["stable_wrong"], stats["direct"], stats["judgment_drift"]) == (
        1,
        0,
        0,
    )
    assert judge({**F, "negative": True}, F) == "opposite_sign"
    assert judge({**F, "verb": "send", "negative": True}, F) == "different_fact"
    assert judge(None, F) == "missing"


def test_refuse_changed_order_and_inconsistent_norm():
    trace = {
        "first_back": np.full((1, 2), CAP),
        "norm": np.ones((1, 2, 3)),
        "attempt": np.array([[[0, 1, 2], [0, 1, 2]]]),
        "back": np.full((1, 2, 3), CAP),
        "offset": np.zeros((1, 2, 3)),
        "angles": np.zeros((1, 2, 3, len(LEX))),
    }
    assert replay(trace, 0, (CAP, CAP))["union"][0][0] == F
    trace["norm"][0, 0, 1] = 0.3
    with pytest.raises(ValueError, match="residual identity"):
        replay(trace, 0, (CAP, CAP))
    trace["attempt"][0, 0, 0] = 1
    with pytest.raises(ValueError, match="proposal order"):
        replay(trace, 0, (CAP, CAP))


def test_public_replay():
    result = score()
    from q66d_residual_score import check_delivery, direct_only

    published = load(ROOT / "residual.json")
    assert result == direct_only(published)
    check_delivery(published)
    assert "returned" not in result["totals"]["all"]["residual1"]
    totals = result["totals"]["all"]
    for name, d in totals.items():
        assert d["n"] == 224
        for field in ("roles", "count", "item", "negative"):
            if name != "q65e":
                assert d[field] == totals["q66c"][field]


def test_receiver_has_only_query_and_first_generation():
    from q66d_residual_receiver import receiver

    basis = np.eye(len(REFS), 1024)
    state = setup(basis)
    old = VERBS.index(F["verb"])
    desired = VERBS.index("bequeath")
    assert receiver(basis[old], CAP, basis[old], state) is None
    assert receiver(basis[desired], CAP, basis[old], state).argmax() == desired


def test_public_receiver():
    from q66d_residual_receiver import check_aggregates as check

    result = check()
    assert result == load(ROOT / "residual-receiver.json")
    for c in result["totals"]["all"].values():
        assert c["original"] <= c["offered"]
        assert c["forced"] <= c["offered"]
        assert c["preserved_wrong"] + c["saved_right"] == c["offered_sender"]


def test_only_observed_receipts(tmp_path):
    from q66d_residual import initial, save_private, save_receipts
    from q66d_residual_score import SENDER_FILE, public_replay

    source = ROOT / SENDER_FILE
    records = load(source)
    save_receipts(tmp_path / SENDER_FILE, records)
    assert source.read_bytes() == (tmp_path / SENDER_FILE).read_bytes()
    for row in records:
        assert set(row) == {"row", "q65e_minus_q66c", "residual", "alignment"}
        assert type(row["row"]) is int
        assert row["q65e_minus_q66c"] is None or type(row["q65e_minus_q66c"]) is float
        for attempt in row["residual"] + row["alignment"]:
            assert set(attempt) == {"index", "cosine_minus_q66c"}
            assert (
                type(attempt["index"]) is int
                and type(attempt["cosine_minus_q66c"]) is float
            )
    with pytest.raises(ValueError, match="outside"):
        save_private(ROOT / "private.npz", {})
    first = load(ROOT / SENDER_FILE)[0]
    pair = next(initial())
    for change in (
        {"angles": [0.1]},
        {"index": -1},
        {"selected": "invalid"},
        {"cosine_minus_q66c": float("nan")},
        {"step": 2},
        {"readback": "forbidden"},
    ):
        edited = [{**first["residual"][0], **change}, *first["residual"][1:]]
        with pytest.raises(ValueError):
            public_replay({**first, "residual": edited}, 0, pair)
