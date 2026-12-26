"""Offline Q54 feedback replay. Input directories are copied before regeneration.

Run python tools/rbf-field/q54_feedback_replay.py work53 work54.
The private feedback bundle contains the required caches. No live credentials.
"""

import shutil
import sys
import tempfile
from pathlib import Path

import q54_beam_audit as beam
import q54_judgments as paired
from q53_data import load, sha
from q54_data import D
from q54_feedback_check import check


def replay(old, source):
    if not __debug__:
        raise RuntimeError("enable assertions")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "audit"
        root.mkdir()
        for pat in (
            "*.npz",
            "loop*.f32",
            "return*.f32",
            "natural*.f32",
            "counter*.f32",
            "natural*.json",
            "counter*.json",
            "decoder-plan.json",
            "decoder-rows.json",
            "caption-map.json",
            "calls.json",
            "free.json",
            "fit.json",
        ):
            for f in source.glob(pat):
                shutil.copyfile(f, root / f.name)

        def verify(name):
            if sha(root / name) != sha(D / name):
                raise ValueError("mismatch " + name)
            print("Matched", name, flush=True)

        verify("fit.json")
        beam.prepare(old, root)
        beam.run(old, root)
        verify("feedback.json")
        independent = check(old, root)
        assert independent["verified_choices"] == 192
        print("Independent recount matched 192 selections.", flush=True)
        paired.prepare(old, root)
        paired.freeze(old, root)
        verify("return-seal.json")
        paired.run(old, root)
        for name in ("judgments.json", "decision-rows.json"):
            verify(name)
        rows = load(root / "decision-rows.json")
        summary = load(root / "judgments.json")
        for panel, items in rows.items():
            for method in paired.ARMS:
                stat = summary[panel][method]
                assert sum(r[method] == r["gold"] for r in items) == stat["gold"]
                assert sum(r[method] == r["source"] for r in items) == stat["agreement"]
        print("Offline replay complete. All decisions matched.")


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
