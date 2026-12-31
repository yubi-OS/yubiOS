"""Offline integration checks for the opt-in Q65 safeguards."""

import json
import shutil

import numpy as np
import pytest
import q55b_generate
import q65_events
import q65_source
import ssm
from q65_guarded import Guarded
from q65_panel import ROOT
from q65_reader import Reader
from q65e_reader import Reader as DefaultReader
from test_q65_reader import menu


@pytest.fixture
def weights(tmp_path):
    for p in (
        ROOT.parent / "weights/direction.npz",
        ROOT.parent / "q64b/q64b-sign.json",
        ROOT / "q65.npz",
    ):
        shutil.copyfile(p, tmp_path / p.name)
    return tmp_path


def test_narrow_retains_sender_even_with_conflicting_roles(weights):
    q = ssm._selector("q65-guarded-nine", weights)
    assert isinstance(q, Guarded)
    assert type(ssm._selector("auto", weights)) is DefaultReader
    assert type(ssm._selector("q65-nine", weights)) is Reader
    row, keys, opts = np.ones(1024), np.eye(9, 1024), menu(9)
    base = ssm._selector("q56", weights).select(row, opts, keys)
    q.fields[:] = 0
    q.intercept[:] = 0
    q.intercept[40] = 0.49
    clean = ssm._pick(row, opts, keys, q)
    assert clean["reason"] == "retain-q56" and clean["index"] == base["index"]
    q.intercept[40] = 0.5
    q.intercept[:16] = np.arange(16) * 100
    for sign in (-1, 1):
        q.intercept[:16] *= sign
        competitive = ssm._pick(row, opts, keys, q)
        assert competitive["reason"] == "fixed-sender"
        assert competitive["frame"]["actor"] == base["frame"]["actor"]
        assert not competitive["verified"]


def test_wide_suppresses_verb_score_only_below_threshold(weights):
    q = ssm._selector("q65-guarded", weights)
    row, keys, opts = np.ones(1024), np.eye(29, 1024), menu(29)
    q.fields[:] = 0
    q.intercept[:] = 0
    q.intercept[40] = 0.49
    before = ssm._pick(row, opts, keys, q)
    q.intercept[33] = 100
    assert ssm._pick(row, opts, keys, q) == before
    assert before["reason"] == "cosine-verb"
    assert before["proposal_score"] == 0.49
    q.intercept[40] = 0.5
    live = ssm._pick(row, opts, keys, q)
    assert live["reason"] == "field-fusion"
    assert live["index"] == Reader.select(q, row, opts, keys)["index"]
    assert ssm._pick(keys[-1], opts, keys, q)["index"] == 28


@pytest.mark.parametrize("width", [9, 29])
def test_cli_requests_only_registered_keys(width, weights, monkeypatch, capsys):
    from types import SimpleNamespace

    monkeypatch.setattr(
        q55b_generate,
        "Generator",
        lambda _: SimpleNamespace(propose=lambda row: menu(9)),
    )
    query, cache = weights / "query.f32", weights / "cache.json"
    np.ones(1024, dtype="<f4").tofile(query)
    texts = [o["text"] for o in menu(width)["options"]]
    cache.write_text(json.dumps(texts))
    np.eye(width, 1024, dtype="<f4").tofile(cache.with_suffix(".f32"))
    mode = "q65-guarded-nine" if width == 9 else "q65-guarded"
    args = ["decode", str(query), "--weights", str(weights), "--cache", str(cache)]
    assert ssm.main([*args, "--selector", mode]) == 0
    result = json.loads(capsys.readouterr().out)
    assert [o["text"] for o in result["options"]] == texts
    assert result["selected"]["selector"] == "q65-guarded"
    assert not result["verified"] and not result["selected"]["verified"]


def test_defer_before_asking_for_keys(tmp_path, monkeypatch, capsys):
    text = "There is a chance that Priya sold Milo three tickets at the door."
    model = q65_source.fit()
    assert q65_source.infer(model, text)[0]["scope"] == "asserted"
    guarded = q65_events.decode(text, model, None, object(), guarded=True)
    assert guarded["events"] == [] and guarded["scope"][0]["scope"] == "defer"
    assert not guarded["verified"] and not guarded["evidence"]["verified"]
    monkeypatch.setattr(q55b_generate, "Generator", lambda _: None)
    report, cache = tmp_path / "report.txt", tmp_path / "cache.json"
    report.write_text(text)
    cache.write_text('["unrelated"]')
    np.ones(1024, dtype="<f4").tofile(cache.with_suffix(".f32"))
    args = ["events", str(report), "--weights", str(tmp_path), "--cache", str(cache)]
    assert ssm.main([*args, "--q65-guarded"]) == 0
    assert json.loads(capsys.readouterr().out) == guarded
    with pytest.raises(SystemExit):
        ssm.main([*args, "--q65-guarded", "--q65"])
