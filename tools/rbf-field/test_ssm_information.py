"""Independent identities and failure probes for the bounded information audit."""

import math

import numpy as np
import pytest
import ssm_information as info


def test_empty_cell_costs():
    assert info.kl([0, 1], [0, 1]) == 0
    assert math.isinf(info.kl([1, 0], [0, 1]))
    with pytest.raises(ValueError):
        info.kl([2, -1], [1, 0])
    with pytest.raises(ValueError):
        info.information([[0, 0]])


def test_q59_uniform_cells():
    x = info.support_loss([[1, 1], [0, 1]])
    assert x["product_invalid_mass"] == pytest.approx(1 / 9)
    assert x["dependence_bits"] == pytest.approx(
        (2 * math.log2(3 / 2) + math.log2(3 / 4)) / 3
    )
    assert info.support_loss([[1, 1], [1, 1]])["dependence_bits"] == 0


def test_partition_normalization_is_not_a_causal_claim():
    base = info.intervention(False)
    joint = info.intervention(True)
    assert len(base["cuts"]) == 4
    assert [c["normalizer"] for c in joint["cuts"]] == [1, 1, 1, 2]
    assert base["effective_bits"] == pytest.approx(joint["effective_bits"])
    for c in base["cuts"]:
        assert abs(c["kl_bits"]) < 1e-12
    assert joint["min_index"] == 1
    h = -0.15 * math.log2(0.15) - 0.85 * math.log2(0.85)
    assert joint["cuts"][1]["kl_bits"] == pytest.approx(1 - h)
    assert joint["min_point_bits"] == pytest.approx(
        0.95 * 0.9 * 0.85 * math.log2(2 * 0.85)
    )
    assert joint["cause"]["state"] == [1, 1, 1]
    assert joint["effect"]["state"] == [0, 1, 1]


def test_cut_product_by_explicit_marginalization():
    t = info.channel(True)
    for cut in info.CUTS:
        tc = info.cut_channel(t, cut)
        assert np.allclose(tc.sum(0), 1) and np.allclose(tc.sum(1), 1)
        for x, y in [(0, 3), (2, 7), (6, 2)]:
            prob = 1.0
            for block in cut:
                a = [
                    i
                    for i, row in enumerate(info.BITS)
                    if all(row[k] == info.BITS[x, k] for k in block)
                ]
                b = [
                    i
                    for i, row in enumerate(info.BITS)
                    if all(row[k] == info.BITS[y, k] for k in block)
                ]
                prob *= sum(t[i, j] for i in a for j in b) / len(a)
            assert tc[x, y] == pytest.approx(prob)


def test_mi_is_invariant_to_relabeling():
    perfect = [[10, 0], [0, 10]]
    assert info.information(perfect) == info.information(perfect[::-1]) == 1
    assert info.information([[4, 4], [4, 4]]) == 0


def test_expected_negative_context_optimum():
    out = info._context(np.array([[3, 1, 0], [1, 1, 1]]))
    assert out["mi_bits"] == pytest.approx(out["mean_pmi_bits"])
    assert out["unigram_residual"] < 1e-12
    assert out["powered_residual"] > 0.001
    assert out["adjusted_residual"] < 1e-12
    assert np.allclose(info.sigmoid(np.array([-1e4, 0, 1e4])), [0.0, 0.5, 1.0])


def test_rank_grid_and_basel_remainder():
    r = np.arange(1, 101)
    p = 1 / (r + 0.5) ** 1.25
    fit = info._rank_model(p / p.sum(), [0, 0.5, 1])
    assert fit["offset"] == 0.5 and fit["exponent"] == 1.25
    d = info.corpus(["one two three four five"] * 20)
    assert d["perplexity"] == pytest.approx(5)
    assert d["perplexity_nats"] == pytest.approx(5)
    assert 1 / 6 < d["basel_gap"] < 1 / 5
    assert d["context"]["pairs"] == 80


def test_shared_gaussian_and_variable_scale():
    d = np.array([-1.0, 3.0, 4.0])
    assert info.covariance_log_density(d, np.eye(3) * 0.25) == pytest.approx(
        info.log_gaussian(d @ d, 0.25, 3)
    )
    t = info.covariance_control()
    assert t["density_winner"] != t["kernel_winner"]
    with pytest.raises(ValueError):
        info.covariance_log_density([0, 1], [[1, 1], [1, 1]])
    with pytest.raises(ValueError):
        info.log_gaussian(1, 0, 1)


def test_score_transforms_are_not_all_rank_preserving():
    s = info.scores([[-1, -0.5, 0, 0.1, 0.3, 0.6, 0.7, 0.8, 0.9, 1], [1] * 10])
    assert np.allclose(s["angular"][0, [0, 2, 9]], [0, 0.5, 1])
    for v in s.values():
        assert v[0].argmax() == 9
        assert np.isfinite(v).all()
    assert s["gelu"][0, 0] > s["gelu"][0, 1]
    assert np.max(abs(s["gelu"] - s["gelu_approx"])) < 0.0005


def test_public_receipts():
    x = info.run()
    for item in x["outputs"].values():
        assert item["direction_bits"] == pytest.approx(item["reversed_bits"])
        assert item["correct"] + item["reversed_correct"] == 2560
        assert np.sum(item["error_counts"]) == 2560
