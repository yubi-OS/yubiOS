"""Verify the compact PR evidence, optionally rebuilding it from private cached data."""

import argparse
import shutil
import tempfile
from pathlib import Path

import powers_chart
import powers_direct
import powers_logic
import powers_reciprocal
import powers_results
import powers_return
import powers_schedule
import powers_series
import powers_stress
import powers_workbook
import torch
from nexus_blind import propose, rank
from nexus_capture import capture
from nexus_field import digest, digest_text, load
from nexus_replay import compare, require
from q55_data import batches

PROJECT = Path(__file__).resolve().parents[2]
BANK = PROJECT / "papers/data/rbf-field"
ROOT = BANK / "powers"


def compact():
    def verify(k, value):
        compare(value, load(ROOT / (k + ".json")), k)

    verify("workbook", powers_workbook.audit())
    verify("series", powers_series.report())
    verify("reciprocal", powers_reciprocal.report(ROOT))
    verify("schedule", powers_schedule.report(BANK / "nexus"))
    verify("stress", powers_stress.report(ROOT, BANK / "nexus"))
    verify("logic", powers_logic.report())
    chart = powers_chart.replay(ROOT)
    require(
        chart["metadata"]["source"] == load(ROOT / "lists.json")["source"],
        "chart inputs",
    )
    require(
        chart["metadata"]["fit_sha256"] == digest(BANK / "q56/fit.json"),
        "reference lock",
    )
    verify("chart", chart)
    summary, signals = powers_results.evaluate(ROOT)
    verify("results", summary)
    verify("signals", signals)
    print(
        "Verified the workbook, series, schedules, chart, all candidate decisions, phase controls, source judgments and readback summaries."
    )


def raw(data, root):
    weights = data / "weights"
    for p in (data / "raw").glob("*.f32"):
        shutil.copyfile(p, root / p.name)
    for name in ("panel.json", "audit.json"):
        shutil.copyfile(ROOT / name, root / name)

    def receipt(*names):
        for name in names:
            require(digest(root / name) == digest(ROOT / name), name + " changed")

    prompts = sorted((r["text"] for r in load(root / "panel.json")), key=digest_text)
    batches(root, "source", prompts)
    propose(weights, root)
    receipt("lists.json")
    rank(weights, root)
    capture(root, weights)
    receipt("rank.json", "geometry.npz", "observations.json", "capture.json")
    powers_return.select(weights, root)
    receipt("selected.json", "cycle-lock.json")
    powers_return.finish(weights, root)
    receipt("received.json", "delivery-lock.json")
    powers_results.write(root)
    compare(powers_direct.verify(root, weights), load(ROOT / "direct.json"), "ambient")
    compare(
        powers_chart.report(data / "work55", data / "work56", root),
        load(ROOT / "chart.json"),
        "PCA",
    )
    print(
        "Rebuilt both readers, input hashes, embedding geometry, returns and reference chart from cached vectors."
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--private", type=Path, help="root directory of the extracted raw replay"
    )
    args = cli.parse_args()
    torch.set_num_threads(1)
    if args.private:
        with tempfile.TemporaryDirectory() as temp:
            raw(args.private, Path(temp))
    compact()
