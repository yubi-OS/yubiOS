import json
from itertools import product

import numpy as np
import pytest
import ssm
import ssm_constants as study
import ssm_phase_joint as joint
from q53_data import load, save


def test_closed_support():
    assert set(joint.MASKS) == {
        i for i in range(16) if all(i & j for j in (3, 12, 5, 10))
    }
    assert len(joint.texts()) == 672
    assert joint.evaluate(np.arange(7)[None])["exact"] == 7
    rev = joint.evaluate(np.array([[1, 0, 5, 4, 3, 2, 6]]))
    assert rev["equal_spectrum"] == 7 and rev["exact"] == 1
    assert rev["added"] == rev["omitted"] == 8


def test_exact_path(capsys):
    assert ssm.main(["constants", "--case", str(study.ROOT / "path.json")]) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["count"] == 55 and r["best"] == 8 and r["verified"] is False
    assert len(r["join"]) == 8


def test_pilot_case():
    r = study.diagnose(study.ROOT / "pilot.json")
    assert r["labeled_masks"] == [["011", 3], ["012", 2]]
    assert r["minors"] == [("011", "012")]
    assert not r["verified"] and r["answer"] == "unknown"


@pytest.mark.parametrize(
    "case",
    [
        {"block": 1, "vector": "x"},
        {"path_scores": [], "beta": -1},
        {"pilot_cards": []},
        [],
        {"other": 4},
    ],
)
def test_reject_bad_case(case, tmp_path):
    p = tmp_path / "input.json"
    save(p, case)
    np.ones(1024, dtype="<f4").tofile(tmp_path / "x")
    np.ones(60 * 1024, dtype="<f4").tofile(tmp_path / "reference.f32")
    with pytest.raises((ValueError, TypeError)):
        study.diagnose(p)


def test_replay_without_vectors():
    t = load(study.ROOT / "predictions.json")
    study.replay_secondary(t)
    for v in t.values():
        for a, b in [
            ("V", "odd"),
            ("phase", "cosine"),
            ("euler", "gibbs"),
            ("gibbs", "logistic"),
        ]:
            assert v["choice"][a] == v["choice"][b]
        assert v["checks"]["gibbs"]["flip_fail"] == 0
    results = study.evaluate(t)
    assert not any(results["both_screens"].values())
    assert results == load(study.ROOT / "directions.json")
    t["cleft"]["choice"]["gold"][0] = 6
    with pytest.raises((ValueError, TypeError)):
        study.evaluate(t)


def test_paired_interval():
    idx = np.array(list(product(range(2), repeat=2)))
    won = np.array([[1, 0], [1, 0]], bool)
    lost = np.zeros_like(won)
    r = study.paired(won, lost, idx)
    assert r == {"interval": [2, 2], "delta": 2, "won": 2, "lost": 0}
    with pytest.raises((ValueError, TypeError)):
        study.compare({"a": [2]}, {"a": [3]})


def test_single_case_bank(tmp_path, monkeypatch):
    from q53_data import sha

    fit = load(study.ROOT / "fit.json")
    monkeypatch.setattr(study, "ROOT", tmp_path)
    save(tmp_path / "fit.json", fit)
    ref = np.random.default_rng(91).normal(size=(60, 1024)).astype("<f4")
    ref.tofile(tmp_path / "reference.f32")
    ref[4].tofile(tmp_path / "row.f32")
    save(tmp_path / "case.json", {"block": 0, "vector": "row.f32"})
    save(tmp_path / "references.json", [sha(tmp_path / "reference.f32")])
    case = study.diagnose(tmp_path / "case.json")
    assert case["verified"] is False and case["event"] == 0
    assert case["proposals"]["nearest"]["margin"] > 0
