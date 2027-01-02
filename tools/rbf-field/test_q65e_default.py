"""Run the standard installation and published Q65e example through the CLI."""

import json
import shutil
from zipfile import ZipFile

import numpy as np
import pytest
import ssm
import ssm_weights


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def reject(*args, **kwargs):
        pytest.fail("Cached Q65e attempted a network connection")

    monkeypatch.setattr("socket.getaddrinfo", reject)
    monkeypatch.setattr("socket.socket.connect", reject)
    monkeypatch.setattr("socket.socket.connect_ex", reject)


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    root = tmp_path_factory.mktemp("standard")
    kit = root / "weights"
    ssm_weights.install(kit)
    # Read only the shipped offline example. No external requests or secrets.
    archive = root / "kit.zip"
    parts = ssm_weights.DATA / "q65e/inputs"
    with archive.open("wb") as out:
        for part in sorted(parts.glob("ssm-q65e-inputs.zip.part-*")):
            with part.open("rb") as f:
                shutil.copyfileobj(f, out)
    with ZipFile(archive) as z:
        for file in ("query.f32", "cache.json", "cache.f32", "example.txt"):
            (root / file).write_bytes(z.read(file))
    return root


def invoke(capsys, *args):
    assert ssm.main([str(a) for a in args]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["verified"] is False
    return result


def test_default_and_explicit_vector(example, capsys):
    x = example / "query.f32"
    weights = ["--weights", example / "weights"]
    args = [*weights, "--cache", example / "cache.json"]
    auto = invoke(capsys, "decode", x, *args)
    assert auto == invoke(capsys, "decode", x, *args, "--selector", "q65e")
    assert len(auto["options"]) == 29
    assert auto["selected"]["selector"] == "q65e"
    assert auto["selected"]["verified"] is False
    proposals = invoke(capsys, "decode", x, *weights)
    assert proposals["selected"] is None
    assert proposals["options"] == auto["options"]
    for mode in ("q56", "q65e-nine"):
        old = invoke(capsys, "decode", x, *args, "--selector", mode)
        assert old["options"] == auto["options"][:9]
        assert old["selected"]["selector"] == mode.split("-")[0]


def test_both_judge_endpoints(example, capsys):
    x = example / "query.f32"
    args = [
        "judge",
        x,
        x,
        "--weights",
        example / "weights",
        "--cache",
        example / "cache.json",
    ]
    result = invoke(capsys, *args)
    assert result == invoke(capsys, *args, "--selector", "q65e")
    for key in ("premise", "claim"):
        assert result[key]["selected"]["selector"] == "q65e"
        assert len(result[key]["options"]) == 29
        assert result[key]["selected"]["verified"] is False


def test_source_switches(example, capsys):
    args = [
        "events",
        example / "example.txt",
        "--weights",
        example / "weights",
        "--cache",
        example / "cache.json",
    ]
    result = invoke(capsys, *args)
    assert result == invoke(capsys, *args, "--q65e")
    (event,) = result["events"]
    assert event["selection"]["selector"] == "bound-q65e"
    assert event["verified"] is False
    assert event["selection"]["frame"] == result["scope"][0]["frame"]
    with pytest.raises(SystemExit):
        ssm.main([*map(str, args), "--q61", "--q65e"])


def test_legacy_source_switch(example, capsys, monkeypatch):
    import q61_boundary
    import q61_events

    def check(text, model, generator, embeddings, selector):
        assert type(selector).__module__ == "q56_select"
        return {"verified": False, "legacy": True}

    monkeypatch.setattr(q61_boundary, "fit", lambda: None)
    monkeypatch.setattr(q61_events, "decode_events", check)
    out = invoke(
        capsys,
        "events",
        example / "example.txt",
        "--q61",
        "--weights",
        example / "weights",
        "--cache",
        example / "cache.json",
    )
    assert out["legacy"]


def test_short_cache_does_not_change_menu(example, tmp_path, capsys):
    args = ["decode", example / "query.f32", "--weights", example / "weights"]
    menu = invoke(capsys, *args)["options"]
    names = json.loads((example / "cache.json").read_text())
    data = np.fromfile(example / "cache.f32", "<f4").reshape(-1, 1024)
    short = [v["text"] for v in menu[:9]]
    dst = tmp_path / "cache.json"
    dst.write_text(json.dumps(short))
    data[[names.index(t) for t in short]].tofile(dst.with_suffix(".f32"))
    assert ssm.main([*map(str, args), "--cache", str(dst)]) == 2
    assert "offline cache missing 20" in capsys.readouterr().err
    assert (
        len(invoke(capsys, *args, "--cache", dst, "--selector", "q65e-nine")["options"])
        == 9
    )


def test_damaged_checkpoint_is_not_a_legacy_kit(example, tmp_path):
    weights = example / "weights"
    for name in ("direction.npz", "q64b-sign.json"):
        shutil.copyfile(weights / name, tmp_path / name)
    (tmp_path / "q64b-sign.json").write_text("{}")
    with pytest.raises(ValueError, match="polarity mismatch"):
        ssm._selector("auto", tmp_path)
    (tmp_path / "direction.npz").write_bytes(b"broken")
    with pytest.raises(ValueError, match="direction checkpoint mismatch"):
        ssm._selector("auto", tmp_path)
