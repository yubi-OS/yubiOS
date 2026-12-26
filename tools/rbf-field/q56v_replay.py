"""Offline validation, with fresh output files for every stage of the experiment."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import q56v_acquire
import q56v_gate
import q56v_ledger
import q56v_pairs
import q56v_rank
import q56v_read
import q56v_stats
from q53_data import save, sha
from q55_data import batches
from q56v_acquire import D


def replay(weights, prior, cache):
    if not __debug__:
        raise RuntimeError("assertions required")
    with tempfile.TemporaryDirectory() as temporary:
        dest = Path(temporary)

        def compare(*files):
            for f in files:
                if sha(dest / f) != sha(D / f):
                    raise ValueError("different " + f)
                print("Matched", f)

        for path in [*cache.glob("source*.f32"), *cache.glob("feedback*.f32")]:
            shutil.copyfile(path, dest / path.name)
        batches(dest, "source", q56v_acquire.inventory(dest))
        q56v_acquire.prepare(weights, dest)
        compare("lists.json")
        save(dest / "streams.json", q56v_acquire.collect(dest)[-1])
        compare("streams.json")
        q56v_rank.rank(weights, dest)
        compare("choices.json", "seal.json")
        q56v_read.read(weights, dest)
        compare("rows.json")
        q56v_stats.report(dest)
        q56v_pairs.analyze(dest)
        q56v_gate.run(weights, prior, dest)
        (dest / "ledger.json").write_text(
            json.dumps(q56v_ledger.report(), indent=2) + "\n", encoding="utf-8"
        )
        compare("results.json", "pairs.json", "gate.json", "ledger.json")


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
