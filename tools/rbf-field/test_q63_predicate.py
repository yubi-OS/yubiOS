"""Synthetic Q63 menus, readouts and unit-vector controls. No fitted data."""

from itertools import product
from types import SimpleNamespace

import numpy as np
import pytest
from q55_frames import PAST, PEOPLE
from q55b_generate import parse, phrase
from q60_acquire import expand, swap
from q62_fusion import Fusion
from q63_predicate import AllVerbs, Predicate, checked, extend
from test_q62_workflow import event, menu, model

ROW = np.eye(1, 1024)[0]


def keys(n=29):
    # All candidate cosines start at zero.
    return np.roll(np.eye(n, 1024), 1, axis=1)


def wide_menu():
    generator = SimpleNamespace(propose=lambda _: menu())
    return AllVerbs(generator).propose(ROW)


@pytest.fixture
def weights(tmp_path):
    # Q62 fixture has a single verb preference ("give"), with zero role scores.
    model(tmp_path)
    np.save(tmp_path / "q62-presence.npy", np.zeros(1025))
    np.save(tmp_path / "q63-background.npy", np.zeros((1025, len(PAST))))
    return tmp_path


@pytest.mark.parametrize("style", ["active", "passive"])
@pytest.mark.parametrize("negative", [False, True])
def test_extension_preserves_prefix_and_completes_all_fields(style, negative):
    raw = menu()
    for i, o in enumerate(raw["options"]):
        f = o["frame"]
        if negative:
            o["frame"] = f = dict(f, negative=not f["negative"])
        form = {
            1: "passive" if style == "active" else "active",
            2: "dative",
            3: "recipient",
            8: "dative",
        }.get(i, style)
        o["text"] = phrase(f, form, i in (4, 8))
    original = expand(raw)["options"]
    checked(original)
    opts = extend(original)
    checked(opts)
    assert len(opts) == 29 and len(original) == 13 and opts[:13] == original
    assert len({o["text"] for o in opts}) == 29
    assert all(phrase(o["frame"], style) == o["text"] for o in opts[13:])
    # Remove the five duplicate renderings. Every signed direction of every
    # verb must occur exactly once for this count and item.
    canonical = [
        parse(o["text"]) for i, o in enumerate(opts) if i not in (1, 2, 3, 4, 8)
    ]
    assert len(canonical) == 24
    for base, verb, sign in product((event(), swap(event())), PAST, (True, False)):
        assert canonical.count(dict(base, verb=verb, negative=sign)) == 1


def test_reject_malformed_prefix_and_extension():
    with pytest.raises(ValueError):
        extend(menu()["options"])
    opts = wide_menu()["options"]
    with pytest.raises(ValueError):
        checked(opts[:-1])
    with pytest.raises(ValueError):
        checked([*opts[:-2], opts[-1], opts[-2]])
    with pytest.raises(ValueError):
        checked([opts[0], *opts[:12]])
    altered = dict(opts[0]["frame"], count=8)
    with pytest.raises(ValueError):
        checked([{"text": phrase(altered), "frame": altered}, *opts[1:13]])
    with pytest.raises(ValueError):
        checked([dict(opts[0], text=opts[1]["text"]), *opts[1:13]])


def test_unaligned_feedback(weights):
    reader = Predicate(weights)
    m = wide_menu()
    with pytest.raises(ValueError):
        reader.select(ROW, m, keys(13))
    with pytest.raises(ValueError):
        reader.select(np.stack([ROW, ROW]), m, keys())


def test_invalid_readout(weights):
    with pytest.raises(ValueError, match="mode"):
        Predicate(weights, mode="unknown")
    for bad in (np.zeros((1024, 6)), np.full((1025, 6), np.nan)):
        np.save(weights / "q63-background.npy", bad)
        with pytest.raises(ValueError, match="readout"):
            Predicate(weights)


def test_non_event_uses_ordinary_cosine(weights):
    original = {
        "route": "caption",
        "options": [{"text": x, "frame": None} for x in ("First.", "Second.")],
    }
    raw = AllVerbs(SimpleNamespace(propose=lambda _: original)).propose(ROW)
    assert raw == original
    vec = keys(2)
    vec[1, 0] = 0.8
    result = Predicate(weights).select(ROW, raw, vec)
    assert result["index"] == 1 and result["frame"] is None
    assert result["reason"] == "non-event" and not result["verified"]


def test_gate_and_protected_nearest(weights):
    reader = Predicate(weights)
    g = wide_menu()
    vec = keys()
    vec[-1] = ROW + 0.01 * vec[-1]
    for score in (0.0, 0.5):
        reader.gate[-1] = score
        result = reader.select(ROW, g, vec)
        assert result["reason"] == "near-match" and result["index"] == 28
        assert not result["verified"]
    vec = keys()
    reader.gate[-1] = np.nextafter(0.5, 0.0)
    assert reader.select(ROW, g, vec)["frame"] == event()
    reader.gate[-1] = 0.5
    result = reader.select(ROW, g, vec)
    assert result["reason"] == "competition"
    assert result["frame"] == dict(event(), verb="give")
    assert not result["verified"]


def test_signed_role_and_polarity_survive_verb_change(weights):
    reader = Predicate(weights)
    g = wide_menu()
    vec = keys()
    # Rank favors the first person by cosine. Only style 2
    # supplies opposing role evidence. The winning reversal is a denial.
    vec[0, 0] = 0.01
    reverse = swap(event(True))
    j = next(i for i, o in enumerate(g["options"]) if o["frame"] == reverse)
    vec[j, 0] = 0.005
    reader.state["axes"][2, 0, PEOPLE.index(reverse["actor"])] = 1
    assert reader.select(ROW, g, vec)["frame"] == event()
    reader.state["style"][0, 2] = 1
    assert reader.select(ROW, g, vec)["frame"] == reverse
    reader.gate[0] = 1
    reader.state["field"][0, tuple(PAST).index("show")] = 2
    result = reader.select(ROW, g, vec)
    assert result["index"] >= 13
    assert result["frame"] == dict(reverse, verb="show")
    assert result["caption"] == phrase(result["frame"])


def test_background_penalty_and_anchor_ablation(weights):
    g = wide_menu()
    vec = keys()
    reader = Predicate(weights)
    reader.gate[-1] = 1
    reader.background[0, tuple(PAST).index("give")] = 3
    assert reader.select(ROW, g, vec)["frame"] == event()
    reader.variant = "plain"
    assert reader.select(ROW, g, vec)["frame"] == dict(event(), verb="give")
    # Without a proposal Q63 keeps the short-list anchor, even if the
    # enlarged list offers a stronger cosine in the opposite direction.
    reader.gate[-1] = 0
    vec[-1, 0] = 0.75
    reader.variant = "q63"
    assert reader.select(ROW, g, vec)["index"] == 0
    reader.variant = "reanchor"
    assert reader.select(ROW, g, vec)["index"] == 28


@pytest.mark.parametrize("width", [13, 29])
def test_wide_control_matches_frozen_fusion(weights, width):
    g = wide_menu()
    g["options"] = g["options"][:width]
    vec = keys(width)
    # A duplicate rendering supplies strong evidence only to the wide control.
    vec[1, 0] = 0.12
    control = Predicate(weights, mode="wide")
    original = Fusion(weights)
    narrow = expand(menu())
    for gate in (0, 1):
        control.gate[-1] = original.gate[-1] = gate
        a = control.select(ROW, g, vec)
        b = original.select(ROW, narrow, vec[:13])
        assert a["index"] == b["index"] == 1
        assert a["frame"] == b["frame"] == event()
    control.variant = "q63"
    assert control.select(ROW, g, vec)["frame"] == dict(event(), verb="give")
