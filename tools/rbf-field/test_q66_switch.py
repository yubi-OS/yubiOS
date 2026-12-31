"""Q66 single-vector controls, disjoint development, and scoring semantics."""

import json
import shutil
from zipfile import ZipFile

import numpy as np
import pytest
import ssm_weights
from q55b_generate import parse
from q66_switch import matrix, required
from q66_switch_run import (
    ARMS,
    FEATURES,
    add_stream,
    alternate,
    choose,
    compare,
    decode,
    head,
    participant_folds,
    probabilities,
    score,
    tally,
)


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    folder = tmp_path_factory.mktemp("q66")
    ssm_weights.install(folder / "weights")
    parts = ssm_weights.DATA / "q65e/inputs"
    with (folder / "kit.zip").open("wb") as kit:
        for p in sorted(parts.glob("ssm-q65e-inputs.zip.part-*")):
            with p.open("rb") as stream:
                shutil.copyfileobj(stream, kit)
    with ZipFile(folder / "kit.zip") as z:
        for f in ("query.f32", "cache.json", "cache.f32"):
            (folder / f).write_bytes(z.read(f))
    return folder


@pytest.mark.parametrize("policy", ["switch", "predicate"])
def test_decode_unverified_with_standard_kit(example, policy):
    result = decode(
        example / "query.f32",
        example / "weights",
        ssm_weights.DATA / "q66/switch-model.json",
        example / "cache.json",
        policy,
    )
    assert result["verified"] is result["selected"]["verified"] is False
    assert len(result["options"]) == 29
    assert result["selected"]["frame"] == parse(result["options"][7])


def test_train_excludes_each_held_participant():
    pairs = [("A", "B"), ("B", "E"), ("C", "D"), ("A", "B"), ("C", "F")]
    held = []
    for tr, ts in participant_folds(pairs):
        held.extend(ts)
        assert all(set(pairs[i]).isdisjoint(pairs[j]) for i in tr for j in ts)
    assert sorted(held) == list(range(len(pairs)))
    with pytest.raises(ValueError):
        list(participant_folds([("A", "B"), ("B", "C")]))


def test_same_role_predicate_replacement_requires_available_frame():
    wide = parse("Aria sent 3 maps to Hugo.")
    narrow = parse("Hugo gave 3 maps to Aria.")
    compatible = parse("Aria gave 3 maps to Hugo.")
    opts = [wide, narrow]
    assert alternate(opts, [0.2, 0.8], 1, 0, "switch") == 1
    assert alternate(opts, [0.2, 0.8], 1, 0, "predicate") == 0
    assert alternate([*opts, compatible], [0.2, 0.8, 0.1], 1, 0, "predicate") == 2


def test_mixed_disagreement_and_conservative_tie():
    x = np.zeros((3, len(FEATURES)))
    flat = head(x, np.arange(3))
    assert np.allclose(probabilities(flat, x), np.full((3, 3), 1 / 3))
    alternatives = {k: (7, x[0]) for k in ("switch", "predicate")}
    decisions = {"q65e_29": 17}
    idx, _ = choose(decisions, alternatives, dict.fromkeys(alternatives, flat))
    assert idx["switch"] == idx["predicate"] == 17
    flat["weights"][0][1] = 0.15
    idx, gain = choose(decisions, alternatives, dict.fromkeys(alternatives, flat))
    assert 0 < gain["switch"] < 0.10
    assert idx["switch"] == 7 and idx["predicate"] == 17


def test_new_cache_fails_on_reordering_and_bad_rows(tmp_path):
    m = [["a", "a"], ["a", "b", "c"]]
    assert set(required(m, {"a": True})) == {"b", "c"}
    (tmp_path / "needed.json").write_text('["c","b"]')
    with pytest.raises(ValueError, match="order"):
        add_stream(tmp_path, "needed", ["b", "c"], {})
    path = tmp_path / "needed.f32"
    np.zeros(1024, dtype="<f4").tofile(path)
    with pytest.raises(ValueError, match="row count"):
        matrix(path, 2)
    with pytest.raises(ValueError, match="coordinates"):
        matrix(path, 1)


def test_missing_route_counts_as_loss_of_coverage_and_time_never_guessed():
    text = "Aria sent 3 maps to Hugo."
    q = {"fact": parse(text), "block": "d1", "day": "2026-12-03"}
    trace = {key: {"second": q["fact"], "passive": q["fact"]} for key in ARMS}
    rows = [
        (q, [], {"indices": {}}, {}),
        (q, [text], {"indices": dict.fromkeys(ARMS, 0)}, trace),
    ]
    for stat in tally(rows)["arms"].values():
        assert stat["n"] == 2 and stat["qualified"] == 0
        assert stat["offered"] == stat["exact"] == stat["second"] == 1
        assert stat["delta_pp_95"] is None


def test_paired_cluster_interval():
    assert compare({"d1": [4, 0], "d2": [4, 0]}) == [0.0, 0.0]
    assert compare({"d1": [4, 4], "d2": [4, -4]}) == [-100.0, 100.0]


def test_sealed_trial_rejects_modified_picks_before_scoring(tmp_path):
    (tmp_path / "receipts.json").write_text(json.dumps({"files": {"picks.json": "x"}}))
    (tmp_path / "picks.json").write_text("[]")
    with pytest.raises(ValueError, match="changed vector trial file"):
        score(tmp_path)
