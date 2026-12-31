"""Independent low-tail rank and open vocabulary checks using public scalar records."""

from types import SimpleNamespace

import numpy as np
import pytest
import q66c_unknown as probe
from q53_data import load


def test_joint_support_is_second_identity_without_double_counting():
    def fixed(scores):
        return {
            "mean": np.zeros(1024),
            "weights": np.zeros((1024, len(scores))),
            "offset": np.asarray(scores),
        }

    fields = [np.zeros(len(a)) for a in probe.VALUES]
    fields[0][:3] = [3, 4, 1]
    fields[1][:3] = [6, 1, 2]
    fields[2][:3] = [2, 6, 4]
    gen = SimpleNamespace(
        router=fixed([1, 0, 0]), revised=fixed(np.concatenate(fields))
    )
    assert probe.support(gen, np.ones(1024)) == [1, 5, 6, 2, 2]
    with pytest.raises(ValueError, match="one observation"):
        probe.support(gen, np.ones((2, 1024)))


@pytest.mark.parametrize("retention", probe.CUTS)
def test_empirical_ranks_and_routing(retention):
    rows = load(probe.ROOT / "unknown-scores.json")["rows"]
    train = np.array(rows["train"])
    for columns in probe.FIELDS.values():
        cuts = probe.calibrate(rows["train"], columns, retention)
        for row in rows["open"]:
            ranks = 1 + (train[:, columns] <= np.array(row)[list(columns)]).sum(0)
            expected = all(
                100 * len(columns) * ranks > (100 - retention) * (1 + len(train))
            )
            assert probe.accept(row, cuts) == (bool(row[0]) and expected)
        assert probe.accept(
            [1, *[cuts.get(name, 0) for name in probe.COLUMNS[1:]]], cuts
        )
        assert not probe.accept([0, 1e6, 1e6, 1e6, 1e6], cuts)


def test_public_replay_retains_denominators_and_cost():
    results = probe.replay()["rules"]
    base = results["no_filter"]["groups"]
    assert base["unsupported"]["wrong"] == 81
    assert base["trial"]["correct"] == 2284
    for val in results.values():
        groups = val["groups"]
        for k, g in groups.items():
            assert (
                g["n"]
                == g["new_deferrals"] + g["missing_route"] + g["kept"]
                == base[k]["n"]
            )
            assert g["correct"] + g["wrong"] == g["kept"]
            assert g["correct"] <= base[k]["correct"]
        for field, n in groups["unsupported"].items():
            assert n == sum(groups[k][field] for k in ("names", "verbs", "both"))
    joint = results["joint_99"]["groups"]
    assert joint["names"]["kept"] == joint["both"]["kept"] == 0
    assert joint["verbs"]["wrong"] == 29
    assert joint["unsupported"]["missing_route"] == 15
    assert (joint["trial"]["kept"], joint["trial"]["correct"]) == (2951, 2210)


def test_nonfinite_score_rejected():
    tables = load(probe.ROOT / "unknown-scores.json")
    tables["rows"]["open"][0][2] = float("nan")
    with pytest.raises(ValueError, match="invalid support table"):
        probe.summarize(tables)


def test_transfer_keeps_routes_distinct_from_safe_quartets():
    rules = probe.transfer()["rules"]
    baseline = rules["no_filter"]["groups"]
    assert baseline["unsupported"]["kept"] == 93
    for result in rules.values():
        stats = result["groups"]
        for key, s in stats.items():
            assert s["n"] == s["missing_route"] + s["new_deferrals"] + s["kept"]
            assert s["missing_route"] == baseline[key]["missing_route"]
        assert stats["unsupported"]["kept"] == sum(
            stats[k]["kept"] for k in probe.SWAPS
        )
        assert result["known_kept_and_all_swaps_blocked"] <= stats["known"]["kept"]
    pair = rules["pair_99"]["groups"]
    assert pair["familiar"]["kept"] == 512
    assert pair["known"]["kept"] == pair["verbs"]["kept"] == 32
    assert pair["names"]["kept"] == pair["both"]["kept"] == 0
    assert rules["pair_99"]["known_kept_and_all_swaps_blocked"] == 0
    assert rules["joint_99"]["known_kept_and_all_swaps_blocked"] == 2


def test_transfer_rejects_malformed_rows():
    with pytest.raises(ValueError, match="malformed transfer scores"):
        probe.transfer_stats([[1, 2, 3, 4, 5]])
