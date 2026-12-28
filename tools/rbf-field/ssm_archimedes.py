"""G5 replay and opt-in signed comparison of a single vector to two references."""

import argparse
import json
from pathlib import Path

import numpy as np
import ssm_arch_crossed as crossed
import ssm_arch_flow as flow
import ssm_arch_geometry as geometry
import ssm_arch_history as history
import ssm_arch_panel as panel
import ssm_arch_q56 as control
import ssm_codec
from q53_data import load, sha
from q55_data import embeddings
from ssm_arch_panel import OUT, ROOT
from ssm_arch_reader import paired_test, receiver
from ssm_constants import compare


def _load(name):
    return load(OUT / (name + ".json"))


def _validate_metrics(record):
    for name, m in record["readers"].items():
        if (
            m["pairs"] != m["both_correct"] + m["both_reversed"] + m["same_sender"]
            or m["individual_correct"] != 2 * m["both_correct"] + m["same_sender"]
        ):
            raise ValueError("paired totals: " + name)
    counts = record["change"]["registry_counts"]
    compare(record["change"], paired_test(counts))
    if record["change"]["gain"] != record["gained"] - record["lost"]:
        raise ValueError("defective transition count")
    for j, k in enumerate(("offset", "chord")):
        if sum(x[j] for x in counts) != record["readers"][k]["both_correct"]:
            raise ValueError("registry disagreement")


def public():
    rows = list(panel.generate())
    compare(_load("design"), panel.design(rows))
    compare(_load("exchange-lock")["design"], crossed.design(crossed.generate()))
    compare(_load("geometry"), geometry.run())
    capture = _load("capture")
    if (
        sha(ROOT / "fit.json") != capture["fit"]
        or sha(OUT / "design.json") != capture["inventory"]
    ):
        raise ValueError("changed panel or fit")
    for split in ("primary", "replica"):
        for section in ("receipts", "originals"):
            block = _load(split + "-" + section)
            _validate_metrics(block)
            for cell in block.get("grammar", {}).values():
                _validate_metrics(cell)
            if block["hindsight_threshold"] != sum(block["threshold_by_block"]):
                raise ValueError("ceiling disagreement")
        trace = _load(split + "-flow")
        for arm in trace["cross"].values():
            if (
                arm["delivered"] != arm["proposed"] + arm["rescued"] - arm["damaged"]
                or arm["preserved"] != arm["mentions"] - arm["damaged"] - arm["rescued"]
            ):
                raise ValueError("return disagreement")
        if (
            trace["cross"]["chord_chord"]["delivered"]
            != _load(split + "-movement")["return"]["correct"]
        ):
            raise ValueError("endpoint mismatch")
        observed = _load(split + "-originals")["grammar"]
        exchange = _load("exchange")[split][split]
        for cell in panel.ORDER:
            for name in crossed.METHODS:
                compare(exchange[cell][name], observed[cell]["readers"][name])
    if _load("q56")["direction_sha256"] != control.DIRECTION:
        raise ValueError("Q56 check failed")
    return rows


def _packets(bank):
    for text, v in bank.items():
        s, x = ssm_codec.unpack(ssm_codec.pack(text, v))
        if s != text or x.tobytes() != v.tobytes():
            raise ValueError("source packet mismatch")


def replay(rows, raw, exchange=None):
    bank, manifest = embeddings(raw, "arch", panel.inventory(rows))
    lock = _load("capture")
    if manifest != lock["batches"] or len(bank) != lock["rows"]:
        raise ValueError("changed G5 capture")
    _packets(bank)
    compare(_load("q56"), control.run(bank, raw))
    model = load(ROOT / "fit.json")
    for split in ("primary", "replica"):
        cases = [r for r in rows if r["split"] == split]
        for section in ("receipts", "originals"):
            compare(_load(split + "-" + section), flow.classify(cases, bank, section))
        route, movement = flow.flow(cases, bank, model)
        compare(_load(split + "-flow"), route)
        compare(_load(split + "-movement"), movement)
    print("G5 numerical replay passed", len(bank), "lossless records")
    if exchange is not None:
        extra, manifest = embeddings(
            exchange, "arch", crossed.inventory(crossed.generate())
        )
        if manifest != _load("exchange-lock")["batches"]:
            raise ValueError("changed crossover capture")
        _packets(extra)
        compare(_load("exchange"), crossed.run(bank | extra))
        print("Wording exchange passed", len(extra), "lossless records")


def _vector(path):
    if path.stat().st_size != 4096:
        raise ValueError(
            "expected exactly one 1,024-coordinate little-endian float32 vector"
        )
    return np.fromfile(path, dtype="<f4")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw", type=Path, help="unpacked G5 inputs including direction.npz"
    )
    parser.add_argument(
        "--exchange", type=Path, help="unpacked follow-up queries, requires --raw"
    )
    parser.add_argument(
        "--history", type=Path, help="earlier seven-study transfer archive"
    )
    parser.add_argument(
        "--read",
        type=Path,
        nargs=3,
        metavar=("QUERY", "SENDER0", "SENDER1"),
        help="compare a single raw vector to two opposite registered reference vectors",
    )
    a = parser.parse_args(argv)
    if a.read:
        if any((a.raw, a.exchange, a.history)):
            parser.error("choose inference or replay")
        x, left, right = map(_vector, a.read)
        print(json.dumps(receiver([left, right])(x), allow_nan=False))
        return
    if a.exchange and not a.raw:
        parser.error("--exchange requires --raw")
    rows = public()
    print("G5 public designs, geometry, registry tests and count checks passed")
    if a.raw:
        replay(rows, a.raw, a.exchange)
    if a.history:
        if not __debug__:
            parser.error("historical replay requires assertions")
        compare(_load("history"), history.run(a.history))
        print("G5 historical replay passed")


if __name__ == "__main__":
    main()
