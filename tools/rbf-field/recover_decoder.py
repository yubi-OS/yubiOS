"""Rebuild the Q11–Q13 matched source-to-text cosine differences offline."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
OUT = DATA / "recovery-audit/decoder/differences.json"
ARMS = ("48", "96", "192", "rank", "ambient")


def close(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12, equal_nan=False)


def bootstrap(a, seed):
    draws = np.random.default_rng(seed).integers(len(a), size=(10000, len(a)))
    return np.quantile(a[draws].mean(1), [0.025, 0.975])


def chart_draws(n):
    """Vectorized uint32 version of core.mjs mulberry32(34212)."""
    t = np.arange(1, 10000 * n + 1, dtype=np.uint32) * 0x6D2B79F5 + 34212
    t = (t ^ (t >> 15)) * (t | 1)
    t ^= t + (t ^ (t >> 7)) * (t | 61)
    return (((t ^ (t >> 14)).astype(np.uint64) * n) >> 32).reshape(10000, n)


def verify_vectors(rows, scores, arms):
    """Check Q13 binary inputs and term/text binding independently if restored."""
    with ZipFile(DATA / "width/bge-m3-bank.zip") as z:
        vectors = z.read("vectors.f32")
        records = z.read("rows.json")
    field = [i for i, r in enumerate(json.loads(records)) if r["split"] == "field"]
    bank = json.loads(records)
    if len(field) != 254:
        raise ValueError("Q13 field size")
    for j, i in enumerate(field):
        if (
            bank[i]["term"] != rows[j]["term"]
            or sha256(bank[i]["text"].encode()).hexdigest() != rows[j]["gold_sha256"]
        ):
            raise ValueError(f"Q11–Q13 source mismatch at row {j}")

    def unit(raw):
        x = np.frombuffer(raw, "<f4").reshape(-1, 1024).astype(float)
        return x / np.linalg.norm(x, axis=1, keepdims=True)

    x = unit(vectors)[field]
    with ZipFile(DATA / "width/returned-vectors.zip") as z:
        for arm in ARMS:
            rec = arms[arm]
            preds = json.loads((DATA / f"width/width-{arm}.json").read_bytes())
            pairs = [[p["term"], p["text"]] for p in preds]
            order = json.dumps(
                pairs, ensure_ascii=False, separators=(",", ":")
            ).encode()
            raw = z.read(f"returned-{arm}.f32")
            for key, data in [
                ("bank", vectors),
                ("rows", records),
                ("ordered_term_text", order),
                ("returned", raw),
            ]:
                if sha256(data).hexdigest() != rec[key + "_sha256"]:
                    raise ValueError(arm + "/" + key)
            close((x * unit(raw)).sum(1), scores[arm])


def recover(check_vectors):
    hashes = {}

    def read(name):
        raw = (DATA / name).read_bytes()
        hashes[name] = sha256(raw).hexdigest()
        if name.endswith(".jsonl"):
            return [json.loads(s) for s in raw.splitlines()]
        return json.loads(raw)

    rows = read("decoder-ablation-scores.jsonl")
    names = [r["term"] for r in rows]
    if len(names) != 254 or len(set(names)) != 254:
        raise ValueError("Expected 254 distinct terms")
    columns = {}

    def aligned(items):
        if [r["term"] for r in items] != names:
            raise ValueError("Term order drift")

    q11 = read("decoder-ablation-summary.json")
    for n in q11["seeds"]:
        paired = [r["seeds"][str(n)] for r in rows]
        columns[f"Q11_lensed_minus_native_{n}"] = np.array(
            [s["lensed"]["cosine"] - s["native"]["cosine"] for s in paired]
        )
    diffs = np.column_stack(list(columns.values()))
    for part, sample in [
        ("all", diffs),
        ("pilot", diffs[:32]),
        ("remaining", diffs[32:]),
    ]:
        gold = q11[part]["cosine"]
        close(sample.mean(0), [gold["seed_deltas"][str(n)] for n in q11["seeds"]])
        close(sample.mean(), gold["delta"])
        close(bootstrap(sample.mean(1), 34211), gold["ci95"])

    q12 = read("decoder-chart-scores.json")
    aligned(q12["rows"])
    chart = [x["cosines"] for x in q12["rows"]]
    draws = chart_draws(len(chart))
    for arm in ("PC1-3", "PC4-6"):
        shift = np.array([x[arm] - x["decoder48"] for x in chart])
        gold = q12["summary"][arm]
        close(shift.mean(), gold["difference_from_48"])
        close(np.sort(shift[draws].mean(1))[[249, 9749]], gold["ci95"])
        columns["Q12_" + arm + "_minus_decoder48"] = shift

    q13 = read("width/summary.json")
    receipts = read("width/archive-receipts.json")["arms"]
    scores = {}
    for arm, summary in zip(ARMS, q13, strict=True):
        detail = read(f"width/score-{arm}.json")
        aligned(detail["terms"])
        if (
            summary["arm"] != arm
            or summary["seed"] != 34210
            or summary["bank_sha256"] != q13[0]["bank_sha256"]
            or summary["bank_sha256"] != receipts[arm]["bank_sha256"]
            or summary["generated_vectors_sha256"] != receipts[arm]["returned_sha256"]
            or any(summary[k] != v for k, v in detail["summary"].items())
        ):
            raise ValueError("Q13 comparison mismatch " + arm)
        scores[arm] = np.array([r["cosine"] for r in detail["terms"]])
        close(scores[arm].mean(), summary["cosine"])
        shift = scores[arm] - scores["48"]
        close(shift.mean(), summary["delta"])
        close(bootstrap(shift, 34213), summary["paired_ci95"])
        if arm != "48":
            columns[f"Q13_{arm}_minus_48"] = shift
    if check_vectors:
        verify_vectors(rows, scores, receipts)
    values = np.column_stack(list(columns.values()))
    if values.shape != (254, 9) or not np.isfinite(values).all():
        raise ValueError("Invalid deltas")
    payload = {
        "inputs": hashes,
        "columns": list(columns),
        "rows": [
            [name, *row] for name, row in zip(names, values.tolist(), strict=True)
        ],
    }
    return json.dumps(payload, indent=1, allow_nan=False) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--check",
        action="store_true",
        help="Compare against the published file without writing",
    )
    p.add_argument(
        "--vectors", action="store_true", help="Also verify restored Q13 vectors"
    )
    args = p.parse_args()
    text = recover(args.vectors)
    if args.check:
        if OUT.read_bytes() != text.encode():
            raise ValueError("Decoder deltas differ")
    else:
        OUT.parent.mkdir(exist_ok=True, parents=True)
        OUT.write_text(text)
    print(
        "2,286 matched cosine differences checked"
        + (", including Q13 vector replay" if args.vectors else "")
    )
