"""Check SSM transfer controls against independent enumerators and archived data."""

import itertools
import json
import math

import numpy as np
import pytest
import q57_partition
import ssm_recurrence as rec


def test_exact_q57_tie_policy_on_sorted_paths():
    for n in range(1, 7):
        for weights in itertools.product((-1, 0, 1, 2), repeat=n - 1):
            edges = {(i, i + 1): v for i, v in enumerate(weights)}
            expected, stats = q57_partition.partition(n, edges)
            result = rec.path(n, weights)
            assert result["labels"] == expected
            assert result["best"] == stats["objective"]
    assert rec.path(0, []) == {
        "labels": [],
        "count": 1,
        "best": 0,
        "join": [],
        "log_Z": 0,
    }
    # 0.1 + 0.2 is strictly greater than 0.3 as represented in binary64.
    assert rec.path(4, [0.1, 0.3, 0.2])["labels"] == [0, 0, 1, 1]


@pytest.mark.parametrize(
    "n,scores,beta",
    [
        (-1, [], 1),
        (0, [1], 1),
        (3, [1], 1),
        (2, [1], -1),
        (2, [float("nan")], 1),
        (2, [1], float("inf")),
        (2, [float("inf")], 0),
    ],
)
def test_malformed_path(n, scores, beta):
    with pytest.raises(ValueError):
        rec.path(n, scores, beta)


@pytest.mark.parametrize("beta", [0, 0.375, 1, 5])
def test_partition_function_by_exhaustive_masks(beta):
    scores = np.array([-1.0, 3.125, 0.0, 1.5, 4.25, 2, 1, 3.5, -0.625])
    result = rec.path(10, scores, beta)
    masks = np.array(
        [[i >> j & 1 for j in range(9)] for i in range(512) if not i & (i >> 1)]
    )
    points = masks @ scores
    weights = np.exp(beta * points)
    assert result["count"] == len(masks) == 89
    assert result["best"] == points.max()
    assert result["log_Z"] == pytest.approx(math.log(weights.sum()))
    assert result["join"] == pytest.approx(weights @ masks / weights.sum())


def test_large_scores_and_long_path():
    assert rec.path(3, [1e20, 1e20])["join"] == pytest.approx([0.5, 0.5])
    assert rec.path(4, [1e308, -1e308, 1])["join"][1] == 0.0
    data = rec.path(1000, [10.5] * 999, 0)
    assert data["log_Z"] == pytest.approx(math.log(data["count"]))
    assert data["join"][0] == pytest.approx(rec.fib(999) / rec.fib(1001))
    assert data["join"] == pytest.approx(data["join"][::-1])


def test_q57_fixture_and_count_limits():
    data = rec._chains()
    assert data["counts_indexed_by_n"][9] == {
        "path": 55,
        "cycle": 76,
        "star": 9,
        "complete": 21147,
    }
    assert data["fixture"]["all_partitions"] == 275
    assert data["fixture"]["solver"]["fallback_components"] == 1
    var = data["path_cases"]["variable"]
    assert var["best"] == 8
    assert var["q57"]["objective"] == 7


@pytest.mark.parametrize(
    "dtype,first_error,first_sign_loss", [(np.float32, 18, 18), (np.float64, 39, 40)]
)
def test_cassini_value_and_sign(dtype, first_error, first_sign_loss):
    # Preserve the left-to-right subtraction in the G4 control.
    direct = {}
    for n in range(1, 65):
        x, y = dtype(rec.fib(n + 1)), dtype(rec.fib(n))
        direct[n] = x * x - x * y - y * y
    assert next(n for n, q in direct.items() if q != (-1) ** n) == first_error
    assert next(n for n, q in direct.items() if q * (-1) ** n <= 0) == first_sign_loss
    if dtype is np.float64:
        assert (direct[39], direct[40]) == (-2, 0)


def test_numeric_controls_and_relation_scope():
    data = rec._controls()
    assert data["fractional_step"] == pytest.approx(rec.PHI**-2)
    assert data["normalized_sum_N64"] == pytest.approx(rec.PHI)
    assert max(data["binet_max_relative_error"].values()) < 1e-13
    for k, n in (("float32", 18), ("float64", 40)):
        assert data["first_sign_failure"][k] == {
            "direct": n,
            "twofold": n,
            "exact_then_divide": None,
        }
    transfer = rec._transfer()
    assert transfer["two_steps_boolean"] == [[True, True], [True, True]]
    assert transfer["same_scope_conjunction"] == [[1, 1], [1, 0]]
    assert transfer["powers_1_to_10"][1] == [[2, 1], [1, 1]]
    ledger = transfer["ledger_support_by_rule_copies"]
    assert ledger["0"] == [[1, 1], [1, 1]]
    assert ledger["1"] == ledger["2"] == ledger["6"] == [[1, 1], [1, 0]]


def test_non_fibonacci_when_only_row_statistics_change():
    bits = np.repeat(np.arange(2)[:, None], rec.DEPTH, axis=1).astype(bool)
    result = rec._controls_for_codes(np.tile(bits, (100, 1)))
    assert result["measured"]["violations"] == 100
    assert result["measured"]["half_bit_depth"] == 1
    assert result["controls"]["shuffle"]["mean_occupied"][-1] > 100
    assert result["controls"]["uniform_no_11"]["mean_violations"] == 0


def test_public_replay_and_link_scoring():
    data = rec.run()
    json.dumps(data, allow_nan=False)
    assert "embedding_prefixes" not in data
    assert data["growth"]["constrained"]["occupied"][-1] == 2584
    assert data["growth"]["unrestricted"]["occupied"][-1] == 65536
    link = data["archived_links"]
    assert link["forced_calls_on_unknown"] == 24
    one = link["models"]["q63"][1]
    assert one["determinate"] == 48
    assert one["calls_on_determinate"] == one["correct_calls"] == 18
    assert one["false_resolutions"] == 0
