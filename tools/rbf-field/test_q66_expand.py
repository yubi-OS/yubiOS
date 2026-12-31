"""Offline controls for post-hoc Q66 predicate expansion."""

import numpy as np
import pytest
from q53_data import load, save
from q55_frames import PAST
from q55b_generate import phrase
from q66_expand import VERBS, caption, decide, evaluate, score

FRAME = {
    "actor": "Iris",
    "recipient": "Zane",
    "verb": "send",
    "count": 3,
    "item": "stamps",
    "negative": False,
}


@pytest.mark.parametrize("negative", [False, True])
def test_conserve_all_fields_and_old_keys(negative):
    f = {**FRAME, "negative": negative}
    assert tuple(PAST) == VERBS[:6]
    for v in PAST:
        assert caption(f, v) == phrase({**f, "verb": v})
    past = (
        "couriered",
        "dispatched",
        "donated",
        "forwarded",
        "delivered",
        "transferred",
        "shipped",
        "passed on",
    )
    for v, action in zip(VERBS[6:], past, strict=True):
        form = f"did not {v}" if negative else action
        assert caption(f, v) == f"Iris {form} 3 stamps to Zane."


def test_normalized_selection_and_missing_routes():
    menu = [caption(FRAME, v) for v in VERBS]
    eye = np.eye(14, 1024, dtype="<f4")
    bank = dict(zip(menu, eye, strict=True))
    row = eye[1] + 2 * eye[10]
    bank[menu[1]] = eye[1] * 40
    assert decide(row, menu, bank) == [1, 10]
    assert decide(row, [], bank) == [None, None]
    assert decide(eye[1] + eye[10], menu, bank) == [1, 1]
    with pytest.raises(ValueError, match="incomplete"):
        decide(row, menu[:-1], bank)
    with pytest.raises(ValueError, match="invalid vector"):
        decide(np.zeros_like(row), menu, bank)


def test_scoring_preserves_non_verb_errors_and_counts_regressions():
    other = {**FRAME, "verb": "courier"}
    gold = [{"group": "new", "fact": f} for f in (FRAME, other, other, other)]
    rows = [FRAME, FRAME, {**FRAME, "recipient": "Pam"}, None]
    r = evaluate(rows, [[0, 6], [0, 6], [0, 6], [None, None]], gold)["new"]
    assert r["active6"]["n"] == 4 and r["active6"]["routed"] == 3
    assert r["active6"]["offered"] == 1
    assert r["active14"]["offered"] == 2 and r["active14"]["verb"] == 2
    assert r["active14"]["exact"] == r["active14"]["qualified"] == 1
    assert r["active14"]["repair_vs_six"] == r["active14"]["repairs"] == 1
    assert r["active14"]["loss_vs_six"] == r["active14"]["losses"] == 1
    with pytest.raises(ValueError, match="invalid expanded index"):
        evaluate([FRAME], [[6, 6]], gold[:1])


def test_score_keeps_index_choices_label_blind_and_unqualified(tmp_path):
    menu = [caption(FRAME, v) for v in VERBS]
    save(tmp_path / "expand.json", menu)
    save(tmp_path / "receipts.json", {})
    eye = np.eye(14, 1024, dtype="<f4")
    eye.tofile(tmp_path / "expand.f32")
    (eye[3] + 2 * eye[13]).tofile(tmp_path / "sources.f32")
    for v in ("pass on", "give"):
        save(
            tmp_path / "gold.json",
            [{"group": "dated", "fact": {**FRAME, "verb": v}, "day": "2026-11-01"}],
        )
        score(tmp_path, [FRAME], [menu], {}, menu, {})
        out = load(tmp_path / "expanded.json")
        assert out["indices"] == [[3, 13]]
        assert out["groups"]["dated"]["active14"]["exact"] == int(v == "pass on")
        assert out["groups"]["dated"]["active14"]["qualified"] == 0
    with pytest.raises(ValueError, match="key order"):
        score(tmp_path, [FRAME], [menu], {}, menu[::-1], {})
