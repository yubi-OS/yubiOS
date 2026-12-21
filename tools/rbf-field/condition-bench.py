"""Single-query CPU latency, warmed weights, interleaved order, identical 32 inputs."""

import argparse
import json
from pathlib import Path
import time

import numpy as np
import torch

from condition import ARCHIVE, Reader, bank, words


def run(work):
    torch.set_num_threads(1)
    readers = {a: Reader(work, a) for a in "ABCDE"}
    _, x, _, q = bank()
    times = {a: [] for a in readers}
    schedule = list(readers)
    for reader in readers.values():
        reader(x[q[:1]])
    for i, j in enumerate(q[:32]):
        for arm in schedule:
            start = time.perf_counter_ns()
            text = readers[arm](x[[j]])[0]
            ms = (time.perf_counter_ns() - start) / 1e6
            times[arm].append([ms, len(words(text)), text])
        schedule = schedule[1:] + schedule[:1]
    stats = {}
    for arm, items in times.items():
        ms = np.array([t[0] for t in items])
        tokens = sum(t[1] for t in items)
        stats[arm] = dict(
            median_ms=float(np.median(ms)),
            total_ms=float(ms.sum()),
            tokens=tokens,
            tokens_s=tokens * 1000 / float(ms.sum()),
            speed_vs_A=sum(t[0] for t in times["A"]) / float(ms.sum()),
        )
    return dict(torch=str(torch.__version__), threads=1, batch=1, stats=stats, raw=times)


def repeated(work):
    runs = [run(work) for i in range(5)]
    rank = sorted(range(5), key=lambda i: runs[i]["stats"]["A"]["total_ms"])
    rep = runs[rank[2]]
    for arm in "ABCDE":
        r = rep["stats"][arm]
        for metric in ("median_ms", "tokens_s", "total_ms", "speed_vs_A"):
            v = [run["stats"][arm][metric] for run in runs]
            r[metric] = float(np.median(v))
            r[metric + "_range"] = [min(v), max(v)]
        assert len(set(run["stats"][arm]["tokens"] for run in runs)) == 1

    rep["trials"] = [{a: [x[0] for x in run["raw"][a]] for a in "ABCDE"} for run in runs]
    rep["summary"] = "Medians and ranges of five runs. Raw example uses median baseline total time."
    return rep


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--work", type=Path, default=ARCHIVE)
    a = p.parse_args()
    a.output.write_text(json.dumps(repeated(a.work), indent=2) + "\n")
