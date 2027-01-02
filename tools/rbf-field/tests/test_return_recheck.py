"""Use the local receipt for scalar checks and synthetic packets for equality."""

import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import return_recheck as rr

FIRST = "Iris did not show 5 keys to Cleo."
NEW = "Cleo did not exhibit 5 keys to Iris."


def packet():
    x = np.zeros(1024, dtype="<f4")
    x[0] = 1
    return x


def receipt(lookup):
    with patch.object(rr, "readback", return_value=FIRST):
        return rr.observe(packet(), None, lookup, None)


def test_only_generated_strings_are_queried():
    frames = rr.menu(FIRST)
    assert len(frames) == 112
    texts = [rr.edit(f, f["verb"]) for f in frames]
    assert len(set(texts)) == 112 and NEW in texts
    calls = []

    def lookup(text):
        calls.append(text)
        return packet() if text == NEW else None

    obs = receipt(lookup)
    assert calls == [FIRST, *texts]
    x = rr.choices(obs)
    assert x["expanded_exact"] == dict(
        x["first"], verb="exhibit", actor="Cleo", recipient="Iris"
    )
    assert x["native_exact"] == x["one_exact"] == x["first"]
    assert rr.cost(obs, "expanded_exact") == (112, 111, 1)


def test_partial_cache_and_identical_cosine_cannot_choose():
    for b in ({}, {NEW: packet() * 2}, {NEW: packet(), FIRST: packet()}):
        obs = receipt(b.get)
        assert rr.choices(obs)["expanded_exact"] == rr.parse(FIRST)
    assert len(obs["exact"]) == 2


def test_key_deletion_and_shift():
    lookup = {NEW: packet()}.get
    x = packet()
    obs = receipt(lookup)
    a = rr.controls(obs, x, -x, lookup)
    assert a == {"ulp_hits": [], "shift_hits": [], "repeat": False}
    b = rr.controls(obs, x, x, lookup)
    assert b["repeat"] and b["shift_hits"] == obs["exact"]


def test_missing_route():
    x = rr.observe(None, None, None, None)
    assert all(v is None for v in rr.choices(x).values())
    assert rr.cost(x, "expanded_exact") == (0, 0, 0)


@pytest.mark.parametrize("bad", [None, -0.25, np.nan])
def test_impossible_exact_observation(bad):
    obs = receipt({NEW: packet()}.get)
    obs["delta"][obs["exact"][0]] = bad
    with pytest.raises(ValueError):
        rr.choices(obs)


@pytest.mark.parametrize(
    "bad", [packet().astype(float), np.zeros_like(packet()), packet()[:-1]]
)
def test_invalid_packet(bad):
    with pytest.raises(ValueError):
        rr.raw(bad)


def test_scalar_recount_preserves_the_failure():
    data = rr.load(rr.OUT / "differences.json")
    result = rr.score(data)
    assert result == rr.load(rr.OUT / "results.json")
    assert not result["bounded_repair"]
    z = result["residual1"]["totals"]["expanded_exact"]
    assert (z["n"], z["repairs_retained"], z["correct"], z["losses"]) == (
        224,
        18,
        112,
        1,
    )
    data["rows"].reverse()
    with pytest.raises(ValueError):
        rr.score(data)
