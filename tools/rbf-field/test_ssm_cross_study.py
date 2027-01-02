"""End-to-end regression tests, including label isolation and exact support."""

import itertools

import numpy as np
import pytest
import ssm_cross_evidence as ev
import ssm_cross_study as study
from q53_data import load
from ssm_cross_panel import ROOT, panel, texts
from ssm_cross_vectors import packets

MODEL = load(ROOT / "fit.json")
CASE = load(ROOT / "example.json")


def test_unlabeled_source():
    result = ev.describe(CASE, MODEL["source"])
    assert result == ev.describe(
        dict(CASE, facts=None, swap="ignored", scene="no"), MODEL["source"]
    )
    assert result["verified"] is False
    assert result["actor"] == [0, 0, 0, 1]
    assert len(result["possible"]) == 4
    assert result["pair_graph"]["count"] == 5
    assert result["pair_graph"]["labels"] not in [
        x["grouping"] for x in result["possible"]
    ]
    assert all(
        a == 0 and site in [0, 1] for j in result["possible"] for a, site in j["focal"]
    )


def test_registry_bounds():
    with pytest.raises(ValueError):
        ev.learned(dict(CASE, stations=CASE["stations"][:2]), MODEL["source"])
    for n in [0, 7]:
        with pytest.raises(ValueError):
            ev.grid(n)


def test_partition_balanced_prior():
    g = ev.grid(5)
    assert len(g.parts) == 52 and len(g.code) == 1816
    matrix = ev.incidence(g, np.exp(g.prior))
    np.testing.assert_allclose(matrix, 1 / (52 * 8))
    assert sum(np.exp(g.prior)) == pytest.approx(1)


def test_unequal_quantity_and_repeated_occurrences():
    _, m, _ = ev.reference([(1, 3, [0, 1]), (1, 4, [1]), (1, 3, [1, 3])])
    g = ev.grid(3)
    assert m[g.parts.index((0, 1, 0))].nonzero()[0].tolist() == [5]
    assert m[g.parts.index((0, 1, 2))].nonzero()[0].tolist() == [4, 5]
    assert m.sum() == 3


def test_finite_is_not_proof():
    s = ev.learned(CASE, MODEL["source"])
    margin = np.array([-1.0, 1.0, -2.0, 2.0])
    bad = []
    for p in [0, 1, 2, 4, 8]:
        delta, w = ev.posterior(s.g, margin, s.loss, p)
        bad.append(w @ s.loss)
        assert np.all(w > 0)
        assert np.max(abs(delta)) <= 1.0000001
    assert all(a > b for a, b in itertools.pairwise(bad))
    delta, w = ev.posterior(s.g, margin, s.loss, "hard")
    assert (w > 0).tolist() == (s.loss == 0).tolist()
    np.testing.assert_allclose(delta, [1, 1, 1, -1])
    with pytest.raises(ValueError):
        ev.posterior(s.g, margin, 1 + s.loss, "hard")
    with pytest.raises(ValueError):
        ev.posterior(s.g, margin, s.loss, -1)


def test_label_swap_isospectral():
    x = np.array([[True, True], [False, True]])
    m = ev.topology(x, x[:, ::-1])
    assert m["collision"] == m["spectrum"] == m["phi"] == m["contains_phi"] == 1
    assert m["wrong_conditional"] == 1 and m["exact"] == 0


def test_no_phase_for_zero():
    z = np.zeros((2, 16), complex)
    z[0, :] = 1
    z[0, 2] = -2
    t = study.trajectory(z, np.array([0, 1]))["frame"]
    assert t["absent_phase"] == 1 and t["defined_steps"] == 1
    assert t["mean_abs_turn"] == pytest.approx(np.pi)
    assert t["preserved_norm_reversals"] == 1


def test_unmatched_reversal_is_rejected():
    r = next(j for j in panel() if j["split"] == "primary")
    with pytest.raises(ValueError, match="unmatched"):
        study.screen([r, r], {"field_adaptive": np.zeros(10)}, np.arange(10) % 2)


def test_end_to_end_with_synthetic_bank():
    rows = [r for r in panel() if r["split"] == "prose"][:2]
    rng = np.random.default_rng(64)
    bank = {s: rng.normal(size=128) for s in texts(rows)}
    p = packets(rows, bank, MODEL)["prose"]
    result = study.score(rows, p, MODEL["source"])
    assert len(result["stages"]) == 16
    sweep = result["exclusion"]
    assert len(sweep) == 18
    assert sweep["learned_0"] == sweep["groups_0"] == sweep["oracle_0"]
    assert sweep["oracle_hard"]["mass_bad"] == 0
    assert sweep["learned_hard"]["correct"] == result["screen"]["source"]["correct"]
    assert (
        sweep["learned_hard"]["vector_back"] == result["stages"]["receiver"]["correct"]
    )
    assert result["feedback"]["same_sender"] + result["feedback"][
        "both_correct"
    ] + result["feedback"]["both_reversed"] == sum(len(r["lines"]) for r in rows)


def test_public_findings():
    results = load(ROOT / "results.json")
    assert not results["passed"]
    for split, n, correct, exact in [
        ("primary", 1280, 1280, 256),
        ("replica", 1280, 1280, 256),
        ("prose", 60, 53, 7),
    ]:
        v = results["held_out"][split]
        hard = v["exclusion"]["learned_hard"]
        assert (hard["mentions"], hard["correct"], hard["exact"]) == (n, correct, exact)
        assert hard["contains_phi"] == 0
        assert (
            v["feedback"]["spectrum"]
            == v["feedback"]["collision"] + v["feedback"]["exact"]
        )
        assert v["stages"]["receiver"]["correct"] == hard["vector_back"]
        assert (
            sum(c for k, c in hard.items() if k.startswith("rank_")) == hard["journals"]
        )
        assert v["screen"]["field_explicit"] == v["screen"]["field_adaptive"]
