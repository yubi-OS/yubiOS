"""Test the public audit on previous aggregate counts only. Never opens Q65e inputs."""

import json

import numpy as np
import pytest
import q65e_check as check
from q53_data import load, save
from q65_run import D_VALIDATE, Q65D, Q65E


def old(name):
    return load(D_VALIDATE.root / (name + ".json"))


def expand(d):
    """Give Q65c a duplicate comparison arm to exercise the Q65e schema."""
    if not isinstance(d, dict):
        return d
    out = {}
    for key, value in d.items():
        out[key.replace("q65d", "q65e")] = expand(value)
        if "q65c" in key:
            out[key.replace("q65c", "q65d")] = expand(value)
    return out


def test_archived_failure_remains_a_failure(tmp_path):
    # Synthetic fixture only. No Q65e observation or decision is needed.
    for name in (
        "inventory",
        "lists",
        "seal",
        "design",
        "results",
        "recount",
        "gates",
        "mechanism",
        "warrants-results",
        "delivery",
    ):
        value = expand(old(name))
        if name == "seal":
            value["arms"] = list(Q65E.arms)
        if name == "results":
            value["guard_regression"]["n"] = 2008
        save(tmp_path / (name + ".json"), value)
    out = check.check(tmp_path)
    assert out == {"paired": 222, "numerical": False, "gates": old("gates")}
    assert not out["gates"]["joint"]
    path = tmp_path / "gates.json"
    save(path, dict(old("gates"), joint=True))
    with pytest.raises(ValueError, match="joint decision"):
        check.check(tmp_path)


@pytest.mark.parametrize(
    "damage", ["counts", "interval", "recount", "bounded", "size", "gain", "tail"]
)
def test_reject_invalid_block_arithmetic(damage):
    row = old("results")["paired"]["request"]["q56"]["direction"]
    audit = old("recount")["paired"]["request"]["q56"]["direction"]
    if damage == "counts":
        row["registry_counts"][0][1] += 1
    elif damage == "interval":
        row["interval"][0] = 0
    elif damage == "recount":
        audit["repairs"] += 1
    elif damage == "bounded":
        row["repairs"] += 1000
        row["losses"] += 1000
    elif damage == "size":
        row["registry_counts"].pop()
    elif damage == "gain":
        row["pass_gain"] = not row["pass_gain"]
    else:
        row["two_sided"] = 0.0
    draws = np.random.default_rng(50159).integers(16, size=(20000, 16))
    with pytest.raises(ValueError):
        check._paired(row, audit["before"], audit["after"], 32, draws, audit)


def test_ties_included():
    draws = np.random.default_rng(50159).integers(16, size=(20000, 16))
    row = json.loads(
        '{"interval":[0,0],"gain":0,"two_sided":1,"pass_gain":false,"repairs":0,"losses":0}'
    )
    row["registry_counts"] = [[1, 1, 32]] * 16
    check._paired(row, 16, 16, 32, draws)


@pytest.mark.parametrize("damage", ["archive", "strict", "floor", "source"])
def test_inherited_requirements(damage):
    r = expand(old("results"))
    if damage != "archive":
        r["guard_regression"]["n"] = 2008
    if damage == "strict":
        r["vector"]["single"] = not r["vector"]["single"]
    if damage == "floor":
        r["preservation"]["agenda_refit"] = True
    if damage == "source":
        r["source"]["historical"] = False
    with pytest.raises(ValueError):
        check._decisions(r)


@pytest.mark.parametrize("damage", ["journal", "passive", "live", "transport"])
def test_delivery(damage):
    d = old("delivery")
    if damage == "journal":
        d["journal_regression"].pop("identity")
    if damage == "passive":
        d["passive"]["agenda_nine"] = False
    if damage == "live":
        d["runtime"]["stock"] -= 1
    if damage == "transport":
        d["vector"]["request"]["q65d"]["second_exact"] = 0
    with pytest.raises(ValueError):
        check._delivery(d, old("results"), Q65D)
