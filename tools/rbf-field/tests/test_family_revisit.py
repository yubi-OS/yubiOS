"""Independent checks of the OMN-268 family menus, assignments and return path."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import family_revisit as fr


@pytest.fixture(scope="module")
def book():
    return fr.old.load(fr.ROOT / "choices.json")


def test_disjoint_training_folds(book):
    fits = fr.old.load(fr.ROOT / "models.json")
    seen = set()
    with np.load(fr.ROOT / "fit.npz", allow_pickle=False) as data:
        for key, fit in fits.items():
            ids = fit["bank_indices"]
            assert not seen.intersection(ids)
            seen.update(ids)
            assert [book["reference_ids"][i] for i in ids] == fit["terms"]
            assert {book["reference_labels"][i] for i in ids} == set(fr.GROUPS[key])
            folds = fr.old.fold_ids(fit["terms"])
            assert folds.tolist() == fit["folds"]
            for j in range(5):
                count = int((folds == j).sum())
                assert count > 0
                for chart in fr.q18.CHARTS:
                    v = data[f"{key}_fold{j}_{chart}"]
                    assert v.shape == (count, len(folds) - count)
                    assert np.all(v.max(axis=1) == 0)
    assert seen == set(range(404))


@pytest.mark.parametrize("panel", ["properties", "field", "demo"])
def test_rebuild_choices_from_logits_without_labels(panel, book):
    data = book[panel]
    with np.load(fr.ROOT / "logits.npz", allow_pickle=False) as logits:
        names = book["channel"]["sent"]
        for key in fr.GROUPS:
            for i, menu in enumerate(data["menu"]):
                scores = logits[f"{key}_{panel}"][i]
                for arm, n in (("pair", 2), ("four", 4)):
                    best = max(menu[:n], key=lambda label: scores[names.index(label)])
                    assert data[key][arm][i] == best


def test_q19_shuffle_keeps_requests_and_changes_text(book):
    meta = fr.old.load(fr.paid.HERE / "manifest.json")["rows"]
    request = book["requests"]
    paired = request["combined"]["query"]
    assert len(set(paired)) == len(set(request["gap"]["query"])) == 44
    orders = set()
    for k in range(8):
        shuffle = request[f"shuffle{k}"]
        assert paired == shuffle["query"]
        assert sorted(shuffle["response"]) == sorted(paired)
        orders.add(tuple(shuffle["response"]))
        for q, r, j in zip(
            paired, shuffle["response"], shuffle["context"], strict=True
        ):
            assert meta[q]["sha256"] != meta[r]["sha256"]
            assert meta[r]["index"] == j
    assert len(orders) == 8


def test_unpaid_rows_unchanged_and_paid_union(book):
    reference = book["properties"]
    for queue, request in book["requests"].items():
        ids = request["query"]
        for key in fr.GROUPS:
            after = book[key][queue]
            for i, row in enumerate(reference["menu"]):
                if i in ids:
                    pos = ids.index(i)
                    fused = book["fused_menu"][queue][pos]
                    assert after["four"][i] in fused
                    union = row + fused
                    assert after["retain"][i] == union[after["retention_slot"][pos]]
                else:
                    assert after["native"][i] == reference[key]["native"][i]
                    assert (
                        after["four"][i]
                        == after["retain"][i]
                        == reference[key]["four"][i]
                    )


def test_delivery_errors_can_cancel():
    # One right preserved, one corrupted, one faithful mistake, one accidental correction.
    truth = np.asarray(list("AAAA"))
    offered = np.asarray([["A"], ["A"], ["B"], ["B"]])
    selected = np.asarray(list("AABB"))
    returned = np.asarray(list("ABBA"))
    row = fr.account(truth, offered, selected, returned)
    assert row["selected"] == row["delivered"] == row["faithful"] == 2
    assert (
        row["corrupted"]
        == row["accidental_outside_menu"]
        == row["faithful_error"]
        == row["preserved"]
        == 1
    )
    with pytest.raises(ValueError, match="outside"):
        fr.account(truth, offered, returned, returned)


def test_receiver_collision_and_original_generated_channel(book):
    summary = fr.old.load(fr.ROOT / "summary.json")
    lookup = dict(
        zip(book["channel"]["sent"], book["channel"]["returned"], strict=True)
    )
    assert lookup["Intangible"] == lookup["CreativeWork"] == "CreativeWork"
    panel = book["properties"]
    for group, fit in fr.GROUPS.items():
        held = [
            (answer, gold)
            for answer, gold in zip(panel[group]["four"], panel["truth"], strict=True)
            if gold not in fit
        ]
        s = summary["properties"][group]["held"]["four"]
        assert sum(lookup[x] == gold for x, gold in held) == s["delivered"]
        assert sum(lookup[x] == x for x, _ in held) == s["faithful"]
        assert sum(lookup[x] == gold == x for x, gold in held) == s["preserved"]
    demo = summary["generated"]
    assert (demo["native"]["preserved"], demo["native"]["accidental"]) == (5, 1)
    assert (demo["powered"]["preserved"], demo["powered"]["accidental"]) == (4, 0)


def test_unmodified_choice_wins_retention_ties():
    source = np.array([["Action", "Event"]])
    scores = np.ones((1, 2))
    choice, slot = fr.retain(source, scores, source[:, ::-1], scores)
    assert choice.tolist() == ["Action"] and slot.tolist() == [0]
