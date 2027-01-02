"""Historical joint information and finite partition entropy checks."""

import itertools
import json
import math
from collections import Counter

import pytest
import ssm_pi_support as pi


def test_empty_is_not_independent():
    assert pi.measure(()) is pi.measure((0, 0)) is None
    stats = pi.summary(Counter({(): 2, (0, 0): 3}))
    assert stats["undefined_empty"] == 5
    assert stats["mean_defined"] is stats["mean_affected"] is None
    with pytest.raises(ValueError):
        pi.measure((4,))


def test_uniform_three_cell_and_row_order():
    m = pi.measure((3, 2))
    assert m == pi.measure((0, 2, 3))
    assert m["added_cells"] == 1
    assert m["invalid_mass"] == pytest.approx(1 / 9)
    assert m["joint_bits"] == pytest.approx(math.log2(3))
    assert m["mi_bits"] == pytest.approx(0.251629167387823)
    assert m["kl_bits"] == pytest.approx(m["product_bits"] - m["joint_bits"])


def test_conditional_means_ignore_empty_cases_and_retain_multiplicity():
    counts = Counter({(0,): 10, (1, 2): 3, (3, 3): 1})
    summary = pi.summary(counts)
    assert summary["defined"] == 4 and summary["affected"] == 3
    assert summary["added_cells"] == 6
    assert summary["mean_affected"]["mi_bits"] == pytest.approx(1)
    assert summary["mean_defined"]["mi_bits"] == pytest.approx(0.75)
    assert summary["mean_defined"]["invalid_mass"] == pytest.approx(0.375)


def test_all_three_by_two():
    for codes in itertools.product(range(4), repeat=3):
        if not any(codes):
            continue
        cells = {
            (i, j) for i, mask in enumerate(codes) for j in (0, 1) if mask & (1 << j)
        }
        # Draw two independent admitted cells. Keep row of the first and column of the second.
        combinations = [(i, j) for i, _ in cells for _, j in cells]
        invalid = [pair for pair in combinations if pair not in cells]
        m = pi.measure(codes)
        assert m["added_cells"] == len(set(invalid))
        assert m["invalid_mass"] == pytest.approx(len(invalid) / len(combinations))
        assert m["joint_bits"] == pytest.approx(math.log2(len(cells)))


def test_changed_stream_order_rejected(monkeypatch):
    sources = pi.catalogue.streams()
    sources["challenge"] = iter([("foreign", ((1,),), (3,))])
    monkeypatch.setattr(pi.catalogue, "streams", lambda: sources)
    with pytest.raises(ValueError, match="changed challenge archive"):
        pi.historical()


def test_cycle_stable_support_and_concentration():
    out = pi.weighted_cycle()
    json.dumps(out, allow_nan=False)
    assert (out["count"], out["best"], out["optimal_count"]) == (76, 8, 3)
    assert out["limit_bits"] == pytest.approx(math.log2(3))
    assert out["max_abs_error"] < 1e-11
    rows = out["sweep"]
    assert rows[0]["effective_partitions"] == pytest.approx(76)
    assert rows[0]["optimal_mass"] == pytest.approx(3 / 76)
    for a, b in itertools.pairwise(rows):
        assert a["expected_reward"] < b["expected_reward"]
        assert a["optimal_mass"] < b["optimal_mass"]
        assert a["entropy_bits"] > b["entropy_bits"] > out["limit_bits"]
        assert a["kl_uniform_bits"] < b["kl_uniform_bits"]
