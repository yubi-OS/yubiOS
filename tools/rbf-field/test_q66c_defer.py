"""Check the public deferral protocol without any private vectors."""

import numpy as np
from q53_data import load
from q66c_defer import RESULT, TRIAL, crossfit, decide, folds, joint, target
from q66c_preserve import screen


def test_expert_adds_target_mass_only_when_correct():
    y = np.arange(10)
    expert = np.zeros(10, int)
    labels = target(y, expert, True)
    np.testing.assert_array_equal(labels[:, :10], np.eye(10))
    np.testing.assert_array_equal(labels[:, 10], y == expert)
    np.testing.assert_array_equal(labels.sum(1), 1 + (y == expert).astype(int))
    # One correct expert label for each ten examples. A constant feature yields
    # eleven equiprobable logits at the joint optimum under equation (6).
    x = np.zeros((10, 2))
    assert np.allclose(joint(x, y, expert, x), 0)


def test_ties_defer_and_unavailable_predictions_keep_the_old_menu():
    logits = np.zeros((4, 11))
    logits[0, [1, 10]] = 1
    logits[1, 2] = 1
    logits[2, 1] = 1
    logits[3, 0] = 1
    action, reject, unknown, raw = decide(logits, np.zeros(4, int), np.ones(4, int))
    assert action.tolist() == [False, False, True, False]
    assert reject.tolist() == [True, False, False, False]
    assert unknown.tolist() == [False, True, False, False]
    assert raw.tolist() == [0, 2, 1, 0]


def test_pair_grouping_and_no_heldout_label_influence():
    facts = [{"actor": "one", "recipient": "two"}, {"actor": "two", "recipient": "one"}]
    assert folds(facts)[0] == folds(facts)[1]
    groups = np.repeat(np.arange(5), 4)
    old, new = np.zeros(20, int), np.ones(20, int)
    z = np.random.default_rng(110).normal(size=(20, 3))
    y = np.tile([0, 1, 1, 2], 5)
    correct = np.column_stack((y == old, y == new))
    first = crossfit(old, new, z, z, y, correct, groups)[0]
    y[groups == 0] = 0
    correct[groups == 0] = [True, False]
    second = crossfit(old, new, z, z, y, correct, groups)[0]
    for key in first:
        np.testing.assert_array_equal(first[key][:4], second[key][:4])


def test_denominators_preservation_and_reference_recount():
    record = load(RESULT)
    for name, n in (("history", 6752), ("trial", 5120)):
        assert sum(r["n"] for r in record[name]) == n
        for row in record[name]:
            assert sum(row.values()) == 2 * row["n"]
    assert np.sum(record["trial_return_classes"], axis=0).tolist() == [304, 979, 92, 0]
    assert record["primary"]["checks"] == screen([], False, False)["checks"]
    assert record["primary"]["decisions"] == {"preserved": 16}
    frozen = load(TRIAL.parent / "switch-audit.json")["outcomes"]
    for name in ("never", "always", "q66c", "no_nuisance"):
        for metric, value in frozen[name].items():
            assert record["outcomes"][name][metric] == value
    for row in record["outcomes"].values():
        paired = row["return_vs_never"]
        assert row["returned"] == 3030 + paired["repaired"] - paired["harmed"]
        assert row["changes"] + row["kept_on_disagreement"] == 1375
        assert row["wrong_return_overrides"] == row["changes"] - paired["repaired"]
