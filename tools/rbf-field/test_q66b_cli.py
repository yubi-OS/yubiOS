"""Offline source and vector interface checks with public heads and synthetic inputs."""

import json

import numpy as np
import pytest
import q66b_cli as cli
from ssm_weights import parts


def test_document_clock_and_speaker(tmp_path, capsys):
    f = tmp_path / "source.txt"
    f.write_text("I sent 2 maps to you yesterday.")
    cli.main(
        [
            "source",
            str(f),
            "--anchor",
            "2032-03-01",
            "--author",
            "David",
            "--recipient",
            "Iris",
        ]
    )
    result = json.loads(capsys.readouterr().out)
    assert not result["verified"]
    assert result["captions"] == ["2 maps were sent to Iris by David on 2032-02-29."]
    assert result["readback"] == [result["events"][0]["frame"]]
    assert result["events"][0]["owner"] == "David"


def test_scope_and_unresolved_time():
    missing = cli.source("David sent 2 maps to Iris yesterday.")
    assert missing["readback"][0]["day"] == "unknown"
    uncertain = cli.source(
        "The records did not show that David sent 2 maps to Iris yesterday."
    )
    assert uncertain["deferred"] and not uncertain["captions"]
    conflict = cli.source(
        "David sent 2 maps to Iris. David did not send 2 maps to Iris."
    )
    assert [e["status"] for e in conflict["events"]] == ["conflict", "conflict"]
    assert not conflict["readback"]


def test_offline_feedback_is_optional_and_cannot_alter_offers(tmp_path, capsys):
    # Only event-route weights are needed. A synthetic query points along
    # the event logit's axis. Cache keys have unrelated synthetic vectors.
    for file in ("event.npz", "roles.npz", "direction.npz", "q64b-sign.json"):
        (tmp_path / file).write_bytes(parts(file)[0].read_bytes())
    with np.load(tmp_path / "event.npz", allow_pickle=False) as model:
        row = model["route_weights"][:, 0].astype("<f4")
    path = tmp_path / "query.f32"
    row.tofile(path)
    args = ["decode", str(path), "--weights", str(tmp_path)]
    cli.main(args)
    raw = json.loads(capsys.readouterr().out)
    assert raw["route"] == "event" and raw["selected"] is None
    assert not raw["qualified_day_supported"] and not raw["verified"]
    assert 1 <= raw["diagnostics"]["day_of_month"] <= 28
    assert len(raw["options"]) == 29
    assert {o["frame"]["count"] for o in raw["options"]} == {
        raw["diagnostics"]["count"]
    }
    strings = [o["text"] for o in reversed(raw["options"])]
    values = np.random.default_rng(66342).normal(size=(29, 1024)).astype("<f4")
    cache = tmp_path / "cache.json"
    cache.write_text(json.dumps(strings))
    values.tofile(cache.with_suffix(".f32"))
    cli.main([*args, "--cache", str(cache)])
    result = json.loads(capsys.readouterr().out)
    assert result["options"] == raw["options"]
    choice = result["selected"]
    assert not choice["verified"] and choice["selector"] == "q65e"
    assert raw["options"][choice["index"]]["text"] == choice["caption"]
    assert "day" not in choice["frame"]
    cache.write_text(json.dumps(strings[1:]))
    values[1:].tofile(cache.with_suffix(".f32"))
    with pytest.raises(ValueError, match="offline cache missing"):
        cli.decode(path, tmp_path, cache)


@pytest.mark.parametrize("length", [0, 1024, 2048])
def test_one_nonzero_vector_only(tmp_path, length):
    f = tmp_path / "query.f32"
    np.zeros(length, dtype="<f4").tofile(f)
    with pytest.raises(SystemExit, match="2"):
        cli.main(["decode", str(f), "--weights", str(tmp_path)])


@pytest.mark.parametrize("flag", ["--anchor", "--author", "--recipient"])
def test_bare_channel_has_no_side_information(flag):
    with pytest.raises(SystemExit, match="2"):
        cli.main(["decode", "input.f32", "--weights", "kit", flag, "forbidden"])
