"""Verify that wording, not the underlying transfer, is crossed."""

import json

import numpy as np
import ssm_arch_crossed as study
import ssm_arch_panel as panel
from ssm_cross_panel import read_fields


def test_fixed_inventory_and_wording():
    alt = study.generate()
    info = study.design(alt)
    assert (
        info["ordered_hash"]
        == "18a7ee4cf4169b567b6049fef751670605185b4386da0e5fad767beb3659054a"
    )
    assert info["rows"] == 1536 and info["blocks"] == 24
    for base, cross in zip(panel.generate(), alt, strict=True):
        assert {**base, "originals": cross["originals"]} == cross
        reg = base["registry"]
        for a, b in zip(base["originals"], cross["originals"], strict=True):
            for j, (first, second) in enumerate(zip(a, b, strict=True)):
                for y, (x, z) in enumerate(zip(first, second, strict=True)):
                    sender = reg["people"][y]
                    assert x != z and read_fields(reg, x) == read_fields(reg, z)
                    assert (
                        (" by " + sender in x) == (" by " + sender in z) == (j % 4 >= 2)
                    )
                    assert ("night shift" in z) == (j >= 4 and reg["block"] < 100)


def test_consistent_switch_direction():
    # Invert all replica wording vectors in both sets. The comparison must
    # have the same sign even in blocks originally using replica wording.
    bank = {}
    e = np.eye(9)
    for base, alt in zip(panel.generate(), study.generate(), strict=True):
        for j, text in enumerate(base["keys"]):
            bank[text] = e[0] * (1 if j % 8 < 4 else -1)
        for j, (a, b) in enumerate(base["anchors"]):
            bank[a] = e[j + 1] + e[0]
            bank[b] = e[j + 1] - e[0]
        for row in (base, alt):
            sign = 1 if (row is base) == (base["split"] == "primary") else -1
            for ctx in row["originals"]:
                for a, b in ctx:
                    bank[a] = e[3] + sign * e[0]
                    bank[b] = e[3] - sign * e[0]
    replay = study.run(bank)
    json.dumps(replay, allow_nan=False)
    for data in replay.values():
        for g in panel.ORDER:
            for name in study.METHODS:
                assert data["primary"][g][name]["both_correct"] == 96
                assert data["replica"][g][name]["both_reversed"] == 96
                switch = data["switch"][g][name]
                assert switch["lost"] == 96 and switch["gained"] == 0
                assert (
                    switch["new_reversals"] == 96 and switch["removed_reversals"] == 0
                )
                assert switch["registries_down"] == 12
                assert switch["decision_changes"] == 192
        ar = data["primary"]["active_recipient"]
        assert ar["anchor_selection_queries"]["active_recipient"] == 192
        assert ar["force_active_recipient"]["both_correct"] == 96


def test_change_counts_track_collapses():
    x = np.array([[[1, -1], [-1, 1], [1, 1]], [[-1, -1], [1, 1], [1, -1]]])
    y = np.array([[[-1, -1], [1, -1], [1, -1]], [[-1, 1], [1, 1], [-1, 1]]])
    assert study._changes(x, y) == {
        "gained": 2,
        "lost": 2,
        "new_reversals": 2,
        "removed_reversals": 1,
        "decision_changes": 7,
        "registries_up": 1,
        "registries_down": 1,
    }
