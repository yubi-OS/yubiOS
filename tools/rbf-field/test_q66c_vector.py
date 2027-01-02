"""Test public pilot counts without the private encoder matrices."""

import itertools
from collections import Counter

import numpy as np
import pytest
import q66c_cli as cli
from q53_data import load, save
from q66c_panel import ROOT, B
from q66c_score import score, switch
from ssm_weights import parts


def test_eligibility():
    assert switch(None) == 0
    assert switch([0.4, 0.4, 0.2]) == 0
    assert switch([0.3, 0.5, 0.2]) == 2
    with pytest.raises(ValueError):
        switch([0, 0, float("nan")])
    with pytest.raises(ValueError):
        switch([0, 1, 1])


def test_design():
    data = load(ROOT / "labels.json")
    assert len(set(load(ROOT / "queries.json"))) == len(data) == 640
    previous = {
        (f["actor"], f["recipient"])
        for f in [r["fact"] for r in load(B / "trial-labels.json")]
    }
    pairs = set()
    for _, rows in itertools.groupby(data, key=lambda r: r["block"]):
        block = list(rows)
        assert len(block) == 20
        facts = [r["fact"] for r in block if r["fact"]]
        assert len(facts) == 16 and sorted(
            Counter(f["count"] for f in facts).values()
        ) == [8, 8]
        pair = {(x["actor"], x["recipient"]) for x in facts}
        assert len(pair) == 1 and not previous.intersection(pair)
        pairs.add(tuple(sorted(pair.pop())))
    assert len(pairs) == 32


def test_fit_accounting():
    c = load(ROOT / "gate.json")["crossfit"]
    for key, r in c.items():
        assert r["gate"] - r["original"] == r["repairs"] - r["losses"]
        assert r["missing_routes"] == (0 if key == "dated" else 5)
    assert c["dated"]["ordinary"] == 3028
    assert c["primary"]["original"] == 1627


def test_operating_paths(tmp_path):
    s = cli.source(
        "I sent 2 maps and 3 books to you yesterday.",
        anchor="2032-03-01",
        author="David",
        recipient="Iris",
    )
    assert not s["verified"] and [f["count"] for f in s["readback"]] == [2, 3]
    assert all(f["day"] == "2032-02-29" for f in s["readback"])
    for file in ("event.npz", "roles.npz"):
        (tmp_path / file).write_bytes(parts(file)[0].read_bytes())
    with np.load(tmp_path / "event.npz") as w:
        x = w["route_weights"][:, 0].astype("<f4")
    path = tmp_path / "row.f32"
    x.tofile(path)
    result = cli.decode(path, tmp_path)
    assert not result["verified"] and not result["qualified_day_supported"]
    assert len(result["options"]) == 29
    assert {o["frame"]["count"] for o in result["options"]} == {result["count"]}
    with pytest.raises(ValueError):
        cli.decode(path, tmp_path, filter_name="bad")
    with pytest.raises(ValueError):
        from q66c_switch import Switch

        Switch(tmp_path).read(np.stack([x, x]))


def test_complete_replay():
    assert score(ROOT) == load(ROOT / "vector.json")


def test_changed_origin(tmp_path):
    for key in ("transport", "captions", "delivery"):
        (tmp_path / (key + ".json")).symlink_to(ROOT / (key + ".json"))
    orders = load(ROOT / "orders.json")
    r = next(o for o in orders if o)
    r[-1][0][r[1][0]] = 0.25
    save(tmp_path / "orders.json", orders)
    with pytest.raises(ValueError, match="cosine origin"):
        score(tmp_path)


def test_two_winner_ceiling():
    from q66c_regret import diagnose

    evidence = diagnose()
    assert evidence == load(ROOT / "regret.json")
    assert evidence["totals"]["all"]["reachable"] == 435
    assert evidence["totals"]["all"]["cosine"] == 400
    assert evidence["totals"]["background"]["damage"] == 12
    for delta, action, _ in evidence["rows"]:
        assert action == (2 if delta > 0 else 0)
