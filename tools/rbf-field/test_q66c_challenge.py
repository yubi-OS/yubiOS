"""Independent challenge integrity and scorer controls."""

from collections import Counter
from datetime import date

import q66b_reader
from q66c_challenge import FIELDS, compare, panel


def test_fixed_panel():
    rows = panel()
    assert (
        len({r["id"] for r in rows})
        == len({r["text"] for r in rows})
        == len(rows)
        == 60
    )
    assert Counter(Counter(r["family"] for r in rows).values()) == {3: 20}
    assert Counter(r["target"] for r in rows) == {
        "asserted": 43,
        "empty": 3,
        "defer": 14,
    }
    facts = [f for r in rows for f in r["facts"]]
    assert len(facts) == 88
    assert all(set(f) == set(FIELDS) for f in facts)
    assert all(bool(r["facts"]) == (r["target"] == "asserted") for r in rows)
    assert {f["day"] for f in facts if f["day"] in (None, "unknown")} == {
        None,
        "unknown",
    }
    for f in facts:
        if f["day"] not in (None, "unknown"):
            date.fromisoformat(f["day"])


def test_partial_answer_and_repeated_claim():
    r = panel()[0]
    a, b = r["facts"]

    def outcome(frames):
        return compare(
            r,
            {"events": [{"status": "asserted", "frame": f} for f in frames]},
            q66b_reader,
        )

    assert outcome([b, a])["exact"]
    assert outcome([a])["misses"] == 1
    assert outcome([a, b, a])["mixed_extras"] == 1
    wrong = outcome([a, dict(b, actor=b["recipient"], recipient=b["actor"])])
    assert wrong["unsafe"] == wrong["matched"] == 1
    assert not wrong["exact"]


def test_no_decision_differs_from_an_empty_report():
    r = panel()[2]
    assert r["target"] == "defer"
    obs = compare(r, {"events": [], "deferred": False}, q66b_reader)
    assert obs["safe_withholding"] and not obs["exact"]
    assert compare(r, {"events": [], "deferred": True}, q66b_reader)["defer_exact"]


def test_frozen_challenge_replay():
    import json

    from q66c_challenge import ROOT, replay

    result = replay()
    assert result == json.loads((ROOT / "challenge-results.json").read_text())
    for stats in result["totals"].values():
        assert stats["targets"] == stats["matched"] + stats["misses"] == 88
        assert stats["returned"] == stats["matched"] + stats["extras"]
        assert (
            stats["exact"]
            == stats["nonempty_exact"] + stats["empty_exact"] + stats["defer_exact"]
        )
