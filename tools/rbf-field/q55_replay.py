"""Offline replay against the frozen proposal, selection and outcome hashes."""

import shutil
import sys
import tempfile
from pathlib import Path

import q55_audit
import q55_checks
import q55_freeze
import q55b_audit
import q55b_regression
import q55b_run
from q53_data import load, sha
from q55_data import D


def replay(old, prior, cache):
    if not __debug__:
        raise RuntimeError("assertions are required")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for mask in (
            "*.npz",
            "language.json",
            "eval*.json",
            "eval*.f32",
            "pick*.f32",
            "fresh*.json",
            "fresh*.f32",
            "verify*.f32",
            "check*.f32",
            "replication-fit.json",
            "fit.json",
        ):
            for f in cache.glob(mask):
                shutil.copyfile(f, root / f.name)

        def verify(f):
            if sha(root / f) != sha(D / f):
                raise ValueError(f"changed {f}")
            print("Matched", f, flush=True)

        verify("fit.json")
        q55_freeze.prepare(old, prior, root)
        if sha(root / "proposals.json") != load(D / "candidates.json")["proposals"]:
            raise ValueError("changed candidate lists")
        q55_freeze.freeze(old, prior, root)
        verify("seal.json")
        q55_audit.run(old, prior, root)
        q55_checks.run(old, prior, root)
        for f in (
            "results.json",
            "checks.json",
            "authored-returns.json",
            "open-decisions.json",
        ):
            verify(f)
        verify("replication-fit.json")
        q55b_run.prepare(old, prior, root)
        q55b_run.freeze(old, prior, root)
        verify("replication-seal.json")
        q55b_audit.run(old, prior, root)
        verify("replication-results.json")
        verify("replication-rows.json")
        q55b_regression.prepare(old, prior, root)
        q55b_regression.score(old, prior, root)
        verify("regression.json")
        print("All selected returns and audited results matched.")


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
