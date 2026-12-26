"""Offline Q52 replay. Use the Q51b and Q52 archives with the PR checkout."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import q52_acceptance
import q52_bridge
import q52_data
import q52_diagnose
import q52_evaluate
import q52_fit
import q52_freeze
import q52_views
from q48_data import digest, save
from q52_model import D


def unpack(z, root, name):
    if z.getinfo(name).file_size > 16 * 1024 * 1024:
        raise ValueError(name)
    f = root / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(z.read(name))


def prepare(old, history, root):
    if (
        digest(old)
        != "85594d523cb35d463a7ba73cd9f5e5dca741960025d808487cd192c697160cef"
    ):
        raise ValueError("expected original Q51b archive")
    with ZipFile(old) as z:
        for i in range(229):
            unpack(z, history, f"history/{i}.f32")
        for i in range(288):
            unpack(z, history, f"{i}.f32")
        for name in [
            "means.npy",
            "weights.npy",
            "background.f32",
            "group/frames.json",
            "group/frames.f32",
            "group/cross.json",
            "group/cross.f32",
        ]:
            unpack(z, history, name)
    root.mkdir(parents=True, exist_ok=True)
    q52_fit.run(history, root)
    q52_data.generate(root)
    for name in ["manifest.json", "fit.json"]:
        assert digest(root / name) == digest(D / name)
    q52_views.prepare(history, root)
    print(
        "Refit reader on Q51 and Q51b. Reproduced weights, split and manifest.",
        flush=True,
    )


def score(new, history, root):
    with ZipFile(new) as z:
        for i in range(0, q52_data.N, 2):
            unpack(z, root, f"pair{i}.f32")
        q52_freeze.run(history, root)
        assert digest(root / "blind.json") == digest(D / "blind.json")
        print("Reproduced all schedules, margins and readback predictions.", flush=True)
        q52_evaluate.run(root)
        count = len(json.loads((root / "groups.json").read_text()))
        for i in range(0, count, 240):
            unpack(z, root, f"return{i}.f32")
        q52_evaluate.retry(root)
        q52_views.run(history, root)
        q52_bridge.generate(root)
        assert digest(root / "bridge-plan.json") == digest(D / "bridge-plan.json")
        for i in range(0, q52_data.N, q52_bridge.BATCH):
            unpack(z, root, f"syntax{i}.f32")
        q52_bridge.run(root)
        q52_diagnose.run(root)
        save(root / "acceptance.json", q52_acceptance.acceptance(root))
        for name in [
            "primary.json",
            "replication.json",
            "views.json",
            "retry.json",
            "bridge.json",
            "diagnosis.json",
            "acceptance.json",
        ]:
            assert (root / name).read_bytes() == z.read(name), name
            assert digest(root / name) == digest(D / name), name
        for name in [
            "reports.json",
            "receipts.json",
            "groups.json",
            "bridge-rows.json",
        ]:
            assert (root / name).read_bytes() == z.read(name), name
        print(
            "Reproduced EV02 receipts, paired statistics, independent recount, all views, return pass, syntax controls, diagnosis and CLI checks.",
            flush=True,
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Replay requires Python assertions enabled")
    with TemporaryDirectory() as tmp:
        history, root = Path(tmp) / "history", Path(tmp) / "study"
        prepare(Path(sys.argv[1]), history, root)
        score(Path(sys.argv[2]), history, root)
