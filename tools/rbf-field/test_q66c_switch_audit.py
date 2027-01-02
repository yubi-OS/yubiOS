"""Public tests for the retrospective Q66c count policies."""

import numpy as np
import pytest
from q53_data import load
from q55b_generate import parse
from q66c_score import switch
from q66c_switch_audit import RESULT, TRIAL, binary, ridge_pair, score


def test_nuisance_columns_cannot_change_the_count_fit():
    rng = np.random.default_rng(660251)
    x = rng.normal(size=(33, 1024))
    targets = rng.normal(size=(33, 20))
    _, err = ridge_pair(x, targets)
    assert err <= 1e-10


def test_binary_charges_damage_twice_and_ignores_double_misses():
    q = np.zeros((1, 2))
    for repairs in (1, 2, 3):
        features = np.zeros((repairs + 2, 2))
        features[-1] = [1e12, -1e12]
        y = np.array([1] * repairs + [2, 0])
        assert binary(features, y, q).item() is (repairs > 2)
    with pytest.raises(ValueError, match="both"):
        binary(np.zeros((2, 2)), np.array([1, 0]), q)


def test_fold_totals_and_policy_accounting():
    audit = load(RESULT)
    fit = audit["fit"]
    assert (
        np.sum(fit["fold_classes"], axis=0).tolist() == fit["classes"] == [1, 2178, 125]
    )
    assert fit["max_ridge_difference"] <= 1e-10
    outcomes = audit["outcomes"]
    for item in outcomes.values():
        for name in ("never", "q66c"):
            diff = item["return_vs_" + name]
            assert (
                diff["repaired"] - diff["harmed"]
                == diff["net"]
                == item["returned"] - outcomes[name]["returned"]
            )
    binary_effect = outcomes["binary"]["return_vs_q66c"]
    assert (binary_effect["repaired"], binary_effect["harmed"]) == (1, 1)


def test_public_recount_uses_exactly_the_frozen_menus():
    audit = load(RESULT)["outcomes"]
    rows = load(TRIAL / "ablation.json")["rows"]
    orders = load(TRIAL / "orders.json")[: len(rows)]
    frames = list(map(parse, load(TRIAL / "captions.json")))

    def counts(arm):
        return np.array(
            [
                frames[choices[mapping[arm]][0][0]]["count"]
                for mapping, choices, *_ in orders
            ]
        )

    old, new = counts(0), counts(4)
    actions = {
        "never": np.zeros(len(rows), bool),
        "always": new != old,
        "q66c": counts(5) != old,
        "no_nuisance": np.array([bool(switch(p)) for p in rows]),
    }
    assert score(actions, old, new) == {k: audit[k] for k in actions}
    totals = load(TRIAL / "scores.json")["totals"]["all"]
    for k, name in {
        "never": "original",
        "always": "unconditional",
        "q66c": "event",
    }.items():
        for field, key in (
            ("count", "count"),
            ("offered", "eligible"),
            ("selected", "direct"),
            ("passive", "passive"),
            ("returned", "returned"),
        ):
            assert audit[k][field] == totals[name][key]
