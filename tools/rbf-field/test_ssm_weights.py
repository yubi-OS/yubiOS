"""Public offline checkpoint checks. No example embeddings required."""

import io
import json

import numpy as np
import pytest
import q61_boundary
import q61_scope
import q63_run
import ssm
import ssm_q53_weights
import ssm_weights as weights
from q53_data import HERE, load
from q55b_generate import Generator

D = weights.DATA


def test_complete_install_and_readers(tmp_path):
    kit = tmp_path / "weights"
    assert weights.install(kit) == 50
    manifest = load(D / "weights/manifest.json")
    assert {str(p.relative_to(kit)) for p in kit.rglob("*") if p.is_file()} == (
        manifest.keys() | weights.ALIASES.keys()
    )
    for alias, name in weights.ALIASES.items():
        assert (kit / alias).read_bytes() == (kit / name).read_bytes()
    Generator(kit)
    assert type(ssm._selector("auto", kit)) is type(ssm._selector("q65e", kit))
    for mode in (
        "q56",
        "projected",
        "relative",
        "linear59",
        "focus",
        "joint60",
        "q62",
        "q62b",
        "q63",
        "q62b-wide",
        "q64",
        "q64b",
    ):
        assert ssm._selector(mode, kit) is not None
    with pytest.raises(FileExistsError):
        weights.install(kit)


def test_replay_kit(tmp_path):
    kit = tmp_path / "minimal"
    weights.install(kit, replay=True)
    assert q63_run.lock(kit) == load(D / "q63/fit.json")
    assert ssm._selector("q64b", kit) is not None


def test_reject_changed_part_and_bad_receipt(tmp_path):
    name = "language.npz"
    p, q = weights.parts(name, tmp_path)
    p.parent.mkdir()
    p.write_bytes(b"abc")
    q.write_bytes(b"def")
    info = load(D / "weights/manifest.json")[name]
    with pytest.raises(ValueError, match="Checkpoint drift"):
        weights.verify_one(name, info, tmp_path)
    name = "direction.npz"
    info = load(D / "weights/manifest.json")[name]
    with pytest.raises(ValueError, match="receipt mismatch"):
        weights.verify_one(name, dict(info, receipt="q60/model.json#model"))


def test_refuse_extra_arrays_and_paths():
    with np.load(D / "weights/archive/q53/parameters0.npz", allow_pickle=False) as z:
        model = dict(z)
    ssm_q53_weights.validate(model)
    with pytest.raises(ValueError):
        ssm_q53_weights.validate(dict(model, bank=np.zeros((1, 1024))))
    for name in ("../reader.npy", "/tmp/test.npy", "test.f32"):
        with pytest.raises(ValueError):
            weights.checked_path(name)
    for x in (np.asarray(["a"], dtype=object), np.asarray([float("nan")])):
        buf = io.BytesIO()
        np.save(buf, x)
        with pytest.raises(ValueError):
            weights.read_arrays("example.npy", buf.getvalue())


def test_q61_archived_cuts_and_scope():
    base = D / "q61"
    sources = D / "weights/archive/q61"
    detectors = {}
    for name, root in (("modifier", base / "modifier"), ("boundary", base)):
        with np.load(sources / f"q61-{name}.npz", allow_pickle=False) as f:
            model = detectors[name] = dict(f)
        expected = load(root / "cuts.json")
        for row in load(root / "panel.json"):
            cuts = [list(x) for x in q61_boundary.spans(model, row["text"])]
            assert cuts == expected[row["id"]]["learned"]
    heads = load(sources / "q61-scope.json")
    models = detectors["boundary"], heads["left"], heads["both"]
    output = {
        row["id"]: q61_scope.filter_spans(models, row["text"])
        for row in load(HERE / "q61_holdout.json")
    }
    assert json.loads(json.dumps(output)) == load(base / "scope.json")["predictions"]
