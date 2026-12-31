"""Q66b preflight controls. The diagnostic may withhold valid transfers."""

import json

import pytest
import q66_revision as revision
import q66b_scope as scope
from q66_source import asserted


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("Aria did not send 2 maps to Hugo before 2026-02-01.", "interval"),
        ("After 2026-02-01, Aria sent 2 maps to Hugo.", "interval"),
        ("Aria did not send 2 maps to Hugo at 10:00 on 2026-02-01.", "subday"),
        ("Aria did not send 2 maps to Hugo yesterday evening.", "subday"),
        ("Aria sent 2 maps to Hugo in February 2026.", "calendar_precision"),
        (
            "The clerk announced on 2026-02-01 that Aria sent 2 maps to Hugo.",
            "reporting",
        ),
        (
            "The shipment of 2 maps from Aria to Hugo was recorded on 2026-02-01.",
            "reporting",
        ),
        ("She sent 2 maps to Hugo.", "pronoun"),
        ("Aria sent 2 maps to them.", "pronoun"),
        (
            "The clerk did not confirm that Aria sent 2 maps to Hugo.",
            "negative_warrant",
        ),
        (
            "The shipment of 2 maps from Aria to Hugo was not verified.",
            "negative_warrant",
        ),
        ("No shipment of 2 maps from Aria to Hugo occurred.", "nominal_negation"),
        (
            "It is not the case that Aria sent 2 maps to Hugo and Tess gave 3 cards to Omar.",
            "negative_warrant",
        ),
        (
            "On 2026-02-01, Aria sent 2 maps to Hugo and Tess did not give 3 books to Omar.",
            "coordination",
        ),
        ("Aria sent 2 maps to Hugo on 2026-02-30.", "unresolved_day"),
        ("Aria sent 2 maps to Hugo yesterday.", "unresolved_day"),
        ("Aria did not send 2 maps to Hugo.", "unbounded_denial"),
        ("Aria sent 2 maps to Hugo on 2026-02-03 on 2026-02-04.", "multiple_dates"),
        ("Aria sent 2 maps to Hugo allegedly.", "outside_grammar"),
        ("Aria sent 2 maps to Hugo. " * 5, "input_bound"),
    ],
)
def test_withheld_means_no_evidence(text, reason):
    assert scope.extract(text) == {
        "deferred": True,
        "reason": reason,
        "events": [],
        "verified": False,
    }


@pytest.mark.parametrize(
    ("text", "sign", "day"),
    [
        ("Aria showed 2 maps to Hugo.", False, None),
        ("On 2026-02-01, Aria sent 2 maps to Hugo.", False, "2026-02-01"),
        ("2 maps were sent to Hugo by Aria on 2026-02-01.", False, "2026-02-01"),
        ("Aria did not send 2 maps to Hugo yesterday.", True, "2026-01-31"),
        (
            "The shipment of 2 maps from Aria to Hugo did not occur today.",
            True,
            "2026-02-01",
        ),
    ],
)
def test_preserves_licensed_transfers(text, sign, day):
    trace = scope.extract(text, anchor="2026-02-01")
    assert not trace["deferred"] and not trace["verified"]
    assert trace["events"] == revision.extract(text, anchor="2026-02-01")["events"]
    (f,) = asserted(trace)
    assert (f["negative"], f["day"]) == (sign, day)
    assert revision.decode(revision.encode(f)) == f


def test_scope_is_atomic_on_conflicts():
    positive = "Aria sent 2 maps to Hugo on 2026-02-01. "
    denial = "Aria did not send 2 maps to Hugo on 2026-02-01."
    trace = scope.extract(positive + denial)
    assert [e["status"] for e in trace["events"]] == ["conflict", "conflict"]
    assert not trace["deferred"] and not asserted(trace)
    assert not scope.extract(positive + denial.replace(" on ", " before "))["events"]


def test_false_deferral_is_not_success():
    text = "At 10:00 on 2026-02-01, Aria sent 2 maps to Hugo."
    (f,) = asserted(revision.extract(text))
    assert f["day"] == "2026-02-01"
    result = scope.measure(
        [
            {"text": text, "anchor": None, "facts": [f]},
            {"text": "Did Aria send 2 maps to Hugo?", "anchor": None, "facts": []},
        ]
    )
    assert result["lost_correct_nonempty"] == result["deferred_empty"] == 1
    assert result["answered"] == result["answered_exact"] == 0


@pytest.mark.parametrize("name", ["panel", "challenge"])
def test_development_coverage_accounting(name):
    result = scope.measure(json.loads((scope.DATA / f"{name}.json").read_text()))
    assert result["deferred"] + result["answered"] == result["documents"]
    assert sum(result["deferrals"].values()) == result["deferred"]
    assert 0 < result["answered_exact"] == result["answered"] < result["documents"]
    assert result["retained_matches"] <= result["revision_matched"]
