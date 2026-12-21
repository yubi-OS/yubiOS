"""Q39 offline scoring. Predictions and BGE-M3 bytes never enter fitting."""

import argparse
import csv
import hashlib
import importlib
import json
import lzma
import re
import tempfile
from pathlib import Path

import numpy as np
import torch
from scipy.spatial.distance import pdist

import condition as c
import reciprocal as ratio
from full_circle import centers, readout

signed = importlib.import_module("signed-reciprocal")
workbook = importlib.import_module("ratio-calibration")
token_f1 = importlib.import_module("decoder-ablation").token_f1
ARMS = [a + s for a in "ABCDE" for s in ("", "n")]


def tokens(text):
    return tuple(re.findall("[a-z0-9]+", text.lower()))


def ordered(pred):
    return list(
        dict.fromkeys(
            s
            for mode in ("direct", "profile")
            for k in ("field", "q15", "q16")
            for s in pred[mode][k]
        )
    )


def assemble(work, dest, arm):
    pred = json.loads((work / (arm + ".json")).read_text())
    texts = json.loads((work / (arm + ".txt")).read_text())
    raw = (work / (arm + ".f32")).read_bytes()
    if ordered(pred) != texts or len(raw) != 4096 * len(texts):
        raise ValueError("return alignment")
    (dest / (arm + ".json")).write_bytes((work / (arm + ".json")).read_bytes())
    (dest / (arm + ".f32.xz")).write_bytes(lzma.compress(raw, preset=3))


def control(f):
    with tempfile.TemporaryDirectory() as tmp:
        workbook.run(c.ROOT.parents[1] / "ratios-of-ratios.xlsx", Path(tmp))
        records = list(csv.DictReader(open(Path(tmp) / "held-out-rungs.csv")))
    control_rows = ratio.arithmetic(dict(pole=torch.tensor(f.pole), power=f.power))
    correct = [r["true_sign"] == r["predicted_sign"] for r in records if r["view"] == "balance"]
    assert len(control_rows) == len(correct) == 70
    return dict(
        balance=sum(correct),
        inverse=sum(r["sign_correct"] for r in control_rows),
        max_error=max(r["relative_error"] for r in control_rows),
    )


def reciprocals(f, pred, lookup):
    cases = json.loads((ratio.DATA / "input.json").read_text())
    prompts = [case[k] for k in ("reference", "probe") for case in cases]
    result = {}
    for key, folder in (("q15", ratio.DATA), ("q16", ratio.DATA / "signed")):
        x = ratio.load_bank(folder, "source", prompts)
        for chart, fn in (("native", lambda a: a), ("powered", f.chart)):
            ref = fn(x[:7])
            for mode in ("original", "direct", "profile"):
                texts = prompts[7:] if mode == "original" else pred[mode][key]
                y = fn(x[7:] if mode == "original" else lookup(texts))
                res = signed.evaluate(ref, y, cases, texts)
                # Assignment with paired partner and common strength supplied.
                paired = [float((y[j] - y[j + 3]) @ (ref[j] - ref[j + 3])) for j in range(3)]
                exact = ratio.readout(ref, y, cases)
                explicit = [ratio.direction(t) for t in texts]
                result[key + "_" + chart + "_" + mode] = dict(
                    sides=res["correct_sides"],
                    swaps=res["complete_swaps"],
                    equality_bias=res["equality_score"],
                    null=res["reference_swap_null"],
                    scores=[a["score_log2"] for a in res["rows"]],
                    paired_margins=paired,
                    paired_correct=sum(v > 1e-12 for v in paired),
                    nearest_exact=sum(z["correct"] for z in exact),
                    explicit=explicit,
                    identical=res["identical_swap_texts"],
                )
    return result


def measure(root, names):
    f = c.Frame()
    rows, raw, refs, field = c.bank()
    families = np.array([r["family"] for r in rows])
    x = c.unit(raw)
    gold = [rows[i]["text"] for i in field]
    terms = [rows[i]["term"] for i in field]
    training = {tokens(rows[i]["text"]) for i in refs}
    chord = float(np.median(pdist(x[refs])))
    rng = np.random.default_rng(34239)
    draw = rng.integers(len(field), size=(10000, len(field)))
    ci = lambda a: np.quantile(a[draw].mean(1), [0.00625, 0.99375]).tolist()
    result = dict(seed=34210, n=254, workbook=control(f), arms={})
    cosines, details, tests = {}, [], {}
    for arm in names:
        pred = json.loads((root / (arm + ".json")).read_text())
        assert pred["arm"] == arm and pred["terms"] == terms
        texts = ordered(pred)
        buf = lzma.decompress((root / (arm + ".f32.xz")).read_bytes())
        vectors = c.unit(np.frombuffer(buf, "<f4").reshape(len(texts), 1024))
        table = dict(zip(texts, vectors, strict=True))
        lookup = lambda words: np.stack([table[w] for w in words])
        direct = pred["direct"]["field"]
        assert len(direct) == 254 and len(pred["profile"]["field"]) == 32
        returned = lookup(direct)
        first32 = {}
        for mode in ("direct", "profile"):
            z = lookup(pred[mode]["field"][:32])
            first32[mode] = [
                float(np.mean((x[field[:32]] * v).sum(1))) for v in (z, np.roll(z, 1, axis=0))
            ]
        scores = (x[field] * returned).sum(1)
        cosines[arm] = scores
        token = [token_f1(a, b) for a, b in zip(gold, direct)]
        copies = [tokens(t) in training and tokens(t) != tokens(g) for g, t in zip(gold, direct)]
        exact = [tokens(g) == tokens(t) for g, t in zip(gold, direct)]
        cues = [
            set(
                re.findall(
                    r"[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[0-9]+", t.lower() if t.isupper() else t
                )
            )
            for t in terms
        ]
        cue_hits = [
            bool({w.lower() for w in v if len(w) > 2} & set(tokens(t)))
            for v, t in zip(cues, direct)
        ]
        measurements = {}
        for chart, fn in (("native", lambda a: a), ("powered", f.chart)):
            points = fn(np.vstack((x, returned)))
            query = np.arange(254) + len(x)
            vote, keys, _, _ = readout(points, refs, query, families)
            _, orig, _, _ = readout(points, refs, field, families)
            matches = [a == b for a, b in zip(keys, orig)]
            measurements[chart] = dict(
                families=int((vote == families[field]).sum()),
                patterns=sum(matches),
                packing=len(centers(points[query], chord)),
            )
            if chart == "powered":
                for j, i in enumerate(field):
                    details.append(
                        [
                            arm,
                            terms[j],
                            families[i],
                            vote[j] or "-",
                            int(matches[j]),
                            int(copies[j]),
                            int(cue_hits[j]),
                            round(token[j], 7),
                            round(scores[j], 7),
                        ]
                    )
        probe = reciprocals(f, pred, lookup)
        tests[arm] = probe
        result["arms"][arm] = dict(
            parameters=pred["parameters"],
            first32=first32,
            cosine=float(scores.mean()),
            token_f1=float(np.mean(token)),
            exact=sum(exact),
            verbatim=sum(a == b for a, b in zip(gold, direct)),
            copies=sum(copies),
            name_cues=sum(cue_hits),
            **measurements,
            unique_returns=len(texts),
            ordered_text_sha256=hashlib.sha256(
                json.dumps(texts, ensure_ascii=False, separators=(",", ":")).encode()
            ).hexdigest(),
            return_sha256=hashlib.sha256(buf).hexdigest()
        )
        print(arm, result["arms"][arm]["cosine"], measurements["powered"], flush=True)
    for arm, values in cosines.items():
        if arm.endswith("n"):
            continue
        delta = values - cosines["A"]
        r = result["arms"][arm]
        r.update(delta=float(delta.mean()), simultaneous_ci=ci(delta))
        if arm + "n" in cosines:
            gap = values - cosines[arm + "n"]
            r["powered_minus_native"] = [
                float(gap.mean()),
                *np.quantile(gap[draw].mean(1), [0.025, 0.975]).tolist(),
            ]
    return result, tests, details


def save(dest, values):
    result, tests, details = values
    dest.mkdir(exist_ok=True, parents=True)
    for name, data in (("results", result), ("orientation", tests)):
        (dest / (name + ".json")).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    with open(dest / "terms.csv", "w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow("arm term family vote pattern copy cue token_f1 cosine".split())
        w.writerows(details)


def compare(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for k, v in a.items():
            compare(v, b[k])
    elif isinstance(a, list):
        for i, j in zip(a, b, strict=True):
            compare(i, j)
    elif isinstance(a, float):
        assert abs(a - b) < 1e-8, (a, b)
    else:
        assert a == b, (a, b)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["score", "check", "pack"])
    p.add_argument("--out", type=Path, default=c.ARCHIVE)
    p.add_argument("--work", type=Path)
    p.add_argument("--bank", type=Path, default=c.ARCHIVE)
    p.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    args = p.parse_args()
    if args.mode == "pack":
        for arm in args.arms:
            assemble(args.work, args.out, arm)
            if arm[0] != "E":
                import io

                ck = torch.load(args.work / (arm + ".pt"), map_location="cpu", weights_only=True)
                stream = io.BytesIO()
                torch.save({key: ck[key] for key in ("vocab", "topics", "model")}, stream)
                (args.out / (arm + ".pt.xz")).write_bytes(
                    lzma.compress(stream.getvalue(), preset=3)
                )
    else:
        values = measure(args.bank, args.arms)
        if args.mode == "check":
            for key, actual in zip(["results", "orientation"], values):
                compare(json.loads((c.ARCHIVE / (key + ".json")).read_text()), actual)
            with tempfile.TemporaryDirectory() as tmp:
                save(Path(tmp), values)
                assert (Path(tmp) / "terms.csv").read_bytes() == (
                    c.ARCHIVE / "terms.csv"
                ).read_bytes()
        else:
            save(args.out, values)
