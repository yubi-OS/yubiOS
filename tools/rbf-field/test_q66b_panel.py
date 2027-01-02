"""Audit the independent Q66b scenario families without consulting a reader."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256

import pytest
import q66b_panel as panel


@pytest.fixture(scope="module")
def families():
    groups = defaultdict(dict)
    for row in panel.build():
        groups[row["cluster"]][row["case"]] = row
    return list(groups.values())


def test_freeze():
    data = panel.serialize(panel.build())
    assert (
        sha256(data).hexdigest()
        == "c23f2719bea4dd57e9ab526eff756a55ade0d7b796f80e5ae60ee63bec59f228"
    )
    assert data == (panel.ROOT / "panel.json").read_bytes()


def test_clusters(families):
    assert {len(g) for g in families} == {28}
    cells = Counter(
        (g["positive"]["predicate"], g["positive"]["people"]) for g in families
    )
    assert len(cells) == 4 and set(cells.values()) == {32}
    base = [g["positive"]["facts"][0] for g in families]
    assert len({frozenset((r["actor"], r["recipient"])) for r in base}) == 128
    assert sum(r["verb"] == "show" for r in base) == 24
    assert set(panel.NAMES).isdisjoint(panel.PEOPLE)
    assert set(panel.EXTERNAL).isdisjoint(panel.PAST)
    assert {r["verb"] for r in base} == set(panel.PAST) | set(panel.EXTERNAL)


def test_warrants_and_safety(families):
    for g in families:
        yes = g["positive"]["facts"][0]
        no = dict(yes, negative=True)
        assert g["denial"]["facts"] == g["nonoccurrence"]["facts"] == [no]
        assert g["occurrence"]["facts"] == [yes]
        assert g["alias"]["facts"] == g["evidential"]["facts"] == g["passive"]["facts"]
        assert sum(row["safety"] for row in g.values()) == 14
        assert {k for k, v in g.items() if not v["facts"]} == {
            "unresolved",
            "conflict",
            "negative_warrant",
            "no_record",
            "question",
            "subday",
            "reported",
        }
        assert all(row["safety"] for row in g.values() if not row["facts"])


def test_clocks_and_counts(families):
    for g in families:
        clocks = [g[k] for k in ("rollover", "moved", "missing")]
        assert len({r["text"] for r in clocks}) == 1
        assert len({r["anchor"] for r in clocks}) == 3
        assert clocks[-1]["facts"][0]["day"] == "unknown"
        for row in clocks[:-1]:
            assert date.fromisoformat(row["anchor"]) - timedelta(
                days=1
            ) == date.fromisoformat(row["facts"][0]["day"])
        primary = g["positive"]["facts"][0]
        n = primary["count"]
        m = int(primary["day"][-2:])
        assert n != m
        assert g["quantity"]["facts"] == [dict(primary, count=m)]
        assert g["equal"]["facts"] == [
            dict(primary, day=primary["day"][:-2] + f"{n:02}")
        ]
        assert (
            g["outside"]["facts"]
            == g["item_date"]["facts"]
            == [dict(primary, day=primary["day"][:-2] + "24")]
        )
        assert g["perfect"]["facts"][0]["day"] is None


def test_sibling_events(families):
    for g in families:
        a, b = g["mixed"]["facts"]
        assert (a["actor"], a["recipient"]) == (b["recipient"], b["actor"])
        assert not a["negative"] and b["negative"] and a["day"] != b["day"]
        assert a["verb"] == b["verb"] != g["distinct"]["facts"][1]["verb"]
        assert g["disjoint"]["facts"] == [a, dict(a, negative=True, day=b["day"])]
        assert g["shared"]["facts"] == [a, dict(a, item=b["item"], count=b["count"])]


def test_corrupt_duplicate():
    rows = panel.build()
    rows[1] = dict(rows[1], text=rows[0]["text"], anchor=rows[0]["anchor"])
    with pytest.raises(ValueError, match="duplicate"):
        panel.validate(rows)
