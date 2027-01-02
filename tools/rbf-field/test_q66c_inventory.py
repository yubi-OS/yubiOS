"""Q66c single-vector support replay and rejection boundary tests."""

import numpy as np
import pytest
import q66c_inventory as inventory
from q53_data import load
from ssm_weights import parts


def test_archived_rules():
    pilot = load(inventory.ROOT / "unknown-transfer.json")
    rows = [row + [0.0] for row in pilot["rows"]]
    result = inventory._decisions(rows)
    assert result["inventory"] == result["pair_99"]
    assert result["predicate_only"] == result["no_filter"]
    for name in inventory.PILOT:
        groups = pilot["rules"][name]["groups"]
        assert sum(result[name]) == sum(
            groups[k]["kept"] for k in ["familiar", "known", "unsupported"]
        )


def test_threshold_tie_and_missing_route():
    rows = [
        [1, 1, 1, 1, 1, 0.249],
        [1, 1, 1, 1, 1, 0.25],
        [1, 0, 1, 1, 1, 0.0],
        [0, 1, 1, 1, 1, 0.0],
    ]
    kept = inventory._decisions(rows)
    assert kept["predicate_only"] == [1, 0, 1, 0]
    assert kept["inventory"] == [1, 0, 0, 0]
    for invalid in [np.nan, np.inf]:
        rows[1][-1] = invalid
        with pytest.raises(ValueError):
            inventory._decisions(rows)


def test_one_query_isolation_and_recount(tmp_path):
    for name in ("event.npz", "roles.npz"):
        (tmp_path / name).write_bytes(parts(name)[0].read_bytes())
    rng = np.random.default_rng(66216)
    x = rng.normal(size=(4, 1024)).astype("<f4")
    record = inventory.evidence(tmp_path, x)
    alone = inventory.evidence(tmp_path, x[2:3])
    assert record["rows"][2] == alone["rows"][0]
    assert set(inventory.recount(record)) == set(inventory.RULES)
    for rule in inventory.RULES:
        assert record["passes"][rule][2] == alone["passes"][rule][0]
    record["passes"]["inventory"][2] ^= 1
    with pytest.raises(ValueError, match="decisions"):
        inventory.recount(record)
    with pytest.raises(ValueError, match="matrix"):
        inventory.evidence(tmp_path, x[0])
    with pytest.raises(ValueError, match="invalid vector"):
        inventory.evidence(tmp_path, x * 0)


def test_model_fingerprints():
    model = inventory.model()
    assert model["training"] == {"n": 5376, "unknown_verb": 128}
    assert model["penalty"] == 0.1 and model["cutoff"] == 0.25
