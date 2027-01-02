"""Isolated replay from the Q47 input ZIP, with byte-for-byte comparisons."""

from pathlib import Path
import os, sys, shutil, subprocess, tempfile, zipfile
from q47_model import D, load


def replay(archive):
    src = Path(__file__).resolve().parent
    folder = D.relative_to(src.parents[1])
    files = (
        set(load(D / "inputs.json"))
        | set(load(D / "returns.json"))
        | set(load(D / "lock.json")["inputs"])
    )
    files.remove("papers/data/rbf-field/survival/lock.json")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        t = root / "tools/rbf-field"
        d = root / folder
        t.mkdir(parents=True)
        d.mkdir(parents=True)
        for p in src.glob("*.py"):
            shutil.copy2(p, t)
        (d.parent / "survival").mkdir()
        shutil.copy2(D.parent / "survival/lock.json", d.parent / "survival")
        with zipfile.ZipFile(archive) as z:
            assert set(z.namelist()) == files and len(z.namelist()) == len(files)
            z.extractall(root)
        for i in range(42):
            for p in (root / "fresh" / str(i)).glob("*.json"):
                if p.stem in ("returns", "alternate", "extra"):
                    shutil.copy2(p, root / "hold47" / str(i))

        def run(script, *args):
            subprocess.run(
                [sys.executable, str(t / ("q47_" + script + ".py")), *args],
                cwd=root,
                env=dict(
                    os.environ,
                    PYTHONPATH=str(t),
                    OPENBLAS_NUM_THREADS="1",
                    OMP_NUM_THREADS="1",
                    MKL_NUM_THREADS="1",
                ),
                check=True,
            )

        def check(*names):
            for name in names:
                file = name + ".json"
                if (D / file).read_bytes() != (d / file).read_bytes():
                    raise ValueError("replay mismatch " + file)
                print("verified", file, flush=True)

        run("model")
        check("lock")
        run("data")
        run("freeze", "predict")
        check("inputs", "predict")
        run("freeze", "paid")
        check("paid")
        run("freeze", "back")
        check("returns", "back")
        run("audit", "--write")
        check("results")
        run("information", "--write")
        check("information")
        run("queue", "--write")
        check("queue")


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
