"""Opt-in, single-pool Q57 inference. Generated readings are never verified sources."""

import sys
from pathlib import Path

import numpy as np
import ssm
import torch
from q53_data import load, save, sha
from q55b_generate import Generator
from q56v_acquire import verify
from q56v_mutex import choose_one
from q57_cache import stream
from q57_decide import WAVES, read
from q57_gain import acquire, edge_scores, infer, observation, profile, shortlist
from q57_ledger import read as read_source


def source_verdict(lines, query):
    """Only use verified source sentences here. Never substitute decoded captions."""
    return read_source(lines, query, policy="conditional")


def _check(x):
    x = np.asarray(x)
    if x.shape != (1024,) or not np.isfinite(x).all() or np.linalg.norm(x) == 0:
        raise ValueError("expected nonzero finite 1024-dimensional input")
    return x


def decode_pool(
    rows,
    generator,
    selector,
    embeddings,
    fitted,
    *,
    budget=0,
    request=None,
    anchors=None,
):
    """Return original and adjusted readings, clusters and signed messages.

    request(index) returns None if absent or two vectors (timestamp, copy note).
    anchors maps the external note wording to reference embeddings. Budget
    counts unavailable windows too. No supplied pair, direction or scope.
    """
    if not rows or type(budget) is not int or not 0 <= budget <= len(rows):
        raise ValueError("invalid pool or budget")
    if budget and (request is None or anchors is None):
        raise ValueError("missing window provider or reference notes")
    reports = []
    groups = []
    for vector in rows:
        x = _check(vector)
        output = ssm.decode(x, generator, embeddings, selector=selector)
        strings = [o["text"] for o in output["options"]]
        keys = embeddings.get(strings)
        choice = choose_one(selector, x, output, np.stack([keys[t] for t in strings]))
        if output["verified"] or choice["q56"] != output["selected"]["index"]:
            raise ValueError("changed Q56 baseline")
        reports.append(profile(x, output, choice))
        groups.append(output)
    bought = acquire(reports, shortlist(reports), budget)
    windows = [None] * len(rows)
    for i in bought:
        window = request(i)
        if window is not None:
            when, cue = window
            windows[i] = observation(reports[i], _check(when), _check(cue), anchors)
    model = fitted["model"]
    settings = fitted["settings"]
    edges = edge_scores(reports, windows, model)
    indices, clusters, diagnostics, messages = infer(
        reports, windows, model, edges, shrink=settings["shrink"], cut=settings["cut"]
    )
    outputs = [
        {
            "index": i,
            "cluster": cluster,
            "baseline": g["selected"]["index"],
            "caption": g["options"][i]["text"],
            "frame": g["options"][i]["frame"],
            "verified": False,
        }
        for g, i, cluster in zip(groups, indices, clusters, strict=True)
    ]
    return {
        "readings": outputs,
        "bought": bought,
        "messages": messages,
        "diagnostics": diagnostics,
    }


def replay(weights, root):
    torch.set_num_threads(1)
    selector = verify(weights)
    generator = Generator(weights)
    src = stream(root, "source")[0]
    anchors = stream(root, "window")[0]
    feedback, hashes = stream(root, "feedback")
    if hashes != load(root / "rank.json")["feedback"]:
        raise ValueError("return manifest mismatch")
    worlds = read(root)[0]
    seal = load(root / "seal.json")
    for name in ("fit.json", "blind.json"):
        if sha(root / name) != seal["files"][name]:
            raise ValueError("fitted model or predictions changed")
    fitted = load(root / "fit.json")
    trial = load(root / "blind.json")

    class Offline:
        def get(self, strings):
            return {s: feedback[s] for s in strings}

    result = {}
    for w in WAVES:
        checked = 0
        for pool, pred in zip(worlds[w], trial[w], strict=True):

            def request(i, pool=pool):
                stamp = pool[i]["time"]
                return (anchors[stamp], anchors[pool[i]["cue"]]) if stamp else None

            for key, budget in (("vector", 0), ("gain", 4)):
                output = decode_pool(
                    [src[r["text"]] for r in pool],
                    generator,
                    selector,
                    Offline(),
                    fitted,
                    budget=budget,
                    request=request,
                    anchors=anchors,
                )
                if (
                    [r["index"] for r in output["readings"]] != pred["arms"][key]
                    or [r["cluster"] for r in output["readings"]]
                    != pred["info"][key]["labels"]
                    or output["bought"] != pred["info"][key]["bought"]
                    or any(r["verified"] for r in output["readings"])
                ):
                    raise ValueError("end-to-end replay mismatch")
                checked += len(pool)
        result[w] = {"readings_checked": checked, "mismatches": 0, "budgets": [0, 4]}
    save(root / "runtime.json", result)


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
