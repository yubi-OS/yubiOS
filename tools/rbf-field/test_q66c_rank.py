"""Public reduced-rank checks use tiny synthetic designs and recorded predictions."""

import numpy as np
import pytest
import q66c_rank as study
from q53_data import load


def small_fit(x, y):
    z = x - x.mean(0)
    b = np.linalg.solve(
        z.T @ z + study.RIDGE * np.eye(x.shape[1]), z.T @ (y - y.mean(0))
    )
    return np.vstack([b, y.mean(0) - x.mean(0) @ b])


def test_project_matches_optimal_augmented_loss_and_restores_mean():
    rng = np.random.default_rng(660251)
    x = rng.normal(size=(40, 6)) + 3
    y = rng.normal(size=(40, 4)) + 5
    beta = small_fit(x, y)
    fit, p = study.project(x, y, beta, 2)
    assert np.linalg.matrix_rank(fit[:-1]) == 2
    np.testing.assert_allclose(p @ p, p, atol=1e-12)
    np.testing.assert_allclose(study.predict(x, fit).mean(0), y.mean(0))

    def objective(b):
        return np.sum((study.predict(x, b) - y) ** 2) + study.RIDGE * np.sum(
            b[:-1] ** 2
        )

    augmented = np.vstack((x - x.mean(0), np.sqrt(study.RIDGE) * np.eye(x.shape[1])))
    singular = np.linalg.svd(augmented @ beta[:-1], compute_uv=False)
    assert objective(fit) - objective(beta) == pytest.approx(sum(singular[2:] ** 2))
    full, _ = study.project(x, y, beta, 4)
    np.testing.assert_allclose(full, beta, atol=1e-12)


def test_nuisance_can_move_the_event_subspace():
    rng = np.random.default_rng(251)
    x = rng.normal(size=(40, 5))
    y = x[:, :2]
    joint = np.column_stack([y, x[:, 2] + x[:, 0]])
    single, _ = study.project(x, y, small_fit(x, y), 1)
    shared, p = study.project(x, joint, small_fit(x, joint), 1)
    assert np.linalg.norm(p[:2, 2]) > 0.1
    assert np.linalg.norm(shared[:, :2] - single) > 0.1
    with pytest.raises(ValueError, match="nonunique"):
        study.project(x, y, np.zeros_like(single), 1)


def test_veto_cannot_buy_an_unseen_count():
    action = np.array([False, True, True])
    proposed = np.array([2, 3, 4])
    aux = np.array([2, 3, 9])
    assert study.veto(action, proposed, aux).tolist() == [False, True, False]
    with pytest.raises(ValueError, match="misaligned"):
        study.veto(action, proposed, aux[:1])


def test_holdout_excluded_from_fit(monkeypatch):
    x = np.arange(10).reshape(-1, 1)
    y = np.eye(10)
    folds = np.arange(10) % 5
    seen = []

    def stub(train, labels):
        seen.append(set(train[:, 0]))
        np.testing.assert_array_equal(labels, y[train[:, 0]])
        return dict.fromkeys(("full", *study.ARMS), np.zeros((2, 10))), 1.0

    monkeypatch.setattr(study, "models", stub)
    study.validate(x, y, folds)
    assert seen == [set(x[folds != k, 0]) for k in range(5)]


def test_recount_from_public_predictions():
    frozen = load(study.OUTPUT)
    assert sum(row["rows"] for row in frozen["oof"]["folds"]) == 6752
    assert frozen["archive"]["changes"] == {"joint8": 0, "event8": 0}
    for key, value in study.public_replay(frozen["receipt"]).items():
        assert frozen[key] == value


def test_bad_rank_prediction_is_rejected():
    receipt = load(study.OUTPUT)["receipt"]
    receipt["joint8"][0] = 12
    with pytest.raises(ValueError, match="count prediction"):
        study.public_replay(receipt)
