"""OMN-272. Confirm grouping, locked calibration, evidence, readback and failures."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import followup_calibration as cal
import followup_calibration_evaluate as ev


def read(name):
    return json.loads((cal.ROOT / name).read_text())


@pytest.mark.parametrize("field", ["source", "credits", "excerpt", "participant"])
def test_reject_overlap(field):
    data = read("sources.json")
    train, held = data["calibration"][0], data["evaluation"][0]
    if field == "participant":
        held["sender"] = cal.pair(train)[1].upper()
    elif field == "credits":
        held["credits"].append(train["credits"][0].upper())
    else:
        held[field] = train[field]
    with pytest.raises(ValueError):
        cal.validate(data)


def test_no_one_row_switch_or_hidden_edits():
    data, model = cal.inputs()
    with pytest.raises(ValueError, match="insufficient"):
        cal.calibrate(data["calibration"][:1], model)
    fit = cal.calibrate(data["calibration"], model)
    cal.record("fit.json", fit)
    assert cal.sha(cal.ROOT / "fit.json") == ev.FIT_SHA
    assert fit["choice"] == 1.0 and fit["leave_one_out"] == [1.0] * 30
    assert len(fit["structures"]) == 12 and sum(fit["structures"].values()) == 360
    assert cal.select([1, 1, 1]) == 1.0
    assert cal.select([0, 1, 1]) == 0.0


def test_evaluation_replay(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["followup_calibration_evaluate.py"])
    ev.main()


def test_source_failures_and_shared_sign():
    results = read("scores.json")["panels"]["excerpt"]["original"]
    for head, selected in [
        ("occupancy", 2),
        ("half", 11),
        ("ridge", 11),
        ("frozen", 11),
    ]:
        r = results[head]
        assert r["reports"] == 12 and r["offered"] == r["faithful"] == 11
        assert r["abstain"] == 1 and r["accidental"] == 0
        assert r["selected"] == r["delivered"] == selected
        assert r["faithful_wrong"] == r["direction_loss"] == 11 - selected
    assert results["vs_occupancy"]["delivered"] == {"repairs": 9, "harms": 0}
    received = [
        row["direct"][0]
        for row in read("choices.json")["by_panel"]["excerpt"]["original"].values()
        if " received " in row["direct"][0]["input"]
    ]
    assert len(received) == 9 and len({r["evidence"] for r in received}) == 1
    assert all(r["margin"][0][0] > 0 > r["margin"][2][0] for r in received)


def test_slot_failures():
    results = read("scores.json")["panels"]
    for key, hits in [
        ("baseline", 12),
        ("name", 11),
        ("amount", 12),
        ("modifier", 12),
        ("events", 12),
    ]:
        old, new = results[key]["original"]["frozen"], results[key]["adapter"]["frozen"]
        assert old["offered"] == (12 if key == "baseline" else 0)
        assert new["offered"] == new["selected"] == new["delivered"] == hits
        assert results[key]["adapter"]["vs_original"]["delivered"]["harms"] == 0
    assert results["modifier"]["original"]["frozen"]["faithful_wrong"] == 12
    assert ev.adapt("Cal sent one book to him.")[1] == {}


def test_duplicate_events_and_negative_indices():
    a, b = ev.fact("A", "B", "book"), ev.fact("B", "A", "book")
    assert ev.reachable([[a, b], [a]], [a, b])
    assert not ev.reachable([[a, b], [b]], [a, a])
    assert not ev.reachable([[a]], [a, a])
    with pytest.raises(ValueError, match="invalid selection"):
        ev.selected([{"index": [-1], "options": [a]}], 0)
    mismatched = deepcopy(read("choices.json"))
    with pytest.raises(ValueError, match="unmatched"):
        ev.paired(mismatched["by_panel"]["excerpt"]["original"], {})


def test_composition_can_flip_head():
    curve = ev.sensitivity(read("fit.json"))
    cal.record("sensitivity.json", curve)
    assert curve["post_score_only"]
    for share, expected in [(0, 0), (0.06, 0.5), (1 / 3, 1)]:
        loss = [
            (1 - share) * a + share * r
            for a, r in zip(curve["nonreceipt"], curve["receipt"], strict=True)
        ]
        assert cal.select(loss) == expected
