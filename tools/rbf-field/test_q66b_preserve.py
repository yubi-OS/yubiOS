"""Recount support bounds from the archived Q65e transfer diagnostic."""

import pytest
from q53_data import load
from q66b_preserve import ROOT, bounds, totals


def test_changed_support_bounds():
    assert bounds(8, 10, 4, 1) == {
        "previous": 8,
        "lost": [2, 4],
        "possible_exact": [4, 7],
    }
    assert bounds(8, 10, 4, 1, 3)["possible_exact"] == [5, 6]
    with pytest.raises(ValueError, match="impossible loss"):
        bounds(8, 10, 4, 1, 1)


@pytest.mark.parametrize("tag,after", [("primary", 1241), ("undated", 1211)])
def test_preservation_recount(tag, after):
    cells = load(ROOT / "preservation.json")[tag]
    for arm in ("nine", "q65e"):
        assert sum(d[arm]["n"] for d in cells.values()) == 1632
        assert sum(d[arm]["before_count"] for d in cells.values()) == 1627
        assert sum(d[arm]["after_count"] for d in cells.values()) == after
        for family, arms in cells.items():
            c = arms[arm]
            assert c["old_menu"] - c["removed"] + c["added"] == c["new_menu"]
            assert c["added"] == 0
            expected = bounds(
                totals(tag, family, arm),
                c["old_menu"],
                c["removed"],
                c["added"],
                c["lost"][0] if tag == "primary" else None,
            )
            assert all(c[k] == v for k, v in expected.items())
