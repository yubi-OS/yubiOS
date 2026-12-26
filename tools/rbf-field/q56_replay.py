"""Offline refit and replay, with read-only caches and separate scratch outputs."""

import shutil
import sys
import tempfile
from pathlib import Path

import q56_acquire
import q56_pairs
import q56_runtime
import torch
from q53_data import HERE, save, sha
from q55_data import batches
from q56_audit import audit
from q56_fit import fit
from q56_lock import D
from q56_rank import rank
from q56_reference import references


def replay(old, prior, previous, inputs):
    if not __debug__:
        raise RuntimeError("assertions required")
    torch.set_num_threads(1)
    with tempfile.TemporaryDirectory() as scratch:
        dest = Path(scratch)

        def compare(*filenames):
            for file in filenames:
                if sha(dest / file) != sha(D / file):
                    raise ValueError("different " + file)
                print("Matched", file, flush=True)

        for f in inputs.glob("*.f32"):
            shutil.copyfile(f, dest / f.name)
        batches(dest, "new", q56_acquire.prompts())
        q56_acquire.prepare(previous, dest)
        compare("lists.json")
        save(dest / "new-lock.json", q56_acquire.fresh(dest)[-1])
        compare("new-lock.json")
        batches(dest, "matched", list(references()))
        fit(previous, dest)
        compare("fit.json")
        rank(old, prior, previous, dest)
        compare("choices.json")
        audit(old, prior, previous, dest)
        compare("results.json", "rows.json")
        mirrors = sorted((r["text"] for r in q56_pairs.mirrors()), key=q56_pairs.digest)
        batches(dest, "mirror", mirrors)
        q56_pairs.prepare(previous, dest, mirrors)
        compare("mirror-lock.json")
        q56_pairs.rank(dest, mirrors)
        compare("mirror-vectors.json", "mirror-choices.json")
        q56_pairs.analyze(dest)
        compare("mirror-rows.json", "pair-results.json")
        for p in previous.glob("*.npz"):
            shutil.copyfile(p, dest / p.name)
        for p in (old / "hybrid.npz", prior / "contrast.npz"):
            shutil.copyfile(p, dest / p.name)
        for p in HERE.glob("*.py"):
            shutil.copyfile(p, dest / p.name)
        q56_runtime.main(old, prior, previous, dest, dest)
        compare("runtime.json")


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
