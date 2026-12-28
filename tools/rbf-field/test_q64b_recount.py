"""Independent checks on paired inference, fixed menus and score accounting."""

import json
from hashlib import sha256
from itertools import product

import pytest
from q55b_generate import alternatives
from q60_acquire import expand
from q63_predicate import extend
from q64b_recount import _measure, _paired, _select, recount, rows


def test_block_tails_include_both_ties_and_zero_deltas():
    delta = [3, -1, 2] + [0] * 13
    changes = [
        (b, int(d < 0 and j < abs(d)), int(d > 0 and j < d))
        for b, d in enumerate(delta)
        for j in range(4)
    ]
    t = _paired(changes, 4)
    null = [abs(3 * a - b + 2 * c) for a, b, c in product((-1, 1), repeat=3)]
    assert t["two_sided"] == sum(x >= 4 for x in null) / len(null)
    assert (t["before"], t["after"], t["repairs"], t["losses"]) == (1, 5, 5, 1)
    with pytest.raises(ValueError, match="dyad"):
        _paired(changes[:-1], 4)


def test_choices_validate_full_width_and_bound_roles():
    import numpy as np

    roles = {
        "centers": np.zeros((16, 1024)),
        "axes": np.zeros((16, 1024)),
        "bias": np.zeros(16),
    }
    base = alternatives(np.zeros(16 + 16 + 6 + 10 + 10 + 2 + 2), np.ones(1024), roles)
    bank = [
        x["frame"]
        for x in extend(expand({"route": "event", "options": base})["options"])
    ]
    menu = list(range(29))
    _select(menu, [0] * 5 + [7], bank)
    for wrong in ([9] + [0] * 5, [0] * 5 + [5], [0] * 5 + [-1], [0] * 5 + [True]):
        with pytest.raises(ValueError):
            _select(menu, wrong, bank)
    with pytest.raises(ValueError):
        _select(menu[:-1] + [0], [0] * 6, bank)
    with pytest.raises(ValueError):
        _select(menu, [0] * 6, bank[:-1] + bank[:1])


def test_null_route_can_reject_a_guard_but_never_match_a_sign():
    target = {
        "actor": "Hugo",
        "recipient": "June",
        "count": 2,
        "item": "maps",
        "negative": False,
        "verb": "show",
    }
    assert _measure([], {}, [])["exact"] == 1
    assert _measure([target], {}, [])["negative"] == 0
    assert _measure([target, target], target, [target])["exact"] == 0


def test_all_empty_artifact_keeps_missed_fixed_observations(tmp_path):
    menu = {}
    fixed = {}
    for r in rows():
        key = sha256(r["text"].encode()).hexdigest()
        menu[key] = []
        if r.get("view") == "cue":
            fixed[key] = None
    for name, item in (
        ("menu", menu),
        ("captions", []),
        ("picks", menu),
        ("matched", fixed),
    ):
        (tmp_path / (name + ".json")).write_text(json.dumps(item))
    result = recount(tmp_path)
    assert result["counts"]["authored"]["q64b"]["exact"] == 16
    assert result["contrasts"]["never"]["stock"]["exact"]["two_sided"] == 1
    for panel in result["matched"].values():
        for sign in panel.values():
            assert sign["negative"]["n"] == 128
            assert sign["negative"]["before"] == sign["negative"]["after"] == 0
    fixed[next(iter(fixed))] = 0
    (tmp_path / "matched.json").write_text(json.dumps(fixed))
    with pytest.raises(ValueError, match="fixed-menu"):
        recount(tmp_path)
