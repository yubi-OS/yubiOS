"""Offline Q51b replay. Use one BLAS thread and the packages recorded in the bundle."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import q51b_audit
import q51b_freeze
import q51b_geometry
import q51b_return
import q51b_train
from q48_data import digest
from q48_model import load
from q51b_data import N, generate
from q51b_model import OLD, D


def replay(path):
    with ZipFile(path) as bundle, TemporaryDirectory() as tmp:
        root = Path(tmp)
        old = root / "history"

        def restore(name):
            if bundle.getinfo(name).file_size > 16 * 1024 * 1024:
                raise ValueError(name)
            f = root / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(bundle.read(name))

        def same(name):
            if digest(root / name) != digest(D / name):
                raise ValueError("Changed replay: " + name)

        for key in [
            "means.npy",
            "background.f32",
            "extra.f32",
            "bridge.f32",
            "bridge.json",
            "group/cross.json",
            "group/cross.f32",
            "group/frames.json",
            "group/frames.f32",
        ]:
            restore(key)
        for i, h in load(OLD / "blind.json")["blocks"].items():
            for ext, expected in zip([".f32", ".blind"], h, strict=True):
                f = "history/" + i + ext
                restore(f)
                assert digest(root / f) == expected
        for name in [
            "groups.json",
            "word-graph.json",
            "onto.json",
            "word-rows.json",
            "onto-rows.json",
            "pr340.f32",
            "onet.f32",
            "osm.f32",
            "schema.f32",
            "word-rows.f32",
            "onto-rows.f32",
        ]:
            restore("history/" + name)
        q51b_train.run(old, root)
        same("model.json")
        generate(root)
        same("manifest.json")
        q51b_geometry.prepare(old, root)
        same("stageFit.json")
        print(
            "Reproduced historical selection, stage fits and ontology controls.",
            flush=True,
        )
        for i in range(N):
            restore(f"{i}.f32")
            assert bundle.read(f"{i}.json") == (root / f"{i}.json").read_bytes()
        q51b_freeze.run(root)
        same("blind.json")
        print("Reproduced 288 frozen schedules and margins.", flush=True)
        q51b_audit.run(root)
        q51b_return.run(root)
        same("receivers.json")
        for i in range(0, len(load(root / "rendered.json")), 240):
            restore(f"retry{i}.f32")
        q51b_audit.repeat(root)
        same("retry.json")
        for panel in ["primary", "replication"]:
            same(panel + ".json")
        print(
            "Reproduced EV02, paired intervals, independent counts and return checks.",
            flush=True,
        )
        q51b_geometry.run(root)
        for panel in ["primary", "replication"]:
            same(panel + "-geometry.json")
        print("Reproduced every chart on both panels.", flush=True)


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
