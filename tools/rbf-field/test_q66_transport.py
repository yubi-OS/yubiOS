"""Offline checks of Q66 source controls, overlap, charts and signed contrasts."""

import numpy as np
import pytest
import q66_transport as tr
from q53_data import load, save
from q65_panel import signature
from q66_overlap import screen
from q66_panel import ROOT, build


def test_panel_replay_and_independence():
    rows = build()
    assert rows == load(ROOT / "panel.json")
    assert len({r["text"] for r in rows}) == 360
    assert sum(not r["facts"] for r in rows) == 68
    assert sum(len(r["facts"]) for r in rows) == 356


def test_lexical_screen_is_distinct_from_text_and_projects_day():
    f = {
        "actor": "Aria",
        "recipient": "Cleo",
        "item": "coins",
        "count": 4,
        "verb": "transfer",
        "negative": False,
    }
    rows = [
        {"id": "x", "text": "new", "facts": [dict(f, day="unknown")], "cluster": "1"}
    ]
    check = screen(rows, {"old"}, {signature(f)})
    assert check["projected_seen_reports"] == ["x"]
    assert check["text_hits"] == []
    assert check["verbs"]["outside_but_seen"] == ["transfer"]


def test_missing_chart_cli(tmp_path):
    primary = tmp_path / "archive"
    pair = ("Aria", "Cleo")
    bank = list(tr.chart(pair))
    save(primary / "captions.json", bank[:4])
    save(
        tmp_path / "menu.json",
        [[], ["Aria sent 4 maps to Cleo."], ["Cleo sold 5 maps to Aria."]],
    )
    tr.main([str(tmp_path), "--primary", str(primary), "--prepare-charts"])
    assert load(tmp_path / "charts.json") == sorted(bank[4:])
    assert not (tmp_path / "transport.json").exists()


def test_signed_direction_bias_interaction_and_ties():
    # In the last column, changing polarity reverses the response to direction.
    values = np.array(
        [[[2, 1, 3, 1], [2, 1, 3, -1], [-2, 0, 1, -1], [-2, 0, 1, 1]]], float
    )
    report = tr.contrast(values)
    assert report["mean_signed_direction"] == [2, 0.5, 1, 0]
    assert report["direction_energy_share"] == [1, 0.5, 0.2, 0]
    assert report["correct_both_orientations"] == [2, 0, 0, 1]
    assert report["correct_all_four"] == [1, 0, 0, 0]
    assert report["max_reconstruction_error"] == report["max_parseval_error"] == 0
    assert tr.contrast(values * 0)["direction_energy_share"] == [None] * 4
    with pytest.raises(ValueError, match="quartets"):
        tr.contrast(values[:, :3])


def test_missing_chart_stays_in_denominator():
    rows = load(ROOT / "gold.json")
    pairs = [tuple(sorted([r["fact"]["actor"], r["fact"]["recipient"]])) for r in rows]
    pairs[0] = None
    y = np.zeros((len(rows), len(tr.STAGES)))
    result = tr.evaluate(rows, pairs, y)
    assert result["matched_dyads"]["dated"] == 127
    dated = result["quartets"]["dated"]
    assert (dated["covered"], dated["total"]) == (31, 32)


def test_chart_roundtrip_and_key_count_bounds():
    pair = ("Aria", "Cleo")
    rng = np.random.default_rng(66)
    bank = {k: rng.normal(size=1024) for k in tr.chart(pair)}
    scores, report = tr.role_chart(
        ["Aria sold 4 maps to Cleo."], rng.normal(size=(1, 1024)), [pair], bank
    )
    assert scores.shape == (1, len(tr.STAGES))
    assert np.isfinite(scores).all()
    assert report["max_chart_walsh_error"] < 1e-12
    assert 1 <= report["mean_effective_keys_lens"] <= 16
    assert 1 <= report["mean_effective_keys_prefix"] <= 16


def test_placeholder_excluded_from_cosine():
    x = np.eye(2)
    y = x.copy()
    y[1] *= -1
    report = tr.similarity(["Example", tr.EMPTY], x, y)
    assert report["nonempty"] == 1 and report["mean_cosine"] == 1
    assert tr.similarity([tr.EMPTY] * 2, x, y)["mean_cosine"] is None
    with pytest.raises(ValueError, match="length"):
        tr.similarity(["Example"], x, y)


def test_lossless_and_compact_overflow():
    x = np.random.default_rng(77).normal(size=(2, 1024)).astype("<f4")
    texts = ["café", x.tobytes().hex()]
    result = tr.codec(texts, x)
    assert (
        result["exact"] == 2
        and result["compact_text"] == result["compact_oversize"] == 1
    )
    assert (
        result["compact_max_coordinate_error"]
        <= np.abs(x[0]).max() / (2 * 32767) + 1e-6
    )


def test_bad_input_refused(tmp_path):
    save(tmp_path / "data.json", ["a", "b"])
    path = tmp_path / "data.f32"
    x = np.ones((2, 1024), "<f4")
    x[0].tofile(path)
    with pytest.raises(ValueError, match="order"):
        tr.stream(tmp_path, "data", ["b", "a"])
    with pytest.raises(ValueError, match="length"):
        tr.stream(tmp_path, "data")
    x[0, 7] = np.nan
    x.tofile(path)
    with pytest.raises(ValueError, match="invalid"):
        tr.stream(tmp_path, "data")
