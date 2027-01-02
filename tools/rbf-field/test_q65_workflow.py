"""Q65 release checks on the portable archive, with no private inputs."""

from copy import deepcopy

import numpy as np
import pytest
import ssm
import ssm_weights
from q53_data import load, sha
from q65_panel import ROOT
from q65_reader import SHAPES, Reader
from q65_replay import gates
from q65_run import ARMS


def test_q65_install_and_control(tmp_path):
    kit = tmp_path / "kit"
    ssm_weights.install(kit, q65=True)
    model = load(ROOT / "fit.json")
    assert sha(kit / "q65.npz") == model["model"]
    assert sum(x["rows"] for x in model["training"]) == model["rows"] == 19200
    with np.load(kit / "q65.npz", allow_pickle=False) as state:
        assert {k: v.shape for k, v in state.items()} == SHAPES
    for mode in ("q65", "q65-nine"):
        assert isinstance(ssm._selector(mode, kit), Reader)


def test_heldout_and_frozen_inventory():
    panel = load(ROOT / "panel.json")
    meta = load(ROOT / "inventory.json")
    assert len(panel) == len({r["text"] for r in panel}) == 1920
    assert not any(meta["overlap"].values())
    assert sha(ROOT / "panel.json") == meta["panel"]
    menus = load(ROOT / "menu.json")
    choices = load(ROOT / "choices.json")
    picks = load(ROOT / "picks.json")
    assert choices["arms"] == list(ARMS)
    assert choices["picks"] == sha(ROOT / "picks.json")
    assert choices["model"] == sha(ROOT / "q65.npz")
    assert choices["lists"] == sha(ROOT / "lists.json")
    assert picks.keys() == menus.keys()
    assert len(menus) == len(panel) + load(ROOT / "design.json")["spans"]
    assert all(len(v) == 29 for v in menus.values())
    assert all(len(v) == len(ARMS) and v[0] < 9 and v[6] < 9 for v in picks.values())


def test_gate_requires_complete_delivery():
    results, delivery = (
        load(ROOT / name) for name in ("results.json", "delivery.json")
    )
    assert gates(results, delivery) == load(ROOT / "gates.json")
    for key in ("passive", "journal_regression"):
        broken = deepcopy(delivery)
        broken[key] = {}
        with pytest.raises(ValueError, match="delivery"):
            gates(results, broken)
    broken = deepcopy(delivery)
    broken["runtime"]["nine"] -= 1
    with pytest.raises(ValueError, match="delivery"):
        gates(results, broken)
    broken = deepcopy(results)
    broken["preservation"]["single"] = False
    assert not gates(broken, delivery)["joint"]


def test_extra_coverage_accounting():
    diag = load(ROOT / "diagnostics.json")
    results = load(ROOT / "results.json")["counts"]
    for group, n in diag["expansion"].items():
        s = results[group]["whole"]
        assert n["net"] == n["recovered_missing"] + n["reranked"] - n["lost"]
        assert n["net"] == s["q65"]["exact"] - s["nine"]["exact"]
        assert n["recovered_missing"] <= s["q65"]["offered"] - s["nine"]["offered"]
        assert s["q65"]["offered"] == s["q56"]["offered"]
        assert s["stock"]["offered"] == s["nine"]["offered"]


def test_replica_material_is_distinct_and_sender_is_fixed():
    from q55_freeze import digest
    from q55b_generate import parse
    from q65_panel import FAMILIES, signature
    from q65_replica import SIZES
    from q65_run import archive

    def read(name):
        return load(archive(name + ".json", guarded=True))

    data = read("panel")
    primary = load(ROOT / "panel.json")
    assert len(data) == sum(SIZES.values()) == 1880
    assert not {r["text"] for r in data}.intersection(r["text"] for r in primary)
    old = {signature(f) for r in primary for f in r["facts"]}
    assert not old.intersection(
        signature(r["facts"][0]) for r in data if r["type"] in FAMILIES
    )
    assert read("choices")["variant"] == "guarded"
    menus, picks, captions = (read(n) for n in ("menu", "picks", "captions"))
    assert menus.keys() == picks.keys()
    assert {digest(r["text"]) for r in data} <= menus.keys()
    for k, m in menus.items():
        if not m:
            assert not picks[k]
            continue
        x, y = (parse(captions[m[picks[k][ARMS.index(a)]]]) for a in ("stock", "nine"))
        assert x["actor"] == y["actor"] and x["recipient"] == y["recipient"]


def test_replica_coverage_and_delivery():
    from q65_run import archive

    def read(name):
        return load(archive(name + ".json", guarded=True))

    r = read("results")
    d = read("delivery")
    assert gates(r, d, guarded=True) == read("gates")
    assert r["guard_regression"]["n"] == 304
    assert r["counts"]["authored"]["source"]["bound"]["n"] == 80
    assert r["counts"]["unseen_facts"]["source"]["bound"]["n"] == 38
    assert read("lists")["codec"] == 1880 + read("design")["spans"]
    with pytest.raises(ValueError, match="delivery"):
        gates(r, d)
