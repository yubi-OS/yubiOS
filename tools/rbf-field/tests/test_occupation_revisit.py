"""Guard the separation of support, recognition and faithful delivery."""

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import occupation_check as verify
import occupation_score as score


def test_accidental_repair_can_exceed_the_sender_ceiling():
    # All five outcomes, including a repair when the sender could never be right.
    y = np.array([0, 1, 2, 1, 0])
    opts = np.array([[0, 1], [1, 2], [0, 1], [0, 1], [1, 2]])
    pick = np.array([0, 1, 1, 0, 2])
    book = score.ledger(y, opts, pick, np.array([0, 2, 2]))
    assert book["kept"].tolist() == [True, False, False, False, False]
    assert book["missed"].sum() == book["accidental"].sum() == 1
    assert book["outsideMenu"].sum() == book["corrupt"].sum() == 1
    assert book["returned"].sum() == 2
    assert book["faithfulError"].sum() == 2


def test_illegal_winner_rejected_even_if_correct():
    with pytest.raises(ValueError, match="outside"):
        score.ledger(np.array([2]), np.array([[0, 1]]), np.array([2]), np.arange(3))


def test_net_benefit_charges_every_answer():
    before = np.array([False, True, False, True])
    after = np.array([True, False, True, True])
    assert score.compare(before, after, 16) == {
        "repair": 2,
        "harm": 1,
        "net": 1,
        "per100": 6.25,
        "utilityChange": 0.92,
    }


@pytest.mark.parametrize("panel", score.PANELS)
@pytest.mark.parametrize("version", ["old", "new"])
def test_recount_all_arms(panel, version):
    scores = verify.read(score.ROOT / "scores.json")[panel][version]
    bank = verify.read(score.ROOT / "model.json")
    ref = verify.read(score.ROOT / "lock.json")["split"]
    labels = verify.read(score.DATA / "repair/occupations.json")["rows"]
    with gzip.open(score.ROOT / "choices.json.gz") as f:
        rows = json.load(f)[panel]
    assert [r["id"] for r in rows] == ref[panel]
    n = len(rows)
    assert scores["slotsPerBuyer"] == 4 * n
    for channel, table in bank["receiver"].items():
        for key, a in scores[channel]["arms"].items():
            hit = kept = faithful = final = reachable = 0
            for row in rows:
                gold = bank["classes"].index(labels[row["id"]][0][:2])
                if key == "title":
                    chosen = int(np.argmax(row["prior"]))
                    menu = [chosen]
                else:
                    buyer, reader = key.split(".")
                    trace = row[version][buyer]
                    chosen = trace["select"][reader]
                    menu = trace["winners"][: 4 if reader in score.PAIRED else 16]
                returned = table["winner"][chosen]
                assert chosen in menu
                reachable += gold in menu
                hit += chosen == gold
                kept += returned == chosen == gold
                faithful += returned == chosen
                final += returned == gold
            assert [reachable, hit, kept, faithful, final] == [
                a[k] for k in ("reachable", "selected", "kept", "faithful", "returned")
            ]
            assert n == (n - reachable) + a["missed"] + a["corrupt"] + kept
            assert final == kept + a["accidental"]
            assert faithful == kept + a["faithfulError"]
            assert kept <= a["transmissible"] <= reachable
