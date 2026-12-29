"""Synthetic aggregate checks only. No inference, histories or frozen panels."""

import json

import pytest
import q65c_mechanism as diag
from q65_run import Q65C

GOLD = {
    "actor": "private-A",
    "recipient": "private-B",
    "verb": "give",
    "negative": False,
}


def test_transitions_count_wrong_edits_and_keep_missing_denominator():
    bad = dict(GOLD, verb="lend")
    cases = [
        (bad, GOLD),
        (GOLD, bad),
        (bad, dict(GOLD, verb="sell")),
        (GOLD, GOLD),
        (None, None),
    ]
    rows, bank = [], {}
    for i, (old, new) in enumerate(cases):
        rows.append({"facts": [GOLD], "branches": {"whole": [i]}})
        bank[i] = {"frames": {"stock": old, "nine": new} if old else {}}
    report = diag._whole(rows, bank)
    assert report["n"] == 5 and report["missing"] == 1
    metrics = report["nine"]["stock"]
    assert (
        metrics["verb"]
        == metrics["exact"]
        == {"changed": 3, "repairs": 1, "losses": 1, "both_wrong": 2, "same_correct": 1}
    )
    for field in ("actor", "direction", "polarity"):
        assert metrics[field] == {
            "changed": 0,
            "repairs": 0,
            "losses": 0,
            "both_wrong": 1,
            "same_correct": 4,
        }


def test_report_uses_matched_widths_and_keeps_only_counts(monkeypatch, tmp_path):
    row = {"facts": [GOLD], "branches": {"whole": ["private-key"]}}
    frames = dict.fromkeys(Q65C.arms, GOLD)
    frames["nine"] = dict(GOLD, recipient="private-C")
    frames["q65b"] = dict(GOLD, negative=True)
    bank = {
        "private-key": {"frames": frames},
        "match": {"offered": [GOLD]},
        "miss": {"offered": []},
    }
    alarm = {
        "facts": [],
        "new_facts": [GOLD, GOLD],
        "branches": {"new": ["match", "miss"]},
    }
    rows = [row, alarm]

    def record(folder, *, trial):
        assert folder == tmp_path and trial == Q65C
        return rows, bank

    def groups(data, *, trial, folder):
        assert folder == tmp_path
        assert data is rows and trial == Q65C
        for name in (*diag.GROUPS, "request_clean", "agenda_clean"):
            if name != "clean":
                yield name, [row]
        yield "guard", [alarm]
        yield "empty", [dict(alarm, branches={"new": ["miss", "miss"]})]

    monkeypatch.setattr(diag.q65_score, "record", record)
    monkeypatch.setattr(diag.q65_score, "groups", groups)
    report = diag.run(tmp_path)
    saved = (tmp_path / "mechanism.json").read_text()
    assert json.loads(saved) == report and "private-" not in saved
    assert report["whole"]["clean"]["n"] == 2
    for block in report["whole"].values():
        assert set(block["nine"]) == {"q65b_nine", "q65_nine", "stock"}
        assert set(block["q65c"]) == {"q65b", "q65", "q56"}
        for metrics in block["nine"].values():
            assert metrics["actor"]["same_correct"] == block["n"]
            assert metrics["direction"]["losses"] == block["n"]
        assert block["q65c"]["q65b"]["polarity"]["repairs"] == block["n"]
        assert block["q65c"]["q56"]["exact"]["changed"] == 0
    assert report["source"]["guard"] == {
        "n": 1,
        "pre_menu": {"false_alarm": 1, "emitted": 2},
        "post_menu": {"false_alarm": 1, "emitted": 1},
    }
    assert report["source"]["empty"]["post_menu"] == {"false_alarm": 0, "emitted": 0}
    with pytest.raises(ValueError, match="without asserted events"):
        diag._source([row], bank)
