"""Synthetic corruption, denominator and exact tail checks for the Q65 audit."""

import json
from hashlib import sha256
from itertools import product

import pytest
import q65_recount as audit

FACT = {
    "actor": "Aria",
    "recipient": "Zane",
    "count": 5,
    "item": "coins",
    "verb": "show",
    "negative": False,
}


def test_zero_blocks_retain_sign_mass_and_tails_include_ties():
    differences = [4, -1, 1, 0] + [0] * 12
    changes = [
        (block, int(delta < 0 and j < -delta), int(delta > 0 and j < delta))
        for block, delta in enumerate(differences)
        for j in range(4)
    ]
    out = audit._paired(changes, 4)
    assert (
        out["two_sided"]
        == sum(abs(4 * a - b + c) >= 4 for a, b, c in product((-1, 1), repeat=3)) / 8
    )
    assert [out[f] for f in ("n", "before", "after", "repairs", "losses", "gain")] == [
        64,
        1,
        5,
        5,
        1,
        4,
    ]
    assert not out["pass_gain"]
    with pytest.raises(ValueError, match="block"):
        audit._paired(changes[:-1], 4)


def test_reader_indices_are_local_to_their_width():
    frames = [
        dict(FACT, actor=a, recipient=b, verb=v, negative=sign)
        for (a, b), v, sign in product(
            [("Aria", "Zane"), ("Zane", "Aria")],
            ("send", "lend", "show", "give", "mail", "sell"),
            (True, False),
        )
    ]
    bank = frames + frames[:5]
    menu = list(reversed(range(29)))
    picks = [0, 28, 0, 0, 0, 0, 8, 27]
    _, selected = audit._selected(menu, picks, bank)
    assert audit._selected(menu, picks, bank + [None])[1] == selected
    with pytest.raises(ValueError, match="unrecognized caption"):
        audit._selected([29] + menu[1:], picks, bank + [None])
    assert selected["q65"] == bank[1]
    assert selected["stock"] == bank[28]
    for arm, bad in (
        ("stock", 9),
        ("nine", 9),
        ("q65", 29),
        ("q56", -1),
        ("wide", True),
    ):
        corrupt = list(picks)
        corrupt[audit.ARMS.index(arm)] = bad
        with pytest.raises(ValueError, match=arm):
            audit._selected(menu, corrupt, bank)
    with pytest.raises(ValueError, match="index"):
        audit._selected(menu[:-1] + [-1], picks, bank)
    with pytest.raises(ValueError, match="frame"):
        audit._selected(menu, picks, [FACT] * 29)


def test_source_deferral_and_ordered_unsupported_slot():
    text = "First. Second."
    first = {"span": [0, 5], "scope": "asserted", "frame": FACT}
    second = {"span": [7, 13], "scope": "asserted", "frame": dict(FACT, negative=True)}
    cuts = {
        "old": [second["span"]],
        "prior": [first],
        "trace": [first, dict(second, scope="defer"), second],
    }
    bank = {
        audit.digest("The file reports that First."): ([FACT], {"stock": FACT}),
        audit.digest("The file reports that Second."): (
            [FACT],
            {"stock": FACT, "q64": FACT},
        ),
    }
    out = audit._sources(text, cuts, bank.__getitem__)
    assert out["old"] == out["prior"] == [FACT]
    assert out["direct"] == [FACT, second["frame"]]
    assert out["bound"] == [FACT, None]
    assert audit._report([FACT], out["bound"])["exact"] == 0
    assert audit._report([], out["stock"])["false_alarm"] == 1
    assert audit._report([], [None]) == {"exact": 0, "false_alarm": 0}
    assert audit._whole([], None)["exact"] == 1
    assert audit._whole([FACT], second["frame"]) == {"direction": 1, "exact": 0}
    assert audit._whole([FACT, FACT], FACT)["exact"] == 0


def test_null_routes_and_pick_lock(tmp_path):
    rows = []
    for kind in audit.FAMILIES:
        for block, form, flip, negative, view in product(
            range(16),
            range(4),
            (False, True),
            (False, True),
            ("clean", "cue", "neutral"),
        ):
            rows.append(
                {
                    "type": kind,
                    "block": block,
                    "form": form,
                    "flip": flip,
                    "view": view,
                    "facts": [dict(FACT, negative=negative)],
                }
            )
    for kind, n in audit.SIZES.items():
        if kind not in audit.FAMILIES:
            count = (
                0 if kind in ("empty", "guard") else 2 if kind in ("two", "dual") else 1
            )
            rows.extend({"type": kind, "facts": [FACT] * count} for _ in range(n))
    cuts = {}
    for i, r in enumerate(rows):
        r.update(id=str(i), text=f"Report {i}.")
        cuts[audit.digest(r["text"])] = {"old": [], "prior": [], "trace": []}
    blank = {k: [] for k in cuts}
    picks = json.dumps(blank).encode()
    choices = {"arms": list(audit.ARMS), "picks": sha256(picks).hexdigest()}
    for name, obj in [
        ("panel", rows),
        ("choices", choices),
        ("cuts", cuts),
        ("menu", blank),
        ("captions", []),
    ]:
        (tmp_path / f"{name}.json").write_text(json.dumps(obj))
    file = tmp_path / "picks.json"
    file.write_bytes(picks)
    out = audit.recount(tmp_path)
    assert out["counts"]["authored"]["whole"]["q65"]["exact"] == 32
    assert out["counts"]["guard"]["source"]["bound"]["exact"] == 128
    assert out["paired"]["request"]["stock"]["exact"]["n"] == 512
    assert out["paired"]["agenda"]["source"]["old"]["two_sided"] == 1
    file.write_bytes(picks + b" ")
    with pytest.raises(ValueError, match="picks"):
        audit.recount(tmp_path)
