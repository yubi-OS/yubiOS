"""Synthetic metadata unit tests. No fixture represents a human evaluation."""

import hashlib
import json

import pytest
from q55_frames import PAST, PEOPLE
from q66_holdout import (
    ROOT,
    SPLITS,
    STAGES,
    guard,
    historical_guard,
    planned_tail,
    preservation,
    unique,
    zero_error_size,
)


def row(key):
    return {
        "id": key,
        "origin": "human",
        "authors": [key + " author"],
        "names": [key + " left", key + " right"],
        "verbs": [key + " verb"],
        "cluster": key + " cluster",
        "variant": key + " family",
        "template": key + " syntax",
        "text_sha256": hashlib.sha256(key.encode()).hexdigest(),
    }


@pytest.fixture
def manifest():
    doc = {s: [row(s)] for s in SPLITS}
    doc["stages"] = {stage: ["train"] for stage in STAGES}
    doc["stages"]["inventory"].append("calibration")
    return doc


def test_disjoint_fixture_and_explicit_absence(manifest):
    assert guard(manifest) == dict.fromkeys(SPLITS, 1)
    manifest["test"].append(dict(row("empty"), names="absent", verbs="absent"))
    assert guard(manifest)["test"] == 2


@pytest.mark.parametrize(
    "field",
    [
        "id",
        "authors",
        "names",
        "verbs",
        "cluster",
        "variant",
        "template",
        "text_sha256",
    ],
)
def test_cross_partition_collision(manifest, field):
    for a, b in (
        ("train", "calibration"),
        ("train", "test"),
        ("calibration", "replication"),
        ("test", "replication"),
    ):
        old = manifest[b][0][field]
        other = manifest[a][0][field]
        manifest[b][0][field] = (
            [other[0].upper(), old[-1]] if field == "names" else other
        )
        with pytest.raises(ValueError, match=field):
            guard(manifest)
        manifest[b][0][field] = old


def test_reversed_dyad_is_still_exposed(manifest):
    manifest["test"][0]["names"] = manifest["train"][0]["names"][::-1]
    with pytest.raises(ValueError, match="pairs"):
        guard(manifest)


def test_partial_record_and_cluster_break(manifest):
    copy = row("copy")
    manifest["test"].append(copy)
    copy["variant"] = manifest["test"][0]["variant"]
    with pytest.raises(ValueError, match="broken variant"):
        guard(manifest)
    del copy["authors"]
    with pytest.raises(ValueError, match="missing"):
        guard(manifest)
    with pytest.raises(ValueError, match="duplicate JSON"):
        json.loads('{"a":1,"a":2}', object_pairs_hook=unique)


def test_no_missing_stages_or_test_training(manifest):
    for stage in STAGES:
        used = manifest["stages"].pop(stage)
        with pytest.raises(ValueError, match="missing stage"):
            guard(manifest)
        manifest["stages"][stage] = ["replication"]
        with pytest.raises(ValueError, match="evaluation"):
            guard(manifest)
        manifest["stages"][stage] = used
    manifest["test"][0]["origin"] = "controlled"
    with pytest.raises(ValueError, match="human test"):
        guard(manifest)


def test_archived_q66c_is_not_disjoint():
    with pytest.raises(ValueError, match="dyads=64"):
        historical_guard()


def test_vocabulary_probe_cells_and_unsupported_issues():
    trial = ROOT / "q66c/trial"
    rows = json.loads((trial / "open-gold.json").read_text())
    scores = json.loads((trial / "scores.json").read_text())["coverage"]["inventory"]
    cells = {
        "known": (0, False),
        "one": (1, False),
        "names": (2, False),
        "verbs": (0, True),
        "both": (2, True),
    }
    assert len(rows) == 160
    for cell, (unknown_names, unknown_action) in cells.items():
        group = [r for r in rows if r["kind"] == cell]
        assert {r["block"] for r in group} == set(range(32))
        for r in group:
            f = r["fact"]
            assert (
                sum(f[name] not in PEOPLE for name in ("actor", "recipient"))
                == unknown_names
            )
            assert (r["action"] not in PAST.values()) == unknown_action
        if cell != "known":
            assert (
                scores[cell]["incorrect"]
                == scores[cell]["issued"]
                == (20 if cell == "verbs" else 0)
            )


def test_exact_dyad_recount_and_planning():
    table = preservation()
    assert len(table) == 16
    assert all(r["mass"] == 2**64 for r in table.values())
    assert table["request_stock_clean"]["mean_total"] == 18
    assert zero_error_size(0.01, 0.05) == 299
    assert zero_error_size(0.01, planned_tail(1, 1)) == 546
    assert sum(12 * planned_tail(i, 4) for i in range(1, 5)) == pytest.approx(0.05)
    with pytest.raises(ValueError, match="unbudgeted"):
        planned_tail(5, 4)


def test_paired_bounds_require_all_endpoints_and_recompute_ratios():
    from q66_holdout import ENDPOINTS, paired_bounds

    group = {
        key: [[[3, 4], [1, 4], [3, 4]], [[6, 8], [2, 8], [6, 8]]] for key in ENDPOINTS
    }
    group["vector"][1] = [[7, 8], [3, 8], [7, 8]]
    assert paired_bounds([group], 1, 2, 42) == {key: [0.5, 0.0] for key in ENDPOINTS}
    with pytest.raises(ValueError, match="incomplete endpoints"):
        paired_bounds([{"clock": group["clock"]}], 1, 2, 42)
    group["prose_a"][1][2] = [0, 0]
    with pytest.raises(ValueError, match="missing denominator"):
        paired_bounds([group], 1, 2, 42)
