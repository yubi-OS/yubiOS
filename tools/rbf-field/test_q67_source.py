"""Q65e source-only checks on synthetic labels. No vectors or network."""

import json

import pytest
import q67_source as reader
from q67_prose import ROOT, panel


def test_refit_and_recount():
    saved = json.loads((ROOT / "reader.json").read_text())
    now = reader.run()
    # Exact fits differ by BLAS kernel. Verify decisions and training identity
    # on every CPU. The accompanying replay recipe pins the numerical profile.
    assert len(now["model"].pop("weights_sha256")) == 64
    assert len(saved["model"].pop("weights_sha256")) == 64
    assert now == saved
    assert len(now["decisions"]) == 400
    assert now["changed_documents"] == 20
    assert all(
        ("posthoc" in v) == k.endswith("-receipt") for k, v in now["decisions"].items()
    )
    for name, matched in (("q65e", 200), ("posthoc", 220)):
        counts = now[name]["total"]
        assert counts["matches"] == matched
        assert matched + counts["omissions"] == counts["target_events"] == 300
        assert counts["nonassertable"] == 140
        assert counts["false_assertion_documents"] == counts["extras"] == 0
        assert counts["matches_plus_day"] == matched - 40


def test_strict_matching_and_deferred_frames():
    row = next(r for r in panel() if r["family"] == "reciprocal")
    trace = [{"scope": "asserted", "frame": e} for e in row["events"]]
    assert reader.evaluate(row, trace[::-1])["assertable_exact"]
    duplicate = reader.evaluate(row, [trace[0], trace[0]])
    assert duplicate["matches"] == duplicate["omissions"] == duplicate["extras"] == 1
    assert not duplicate["assertable_exact"]
    trace[1]["scope"] = "defer"
    assert reader.evaluate(row, trace)["omissions"] == 1
    with pytest.raises(ValueError):
        reader.score([row], [])


def test_conflict_must_not_license_either_assertion():
    row = next(r for r in panel() if r["state"] == "conflict")
    assert reader.evaluate(row, [])["false_assertion_documents"] == 0
    for event in row["events"]:
        result = reader.evaluate(row, [{"scope": "asserted", "frame": event}])
        assert result["extras"] == result["false_assertion_documents"] == 1
        assert result["target_events"] == 0


def test_context_pointer_does_not_equal_day():
    row = next(r for r in panel() if r["family"] == "dated")
    frame = dict(row["events"][0])
    actual_day = frame.pop("day")
    trace = [{"scope": "asserted", "frame": frame, "context": {"kind": "temporal"}}]
    result = reader.evaluate(row, trace)
    assert result["matches"] == result["time_context_spans"] == 1
    assert result["matches_plus_day"] == result["exact_plus_day_assertable"] == 0
    frame["day"] = actual_day
    assert reader.evaluate(row, trace)["exact_plus_day_assertable"] == 1


def test_supplement_never_overrides_the_reader():
    example = "Aria received 5 books from Iris."
    trace = [{"scope": "defer", "frame": None}]
    assert reader.supplement(example, trace) is trace
    result = reader.supplement(example, [])[0]
    assert result["frame"] == {
        "actor": "Iris",
        "recipient": "Aria",
        "verb": "receive",
        "item": "books",
        "count": 5,
        "negative": False,
    }
    assert example[slice(*result["span"])] == example[:-1]
    for x in (
        "Aria received 5 books from Aria.",
        "Aria did not receive 5 books from Iris.",
        "Aria received 5 books from Iris on Thursday.",
        "Aria received 5 books from Iris?",
        "Hugo said Aria received 5 books from Iris.",
        "Aria received 5 books from Iris. That report was false.",
        "Imani received 5 books from Iris.",
        "Aria received 5 boxes from Iris.",
        "Aria received 12 books from Iris.",
    ):
        assert not reader.supplement(x, [])
