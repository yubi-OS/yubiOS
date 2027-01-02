"""Local checks that the diagnostic cannot introduce an unavailable frame."""

import pytest
from q65c_constraints import guarded, projected, withhold

A = {"actor": "June", "recipient": "Kai", "verb": "show", "negative": True}
B = {"actor": "Kai", "recipient": "June", "verb": "give", "negative": False}
C = dict(A, actor="Kai", recipient="June")


def test_only_project_if_offered():
    assert projected(A, B, 0.5, [A, B, C]) == C
    assert projected(A, B, 0.5, [A, B]) == B
    assert projected(A, B, 0.49, [A, B, C]) == A
    assert guarded(A, C, 0.5) == C
    assert guarded(None, B, 0.9) is None
    with pytest.raises(ValueError):
        guarded(A, B, float("nan"))


def test_local_attribution_is_not_a_whole_report_veto():
    text = "He thinks June gave Kai two keys. Omar sold Kai four maps."
    events = [
        {"span": [text.index(name), text.index(name) + len(name)]}
        for name in ("June", "Omar")
    ]
    assert withhold(text, events) == [True, False]
    assert withhold(text, []) == []
