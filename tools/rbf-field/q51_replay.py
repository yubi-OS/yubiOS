"""Replay from a Q51 bundle without APIs. Run at PR 342 revision with one BLAS thread."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from q48_data import digest, save
from q48_model import load
from q51_audit import report
from q51_cross import run as cross
from q51_data import N, generate
from q51_freeze import run as freeze
from q51_geometry import calibrate, evaluate
from q51_model import D
from q51_ontology import measure
from q51_paid import run as pay
from q51_receiver import incremental
from q51_recount import count
from q51_return import check, prepare
from q51_train import train


def replay(path):
    with ZipFile(path) as z, TemporaryDirectory() as tmp:
        root = Path(tmp)

        def restore(name):
            if z.getinfo(name).file_size > 16 * 1024 * 1024:
                raise ValueError(name)
            f = root / name
            f.parent.mkdir(exist_ok=True, parents=True)
            f.write_bytes(z.read(name))

        for key in [
            "means.npy",
            "background.f32",
            "groups.json",
            "word-graph.json",
            "onto.json",
            "word-rows.json",
            "onto-rows.json",
            "bridge.json",
            "extra.json",
        ]:
            restore(key)
        for key in [
            "bridge",
            "extra",
            "pr340",
            "schema",
            "osm",
            "onet",
            "word-rows",
            "onto-rows",
        ]:
            restore(key + ".f32")
        for key in ["group/cross", "group/frames"]:
            for ext in [".f32", ".json"]:
                restore(key + ext)
        for name, n in [("covraw", 52), ("readraw", 50)]:
            restore(name + "/plans.json")
            for j in range(n):
                restore(f"{name}/{j}.f32")
        means = np.load(root / "means.npy", allow_pickle=False)
        bg = (
            np.fromfile(root / "background.f32", "<f4").reshape(740, 1024).astype(float)
        )
        bg /= np.linalg.norm(bg, axis=1, keepdims=True)
        np.testing.assert_allclose(
            means, [bg[:336].mean(0), bg[336:].mean(0)], atol=1e-14
        )
        old, new = root / "covraw", root / "readraw"
        spec = train(old, new, means)
        assert spec == load(D / "model.json")
        save(root / "model.json", spec)
        generate(root)
        assert load(root / "manifest.json") == load(D / "manifest.json")
        calibrate(old, new, root)
        assert digest(root / "frames.json") == digest(D / "frames.json")
        print("Reproduced historical folds, power check and geometry fits.", flush=True)
        for i in range(N):
            assert z.read(f"{i}.json") == (root / f"{i}.json").read_bytes()
            restore(f"{i}.f32")
        blind = freeze(root)
        save(root / "blind.json", blind)
        assert digest(root / "blind.json") == digest(D / "blind.json")
        for i in range(N):
            assert z.read(f"{i}.blind") == (root / f"{i}.blind").read_bytes()
        print(
            "Reproduced acquisition hashes, PyTorch checks, votes and schedules.",
            flush=True,
        )
        pay(root)
        save(root / "results.json", report(root))
        cross(root)
        assert count(root) == load(D / "recount.json")
        assert incremental(root) == load(D / "receiver.json")
        n = prepare(root)
        for j in range(0, n, 240):
            restore(f"retry{j}.f32")
            assert z.read(f"retry{j}.json") == (root / f"retry{j}.json").read_bytes()
        check(root)
        assert load(root / "retry.json") == load(D / "retry.json")
        evaluate(root)
        save(root / "ontology.json", measure(root))
        for key in ["results", "cross", "geometry", "ontology"]:
            name = key + ".json"
            assert load(root / name) == load(D / name), name
        for key in ["receipts", "reports", "contrasts", "stageRows"]:
            name = key + ".json"
            assert z.read(name) == (root / name).read_bytes(), name
        print(
            "Reproduced EV02, sparse delivery, decompositions, ontology controls and frame measurements."
        )


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
