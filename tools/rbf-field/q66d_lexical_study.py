"""OMN-263. Run only against authorized private trial data. Store scalars only."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import numpy as np
import q66d_lexical as codec
from q53_data import load, save, sha
from q55b_generate import parse
from q66b_transport import similarity
from q66c_keys import add
from q66c_pipeline import observations
from q66c_run import choose
from q66d_residual import ROOT, ROWS, TRIAL, bank
from q66d_residual_score import target
from ssm import _selector

OUTPUT = ROOT / "lexical.json"
DIFFERENCES = ROOT / "lexical-differences.json"


def packets(text, x, stats, times, order):
    outputs = {}
    start = perf_counter_ns()
    evidence = codec.proxy(text)
    times["proxy"].append(perf_counter_ns() - start)
    for compact in (False, True):
        label = "compact" if compact else "lossless"
        for lex in (False, True) if order % 2 == 0 else (True, False):
            mode = label + ("_lexical" if lex else "_legacy")
            channel = evidence if lex else None
            start = perf_counter_ns()
            frame = codec.pack(text, x, compact, lexical=channel)
            split = perf_counter_ns()
            restored, y, z = codec.unpack(frame)
            end = perf_counter_ns()
            times[mode + "_pack"].append(split - start)
            times[mode + "_unpack"].append(end - split)
            if (
                restored != text
                or channel != z
                or (not compact and x.tobytes() != y.tobytes())
            ):
                raise ValueError("lossless component changed")
            stats[mode].update(
                records=1,
                bytes=len(frame),
                exact_text=1,
                exact_cls=int(x.tobytes() == y.tobytes()),
                exact_terms=int(lex and channel == z),
            )
            outputs[mode] = y, z
        if (
            outputs[label + "_legacy"][0].tobytes()
            != outputs[label + "_lexical"][0].tobytes()
        ):
            raise ValueError("adding lexical data changed the dense row")
    return outputs["compact_lexical"]


def sources(base, *, prepare=False):
    keys = bank(base)
    original = set(keys)
    add(keys, base / "prior", "diagnostics")
    add(keys, base / "extension", "refs")
    rows = load(TRIAL / "orders.json")
    words = load(TRIAL / "captions.json")
    needed = {words[k] for i in ROWS if rows[i] for k in rows[i][1][rows[i][0][0]][0]}
    missing = sorted(needed - keys.keys())
    path = base / "extension" / "lexical.json"
    if prepare:
        if path.exists():
            raise FileExistsError("existing private stream")
        save(path, missing)
        print("new CLS keys", len(missing))
    else:
        if load(path) != missing:
            raise ValueError("private key stream drift")
        add(keys, path.parent, "lexical")
    return keys, rows, words, set(missing), original


def comparisons(base, weights):
    strings, raw = observations(base / "trial")
    selector = _selector("q65e", weights)
    keys, rows, words, refreshed, original = sources(base)
    gold = load(TRIAL / "reports-gold.json") + load(TRIAL / "open-gold.json")
    with np.load(TRIAL / "differences.npz", allow_pickle=False) as saved:
        differences = saved["direct"]
    times = defaultdict(list)
    stats = defaultdict(Counter)
    scores = defaultdict(Counter)
    cos_drift = []
    shifts = []
    values = {}
    for order, i in enumerate(ROWS):
        x = raw[i]
        y, terms = packets(strings[i], x, stats, times, order)
        cos_drift.append(1 - similarity(x, y))
        receipt = {"one_minus_compact_cosine": cos_drift[-1]}
        values[str(i)] = receipt
        group = "controlled" if i < 5120 else "open"
        count = scores[group]
        count["n"] += 1
        if rows[i] is None:
            count["no_route"] += 1
            continue
        mapping, menus, *_ = rows[i]
        ids, j, _, index = menus[mapping[0]]
        captions = [words[k] for k in ids]
        if len(ids) != 29:
            raise ValueError("menu width")
        frames = [parse(c) for c in captions]
        # Compare a fixed +0.10 source-derived score with the same dense cosine.
        # Never label this an information-matched bare-vector selector.
        lexical = np.array([codec.similarity(terms, codec.proxy(c)) for c in captions])
        first, u = choose(x, captions, selector, keys)
        second, v = choose(y, captions, selector, keys)
        # Some keys were re-embedded. Control for provider drift by comparing
        # lexical and compact paths against exactly the same reloaded bank.
        dense = u - u[j]
        archived = differences[index]
        errors = dense - archived
        fixed = [k for k, c in enumerate(captions) if c in original]
        corrected_errors = errors[fixed] - errors[fixed[0]] if fixed else errors[fixed]
        if first != j or not np.allclose(corrected_errors, 0, atol=1e-10, rtol=0):
            raise ValueError("frozen selector or original-bank ordering changed")
        receipt.update(max_absolute_archive_shift=float(np.max(np.abs(errors))))
        a, b = int(np.argmax(dense)), int(np.argmax(dense + 0.1 * lexical))
        truth = target(gold[i])
        count.update(
            routed=1,
            archived_q65e=int(frames[j] == truth),
            cosine=int(frames[a] == truth),
            fusion=int(frames[b] == truth),
            changed=int(frames[a] != frames[b]),
            repairs=int(frames[a] != truth == frames[b]),
            losses=int(frames[a] == truth != frames[b]),
        )
        count["refreshed_menus"] += int(any(c in refreshed for c in captions))

        count.update(
            rescored=1,
            archive_drift=int(np.max(np.abs(errors)) > 1e-10),
            archive_cosine_changes=int(frames[a] != frames[int(np.argmax(archived))]),
            archive_fusion_changes=int(
                frames[b] != frames[int(np.argmax(archived + 0.1 * lexical))]
            ),
            q65e=int(frames[first] == truth),
            compact=int(frames[second] == truth),
            changed_q65e=int(frames[first] != frames[second]),
            changed_direction=int(frames[first]["actor"] != frames[second]["actor"]),
            changed_verb=int(frames[first]["verb"] != frames[second]["verb"]),
            changed_sign=int(frames[first]["negative"] != frames[second]["negative"]),
            changed_fields_by_fusion=sum(
                frames[a][field] != frames[b][field] for field in frames[a]
            ),
            compact_cosine_changes=int(frames[a] != frames[int(np.argmax(v))]),
            compact_fusion_changes=int(
                frames[b] != frames[int(np.argmax(v + 0.1 * lexical))]
            ),
        )
        shifts.append(float(np.max(np.abs(v - u))))
        receipt.update(
            compact_minus_original_at_q65e=float(v[first] - u[first]),
            max_absolute_menu_shift=shifts[-1],
            compact_winner_minus_q65e=float(u[second] - u[first]),
            dense_gap_for_fused_choice=float(u[b] - u[a]),
            lexical_gap_for_fused_choice=float(lexical[b] - lexical[a]),
        )
    return {
        "new_cls_keys": len(refreshed),
        "lexical_cls_sha256": sha(base / "extension" / "lexical.f32"),
        "packets": dict(stats),
        "scores": dict(scores),
        "max_compact_delta": float(np.max(np.abs(shifts))),
        "max_one_minus_cosine": max(cos_drift),
        "median_ns": {k: median(v) for k, v in times.items()},
    }, values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("weights", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        sources(args.base, prepare=True)
        return
    result, values = comparisons(args.base, args.weights)
    if args.write:
        save(DIFFERENCES, values)
        save(OUTPUT, {**result, "differences": sha(DIFFERENCES)})
    else:
        prior = load(OUTPUT)
        if sha(DIFFERENCES) != prior["differences"]:
            raise ValueError("damaged scalar receipt")
        for k in ("packets", "scores", "new_cls_keys", "lexical_cls_sha256"):
            if result[k] != prior[k]:
                raise ValueError("changed " + k)
        frozen = load(DIFFERENCES)
        if frozen.keys() != values.keys():
            raise ValueError("scalar row IDs")
        for i, row in values.items():
            if row.keys() != frozen[i].keys():
                raise ValueError("scalar schema")
            for k, v in row.items():
                np.testing.assert_allclose(frozen[i][k], v, rtol=0, atol=1e-10)
    print(result)


if __name__ == "__main__":
    main()
