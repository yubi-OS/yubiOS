"""Q59 offline replay. Public receipts by default, optional complete private replay."""

import argparse
import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path

import q59d_bridge
import q59d_evaluate
import q59m_geometry
import q59m_results
import q59m_verify
import q59p_measure
import q59p_transport
import ssm
import torch
from nexus_blind import Offline, prep, propose
from nexus_replay import compare, require
from powers_return import finish
from q53_data import load, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator
from q57_cache import stream
from q59_direct import verify
from q59_fusion import ROOT
from q59m_run import FULL, seal
from turn_run import choose, probes, source


def public():
    for name, actual in (
        ("results", q59m_results.evaluate()),
        ("verify", q59m_verify.evaluate(FULL)),
        ("prose/results", q59p_measure.report()),
        ("discovery/results", q59d_evaluate.report()),
        (
            "discovery/example-receipt",
            q59d_bridge.discover(load(FULL / "discovery/example.json")),
        ),
        ("discovery/journal-lock", q59d_bridge.inventory()[-1]),
        ("prose/citation-lock", q59p_transport.inventory()[-1]),
    ):
        compare(json.loads(json.dumps(actual)), load(FULL / (name + ".json")), name)
        print("Checked", name)


def runtime(folder, weights):
    """Exercise SSM.judge on every matched pair after independent selections."""
    torch.set_num_threads(1)
    gen = Generator(weights)
    src, _, bank, _ = prep(folder)
    cache = Offline({**bank, **stream(folder, "relative")[0]})
    rows = load(folder / "panel.json")
    chosen = load(folder / "selected.json")
    proof = q59m_verify.evaluate(folder)
    summary = {}
    for name in ("q56", "linear59", "focus"):
        reader = ssm._selector(name, folder / "models")
        counts = Counter()
        for i in range(512):
            if i % 16 >= 8:
                continue
            a, b = (rows[j]["text"] for j in (i, i + 8))
            out = ssm.judge(src[a], src[b], gen, cache, weights, selector=reader)
            require(out["reader"] == "event" and not out["verified"], "unsafe judgment")
            selected = [out[k]["selected"] for k in ("premise", "claim")]
            require(
                [o["caption"] for o in selected]
                == [chosen[digest(s)][name] for s in (a, b)],
                "different runtime choices",
            )
            counts[out["decision"]] += 1
            counts["both_eligible"] += all(map(ssm.eligible, selected))
        require(
            counts["contradicted"]
            == proof["readers"][name]["selected"]["raw_contradictions"],
            "source audit drift",
        )
        summary[name] = dict(counts)
    return {"judge": summary, "direct": verify(folder, weights, chosen)}


def check(folder, expected, names):
    for name in names:
        file = name + ".json"
        require(
            sha(folder / file) == sha(expected / file),
            "receipt drift " + str(expected / file),
        )


def rebuild(cache, base):
    torch.set_num_threads(1)
    weights = cache / "weights"
    refs = []
    for tag, public_folder in (
        ("first", ROOT.parent / "turn"),
        ("second", ROOT.parent / "turn/relative"),
        ("challenge", ROOT),
        ("matched", FULL),
    ):
        folder = base / tag
        folder.mkdir()
        for path in (cache / tag).glob("*.f32"):
            shutil.copyfile(path, folder / path.name)
        for name in ("panel.json", "audit.json"):
            shutil.copyfile(public_folder / name, folder / name)
        source(folder)
        propose(weights, folder)
        probes(folder)
        choose(weights, folder, relative=tag != "first")
        check(folder, public_folder, ("lists", "rank", "capture", "head"))
        if tag != "matched":
            refs.append(folder)
        print("Reproduced", tag, "lists and projections")
    seal(weights, refs, folder)
    check(
        folder,
        FULL,
        ("selected", "routes", "order", "probe-lock", "cycle-lock", "menu"),
    )
    require(
        sha(weights / "q59-focus.npz") == sha(folder / "models/q59-focus.npz"),
        "coefficient drift",
    )
    finish(weights, folder)
    check(folder, FULL, ("received", "delivery-lock"))
    batches(
        folder,
        "prose",
        sorted({r["text"] for r in load(FULL / "prose/panel.json")}, key=digest),
    )
    q59p_transport.prepare(folder)
    q59d_bridge.prepare(folder)
    for name, actual in (
        ("geometry", q59m_geometry.report(refs, folder)),
        ("runtime", runtime(folder, weights)),
        ("prose/transport", q59p_transport.measure(folder, weights)),
        ("discovery/journal", q59d_bridge.measure(folder)),
    ):
        compare(actual, load(FULL / (name + ".json")), name)
        print("Reproduced", name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--private", type=Path, help="directory extracted from ssm-q59-full-inputs.zip"
    )
    args = cli.parse_args()
    public()
    if args.private:
        with tempfile.TemporaryDirectory() as tmp:
            rebuild(args.private, Path(tmp))
