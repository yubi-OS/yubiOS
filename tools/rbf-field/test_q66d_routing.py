"""Public routing replay, unit of analysis and negative controls."""

import copy

import pytest
from q53_data import load
from q66d_panel import ROOT, dyad, panel
from q66d_score import calibrate, check, expand, gate, representable, study
from q66d_transfer import challenge


@pytest.mark.parametrize("transfer", [False, True])
def test_public_replay(transfer):
    name = "transfer" if transfer else "routing"
    result = study(transfer)
    assert result == load(ROOT / (name + ".json"))
    wide = result["panels"]["known"]["metrics"]["wide"]
    assert wide["pairs"] == 32 and wide["n"] == 128
    assert sum(r["cost"] == result["cost"] for r in result["calibration"]) == int(
        result["cost"] is not None
    )


def test_boundary_blocks():
    rows = panel()
    supported = [r for r in rows if representable(r["fact"])]
    assert len(supported) == 256
    assert {r["kind"] for r in supported} == {"known"}
    assert len({dyad(r["fact"]) for r in rows if r["kind"] == "compound"}) == 1
    first = load(ROOT / "routing.json")["panels"]["compound"]
    assert first["metrics"]["wide"]["pairs"] == 1
    assert first["metrics"]["wide"]["return_interval"] is None
    assert first["contrasts"]["selective_vs_nine"]["harm_upper"] is None
    assert sum(not representable(r["fact"]) for r in challenge()) == 32


def test_gate_strict_tie_and_missing():
    assert not gate([0.4, 0.4, 0.2], 2)
    assert gate([0.4, 0.4, 0.2], 1)
    assert not gate(None, 2)
    assert not gate([0, 1, 0], None)
    row = load(ROOT / "routing-receipts.json")["orders"][0]
    assert not expand(row["menu"], [0.0] * 9, lambda _: 0)
    assert expand(row["menu"], [0.0] * 9, lambda _: 1e-8)
    with pytest.raises(ValueError):
        expand(row["menu"], [0.0] * 29, lambda _: 1)
    corrupt = copy.deepcopy(row)
    corrupt["differences"][0][corrupt["wide"]] = 0.1
    with pytest.raises(ValueError):
        check(corrupt)


def test_screen_cannot_use_evaluation_and_defaults_to_unchanged():
    rows = [
        {"group": "calibration", "kind": "known", "pair": i // 4, "p": None}
        for i in range(128)
    ]
    assert calibrate(rows)[0] is None
    rows[0]["group"] = "evaluation"
    with pytest.raises(ValueError):
        calibrate(rows)
