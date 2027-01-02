"""Audit controlled source receipts, multiplicities, and held-out verb probes."""

from collections import Counter
from hashlib import sha256

import pytest
import q66b_evaluate as panel
from q53_data import load

FRAME = {
    "actor": "Zane",
    "recipient": "Iris",
    "item": "maps",
    "count": 2,
    "verb": "lend",
    "day": "2030-01-02",
    "negative": False,
}


@pytest.mark.parametrize("state", ["conflict", "deferred"])
def test_no_empty_credit_on_hold(state):
    assert panel.measure([], [], state)["exact"] == 0
    assert panel.measure([], [], "empty")["exact"] == 1
    assert panel.measure([], [], "asserted", lost=1)["exact"] == 0


def test_extras_credit_and_date_multiplicity():
    f = FRAME
    g = dict(f, day="2030-01-04")
    c = panel.measure([f, g], [f, f], "asserted")
    assert (
        c["matched"]
        == c["mixed_extras"]
        == c["duplicate_extras"]
        == c["loss_time"]
        == 1
    )
    assert not c["exact"] and not c["joint"]
    assert c["projected"] and c["unsafe_docs"]
    c = panel.measure([f], [dict(f, negative=True)], "asserted")
    assert c["joint"] and c["loss_sign"] == 1 and not c["exact"]


def test_do_not_score_day_and_count_independently():
    f = FRAME
    g = dict(f, count=4, day="2030-01-04")
    c = panel.measure([f, g], [dict(f, count=4), dict(g, count=2)], "asserted")
    assert not c["joint"] and c["matched"] == 0


def test_reject_invalid_choices():
    with pytest.raises(ValueError, match="invalid assertion"):
        panel.unpack(["deferred", [[1]]])
    with pytest.raises(ValueError):
        panel.unpack(["asserted", [[1]]])
    with pytest.raises(ValueError, match="panel identity"):
        panel.score([{"id": "not_present"}], {"decisions": {}})


def test_reader_delivery():
    for arm in panel.ARMS:
        assert panel.deliver(arm, [FRAME]) == [FRAME]
    for known in panel.trial.EXTRA:
        f = dict(FRAME, verb=known, negative=True, day="unknown")
        assert panel.deliver("q66b", [f]) == [f]
    assert panel.deliver("q66b", [dict(FRAME, verb="unrenderable")]) == []


def test_resampling_uses_clusters_and_all_documents():
    def comparison(n):
        return {a: {"exact": int((a == "q66b") == n)} for a in panel.ARMS}

    case = [("a", comparison(True))] * 3 + [("b", comparison(False))]
    summary = panel.paired(case, "exact")
    assert summary["clusters"] == 2 and summary["documents"] == 4
    for result in summary["comparisons"].values():
        assert result == {"lower": -1.0, "advantage": 0.5, "pass": False}
    with pytest.raises(ValueError, match="empty endpoint"):
        panel.paired([], "exact")


def test_panel_receipt_and_decision():
    result = panel.run(panel.ROOT)
    groups = result["groups"]
    assert result["draws"] == 20000 and result["alpha"] == 0.05 / 12
    assert groups["all"] == result["direct"]
    assert groups["empty"]["q66b"]["deferred_empty"] == 736
    assert groups["safety"]["q66b"]["extras"] == 0
    assert groups["nonempty"]["q66b"]["exact"] == 2352
    assert groups["nonempty"]["revision"]["exact"] == 1515
    assert groups["nonempty"]["q65e"]["projected"] == 544
    assert groups["qualified"]["q66b"]["joint"] == 2096
    assert groups["external_verb"]["q66b"]["exact"] == 1136
    assert groups["external_people"]["q66b"]["exact"] == 1176
    assert all(result["controlled_only"].values())


def test_open_edits_and_vector_order(tmp_path):
    run = load(panel.ROOT / panel.OPEN)
    cases = panel.probes(load(panel.ROOT / "panel.json"))
    assert cases == run["cases"]
    assert len({r["text"] for r in cases}) == 128
    assert len(panel.UNLISTED) == 8
    for i in range(0, len(cases), 4):
        old, names, verbs, both = cases[i : i + 4]
        for first, second in ((old, verbs), (names, both)):
            x, y = first["text"].split(), second["text"].split()
            assert [j for j, (a, b) in enumerate(zip(x, y, strict=True)) if a != b] == [
                1
            ]
            assert second["fact"] == dict(first["fact"], verb=second["fact"]["verb"])
    assert Counter(r["regime"] for r in cases) == dict.fromkeys(
        ["known", "names", "verbs", "both"], 32
    )
    for k, v in run["groups"].items():
        q = v["q66b"]
        assert q["extras"] == 0
        assert q["misses"] == q["deferred"] == (32 if k in ("verbs", "both") else 0)
    panel.write_probes(tmp_path)
    assert (
        sha256((tmp_path / "open.json").read_bytes()).hexdigest()
        == "aad70c0cacdb1cc142587fd9caf97712fbeae7c088e66df5cce4a20f55874e7f"
    )
    assert (
        sha256((tmp_path / "open-labels.json").read_bytes()).hexdigest()
        == "86ba75f1abe767a9c6ec77b86ab654f73e2d1c672e288ad88178c4d7177ac62f"
    )
