import itertools
import math

import pytest
import ssm_graph_recurrence as graph


def test_graph_archive_and_q57():
    out = graph.run()
    controls = out["controls"]
    assert controls["checks_at_beta_0_1_4"] == 3072
    assert controls["max_abs_error"] < 1e-11
    cycle = controls["weighted_cycle"]
    assert (cycle["count"], cycle["fallback_score"], cycle["best"]) == (76, 7, 8)
    for label, count in (("test", 633), ("replica", 1269)):
        w = out["archive"][label]
        assert w["judged_reports"] == 480
        assert w["scored_within_dyad"] == count
        assert w["positive_pairs"] == w["clock"]["argmax_tp"] == 200
        assert w["common"]["argmax_fp"] == count - 200
        assert w["words"]["brier"]["partition"] < w["common"]["brier"]["partition"]


def test_empty_issingle_configuration():
    assert graph.support(0, {}) == [()]
    assert graph.solve(0, {}) == {
        "count": 1,
        "best": 0.0,
        "log_Z": 0.0,
        "labels": [],
        "join": [],
    }
    assert graph.solve(3, {})["labels"] == [0, 1, 2]


def test_missing_chords_and_explicit_zero():
    edges = {(0, 1): 1, (1, 2): 1}
    assert graph.support(3, edges) == [(0, 0, 1), (0, 1, 1), (0, 1, 2)]
    a = graph.solve(3, edges)
    assert a["join"][0][2] == 0
    edges[0, 2] = 0.0
    assert graph.support(3, edges) == [
        (0, 0, 0),
        (0, 0, 1),
        (0, 1, 0),
        (0, 1, 1),
        (0, 1, 2),
    ]
    b = graph.solve(3, edges)
    assert b["labels"] == [0, 0, 0]
    assert 0 < b["join"][0][2] < 1
    assert b["count"] == 5
    assert b["join"][0][2] == b["join"][2][0]


def test_extreme_logs_distinguish_support_and_mass():
    out = graph.solve(4, {(0, 1): 1e100, (1, 2): 1e100, (2, 3): -1e100})
    assert out["count"] == 5
    assert out["labels"] == [0, 0, 1, 2]
    assert out["join"][0][1] == pytest.approx(0.5)
    assert out["join"][1][2] == pytest.approx(0.5)
    assert out["join"][2][3] == 0
    assert math.isfinite(out["log_Z"])


def test_negative_observation_can_participate_in_maximum():
    edges = {(0, 1): 2, (0, 2): 2, (1, 2): -1}
    x = graph.solve(3, edges)
    assert x["labels"] == [0, 0, 0]
    assert x["best"] == 3
    y = graph.solve(3, edges, 0)
    assert y["join"][1][2] == pytest.approx(2 / 5)
    assert y["labels"] == x["labels"]
    assert y["log_Z"] == pytest.approx(math.log(5))


def test_complete_and_interleaved_groups():
    complete = {e: 0.0 for e in itertools.combinations(range(10), 2)}
    x = graph.solve(10, complete)
    assert x["count"] == 115975
    assert x["labels"] == list(range(10))
    assert all(
        v == pytest.approx(21147 / 115975)
        for i, row in enumerate(x["join"])
        for j, v in enumerate(row)
        if i != j
    )
    y = graph.solve(6, {(0, 2): 1, (1, 4): 1, (3, 5): 1})
    assert y["labels"] == [0, 1, 0, 2, 1, 2] and y["count"] == 8
    assert graph.solve(1, {})["join"] == [[1.0]]


@pytest.mark.parametrize(
    "n,edges,beta",
    [
        (-1, {}, 1),
        (11, {}, 1),
        (3, {(1, 0): 0}, 1),
        (3, {(0, 3): 0}, 1),
        (3, {(1, 1): 1}, 1),
        (1, {}, math.nan),
        (2, {(0, 1): math.inf}, 0),
        (2, {(0, 1): 1}, -1),
        (2, {(0, 1): 1e300}, 1e300),
    ],
)
def test_invalid_graph(n, edges, beta):
    with pytest.raises(ValueError):
        graph.solve(n, edges, beta)


def test_support_limit():
    with pytest.raises(ValueError):
        graph.support(8, {})
