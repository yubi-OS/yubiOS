"""Post-evaluation guard regression tests. No vector inputs or new reports."""

import json
from pathlib import Path

import pytest
import q65_caution as caution
import q65_source as original


@pytest.fixture(scope="module")
def model():
    return caution.fit()


def _scopes(model, text):
    frozen = original.infer(model, text)
    revised = caution.infer(model, text)
    for a, b in zip(frozen, revised, strict=True):
        assert b == a or (a["scope"] == "asserted" and b == {**a, "scope": "defer"})
    return [m["scope"] for m in revised]


@pytest.mark.parametrize(
    "hedge",
    [
        "For all anyone knows,",
        "As far as I know,",
        "To the best of my knowledge,",
        "In all probability,",
        "My best guess is that",
        "I'm guessing",
        "We suspect that",
        "There is a chance, however slight, that",
        "There's a reasonable chance that",
        "There is some chance",
        "The odds are",
        "There is a risk that",
        "The probability is high that",
        "It is plausible",
        "It isn't certain whether",
        "This is only speculation, but",
        "A plausible interpretation is that",
        "It seems that",
        "I'm not sure that",
        "It is not impossible that",
    ],
)
def test_uncertainty_does_not_select_a_polarity(model, hedge):
    for clause in ("Hugo gave Cleo 9 photos.", "Hugo didn't give Cleo 9 photos."):
        assert _scopes(model, f"{hedge} {clause}") == ["defer"]


@pytest.mark.parametrize(
    "text",
    [
        "Hugo gave Cleo 9 photos, as far as we know.",
        "Hugo gave Cleo 9 photos, I guess.",
        "By noon Hugo, for all we know, gave Cleo 9 photos.",
        "Cleo was presumably given 9 photos by Hugo.",
        "Hugo did not give Cleo 9 photos, for all we know.",
        "That Hugo gave Cleo 9 photos is plausible.",
    ],
)
def test_scope_inside_and_after(model, text):
    assert _scopes(model, text) == ["defer"]


@pytest.mark.parametrize(
    "text",
    [
        "Hugo gave Cleo 9 photos by chance.",
        "By chance, Hugo gave Cleo 9 photos.",
        "Hugo gave Cleo 9 photos at a game of chance.",
        "At the first chance, Hugo gave Cleo 9 photos.",
        "We know that Hugo gave Cleo 9 photos.",
        "There was a chance of rain. Hugo gave Cleo 9 photos.",
        "There is a chance of rain, but Hugo did not give Cleo 9 photos.",
        "There was a chance of rain, so Hugo gave Cleo 9 photos.",
        "For all I know, the train stopped, but Hugo gave Cleo 9 photos.",
        "Hugo gave Cleo 9 photos, and it presumably rained.",
    ],
)
def test_unrelated_uncertainty_does_not_veto(model, text):
    assert _scopes(model, text) == ["asserted"]


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "Hugo gave Cleo 9 photos, but there's a chance that Omar sold Tess 5 books.",
            ["asserted", "defer"],
        ),
        (
            "There is a chance that Omar sold Tess 5 books. Hugo gave Cleo 9 photos.",
            ["defer", "asserted"],
        ),
        (
            "For all we know, Hugo gave Cleo 9 photos, but Omar sold Tess 5 books.",
            ["defer", "asserted"],
        ),
        (
            "For all I know, Hugo gave Cleo 9 photos and Omar sold Tess 5 books.",
            ["defer", "defer"],
        ),
        (
            "For all I know, Hugo gave Cleo 9 photos, and we confirmed that Omar sold Tess 5 books.",
            ["defer", "asserted"],
        ),
    ],
)
def test_coordination(model, text, expected):
    assert _scopes(model, text) == expected


def test_legacy_trace_invariants(model):
    # These two Q65 errors motivated the change. This is development evidence.
    for name in ("q64b_prose", "q64b_stress", "q65_prose"):
        rows = json.loads(Path(__file__).with_name(name + ".json").read_text())
        changed = []
        for row in rows:
            prior = original.infer(model, row["text"])
            scopes = _scopes(model, row["text"])
            if [m["scope"] for m in prior] != scopes:
                changed.append(row["id"])
        assert changed == (["u114", "u120"] if name == "q65_prose" else [])
