"""Controls on the frozen S0 and S14 corpora."""

import json
import math

import pytest
import ssm_pi_corpus as corpus
from q53_data import load
from ssm_cross_panel import ROOT, panel


@pytest.fixture(scope="module")
def result():
    value = corpus.run()
    json.dumps(value, allow_nan=False)
    return value


def test_controlled_reversal(result):
    for split in ("primary", "replica"):
        d = result["splits"][split]
        assert (
            d["reports"] == d["unchanged_token_bags"] == d["changed_receipts"] == 1280
        )
        assert d["same_receipt_multiset"] and d["pair_count_moved"] == 0
        assert d["correct"] == 1280 and d["reverse_correct"] == 0
        assert d["sender_bits"] == d["reverse_sender_bits"] == 1
        a, b = (d["texts"][k] for k in ("receipt", "reverse"))
        assert a["context"] == b["context"]
        assert a["shuffled_bits"] == pytest.approx(b["shuffled_bits"])


def test_unbalanced_receipts(result):
    d = result["splits"]["prose"]
    assert d["sender_table"] == [[25, 4], [3, 28]]
    assert not d["same_receipt_multiset"]
    assert d["pair_count_moved"] == 128
    assert d["correct"] == 53 and d["reverse_correct"] == 7
    assert d["sender_bits"] == pytest.approx(d["reverse_sender_bits"])
    a, b = (d["texts"][k] for k in ("receipt", "reverse"))
    assert a["context"]["pairs"] == 784
    assert a["context"]["mi_bits"] == pytest.approx(b["context"]["mi_bits"])
    assert a["heaps"] == b["heaps"] and a["entropy_bits"] == b["entropy_bits"]


def test_normalization_and_sigmoid_controls(result):
    assert result["train_source_types"] == 72
    for d in result["splits"].values():
        for v in d["texts"].values():
            assert v["tokens"] - d["reports"] == v["context"]["pairs"]
            assert v["entropy_bits"] == pytest.approx(math.log2(v["perplexity_nats"]))
            assert v["context"]["powered_residual"] > 0.1
            assert v["context"]["adjusted_residual"] < 1e-12
            assert v["context"]["mi_bits"] == pytest.approx(
                v["context"]["mean_pmi_bits"]
            )
            assert v["mandelbrot"]["cross_bits"] < v["zipf"]["cross_bits"]
            assert 1 / (v["types"] + 1) < v["basel_gap"] < 1 / v["types"]
            assert 0 < v["unseen_types"] <= v["unseen_tokens"]


def test_inverting_gold_has_no_effect_on_generated_text():
    row = next(r for r in panel() if r["split"] == "prose")
    opposite = dict(row, facts=[[1 - y, q, sites] for y, q, sites in row["facts"]])
    model = load(ROOT / "fit.json")["source"]
    a, b = (corpus._split([r], model, set()) for r in (row, opposite))
    assert a["texts"] == b["texts"]
    assert a["correct"] == b["reverse_correct"]


def test_identity_guard():
    data = corpus.info.corpus(["AA bb cc dd"] * 12)
    data["perplexity_nats"] = 0
    with pytest.raises(ValueError, match="corpus identity"):
        corpus._check(data)
