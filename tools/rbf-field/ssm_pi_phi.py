"""Replay the pi_phi.md audit on the frozen seven-study transfer populations."""

import argparse
import json
from pathlib import Path

import ssm_pi_corpus as corpus
import ssm_pi_cuts as cuts
import ssm_pi_geometry as geometry
import ssm_pi_stages as stages
import ssm_pi_support as support
from q53_data import load, sha
from ssm_constants import compare
from ssm_cross_panel import ROOT

ARCHIVE = ROOT / "pi-phi"
SOURCE_HASH = "3fc389e32fdee7bbc1a5198b292cb9fa0534a42c0655920f60d16b0d4fe0cabe"


def check_source(path):
    text = path.read_text(encoding="utf-8")
    if (
        sha(path) != SOURCE_HASH
        or sum(s.startswith("$$") and s.endswith("$$") for s in text.splitlines()) != 24
    ):
        raise ValueError("pi_phi.md differs from the audited input")


def audit(s, geo, corpus_data):
    for name, d in s.items():
        a = geo[name]
        c = corpus_data["splits"][name]
        for key in ("cosine", "field"):
            x = d["calibration"][key]
            for metric in (
                "positive_separation",
                "both_correct",
                "both_reversed",
                "same_sender",
            ):
                if x["raw"][metric] != a["readers"][key]["unique"][metric]:
                    raise ValueError("unmatched receipt bank")
            if (
                x["raw"]["positive_separation"]
                != x["other_receipts"]["positive_separation"]
            ):
                raise ValueError("paired separation changed")
        if d["stages"]["evidence"]["counts"] != c["sender_table"]:
            raise ValueError("unmatched emission")
        if d["stages"]["receiver"]["correct"] != a["readers"]["field"]["correct"]:
            raise ValueError("unmatched receiver")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="ssm.py pi-phi", description=__doc__, allow_abbrev=False
    )
    parser.add_argument(
        "--raw",
        type=Path,
        help="Unpacked transfer archive to recompute numerical readouts",
    )
    parser.add_argument(
        "--source",
        type=Path,
        help="Optional original pi_phi.md for byte-level identification",
    )
    args = parser.parse_args(argv)
    if args.source:
        check_source(args.source)
        print("Original file matched, 24 displays")

    def replay(name, actual):
        base = load(ARCHIVE / (name + ".json"))
        compare(base, json.loads(json.dumps(actual, allow_nan=False)), name)
        print(name, "passed")
        return base

    replay("cuts", cuts.controls())
    public = replay("corpus", corpus.run())
    replay("support", support.run())
    if args.raw:
        geo = replay("geometry", geometry.run(args.raw))
        st = replay("stages", stages.run(args.raw))
    else:
        geo = load(ARCHIVE / "geometry.json")
        st = load(ARCHIVE / "stages.json")
        print("Using archived geometry and stage aggregates. Use --raw to regenerate.")
    audit(st, geo, public)
    print(
        "pi_phi numerical replay passed" if args.raw else "pi_phi public replay passed"
    )
