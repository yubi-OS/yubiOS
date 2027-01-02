"""Exercise Q65b through the offline CLI using only public models and synthetic keys."""

import json
import shutil

import numpy as np
import pytest
import q65b_reader
import ssm
import ssm_weights
from q55b_generate import ROUTES, Generator
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_run import passive
from q65e_reader import Reader as DefaultReader


@pytest.fixture(scope="module")
def kit(tmp_path_factory):
    dest = tmp_path_factory.mktemp("models") / "kit"
    assert ssm_weights.install(dest, q65b=True) == 52
    return dest


def test_q65b_install_uses_q65e_by_default(kit):
    assert type(ssm._selector("auto", kit)) is DefaultReader
    for stem in ("q65", "q65b"):
        file = kit / (stem + ".npz")
        assert ssm_weights.sha(file.read_bytes()) == ssm_weights.receipt(
            stem + "/fit.json#model", ssm_weights.DATA
        )
    for mode in ("q65b", "q65b-nine"):
        assert isinstance(ssm._selector(mode, kit), q65b_reader.Reader)


def test_q65b_rejects_replay_or_corrupt_specialist(tmp_path):
    dest = tmp_path / "rejected"
    with pytest.raises(ValueError, match="replay"):
        ssm_weights.install(dest, replay=True, q65b=True)
    # Isolate the extra Q65b input without altering any released file.
    manifest = ssm_weights.receipt("weights/manifest.json", ssm_weights.DATA)
    sources = {info["receipt"].split("/")[0] for info in manifest.values()}
    for name in sources | {"weights", "q65"}:
        (tmp_path / name).symlink_to(ssm_weights.DATA / name, target_is_directory=True)
    specialist = tmp_path / "q65b"
    specialist.mkdir()
    shutil.copyfile(ssm_weights.DATA / "q65b/fit.json", specialist / "fit.json")
    np.savez(specialist / "q65b.npz", axes=np.zeros((1024, 6)))
    with pytest.raises(ValueError, match="Q65b fit mismatch"):
        ssm_weights.install(dest, data=tmp_path, q65b=True)
    assert not dest.exists()


@pytest.fixture
def inputs(kit, tmp_path):
    generator = Generator(kit)
    # A direction in the released event router drives the real generator.
    row = np.asarray(generator.router["weights"][:, ROUTES.index("event")], dtype="<f4")
    options = AllVerbs(generator).propose(row)["options"]
    assert len(options) == 29
    primary = options[0]
    text = primary["text"]
    key = carrier(text, 0, len(text) - 1)
    texts = [o["text"] for o in options] + passive(primary["frame"])
    rng = np.random.default_rng(654321)
    cache = {t: rng.normal(size=1024) for t in texts}
    cache[key] = row
    vector = tmp_path / "vector.f32"
    row.tofile(vector)
    report = tmp_path / "report.txt"
    report.write_text(text)
    index = tmp_path / "cache.json"
    index.write_text(json.dumps(list(cache)))
    np.asarray(list(cache.values()), dtype="<f4").tofile(index.with_suffix(".f32"))
    return str(vector), report, ["--weights", str(kit), "--cache", str(index)]


@pytest.mark.parametrize("mode,width", [("q65b", 29), ("q65b-nine", 9)])
def test_cli_vector(inputs, capsys, mode, width):
    vector, _, args = inputs
    assert ssm.main(["decode", vector, "--selector", mode, *args]) == 0
    result = json.loads(capsys.readouterr().out)
    assert len(result["options"]) == width
    assert result["selected"]["selector"] == "q65b"
    assert not result["verified"] and not result["selected"]["verified"]


def test_cli_binding_and_defer(inputs, capsys):
    _, report, args = inputs
    cmd = ["events", str(report), "--q65b", *args]
    assert ssm.main(cmd) == 0
    actual = json.loads(capsys.readouterr().out)
    (event,) = actual["events"]
    assert event["selection"]["selector"] == "bound-q65b"
    assert event["selection"]["frame"] == actual["scope"][0]["frame"]
    assert event["readback"] and not event["verified"]
    report.write_text("There is a slight chance Aria sent 2 maps to Hugo.")
    assert ssm.main(cmd) == 0
    deferred = json.loads(capsys.readouterr().out)
    assert deferred["events"] == [] and not deferred["verified"]
    assert deferred["scope"][0]["limitation"]["kind"] == "uncertain"
    with pytest.raises(SystemExit):
        ssm.main([*cmd, "--q65"])
