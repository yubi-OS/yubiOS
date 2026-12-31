"""Q66c planning probe. Reject weak native evidence before buying a menu.

Each array follows the archived Q66b order. Only the frozen Q55b generator
and one vector enter support(). The study reuses Q66b predictions to count
what this filter would preserve. All targets are descriptive on exposed data.
"""

import argparse
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q55_frames import VALUES
from q55_generate import ROUTES, evidence
from q55b_generate import Generator, parse
from q66_switch import matrix
from q66b_probe import ROOT as B

ROOT = B.with_name("q66c")
COLUMNS = ("event", "pair", "verb", "pair_gap", "verb_gap")
SIZES = {"train": 1536, "open": 128, "trial": 3072}
CUTS = (99, 95, 90)
FIELDS = {"pair": (1,), "verb": (2,), "joint": (1, 2), "gaps": (3, 4)}


def support(gen, x):
    """Second identity and best verb support. No cosine queries or paired context."""
    route = ROUTES[evidence(x, gen.router).argmax()]
    blocks = np.split(evidence(x, gen.revised), np.cumsum(list(map(len, VALUES)))[:-1])
    people = np.sort(blocks[0] + blocks[1])
    verbs = np.sort(blocks[2])
    return [
        int(route == "event"),
        *map(
            float,
            (people[-2], verbs[-1], people[-2] - people[-3], verbs[-1] - verbs[-2]),
        ),
    ]


def check(folder, files, receipt):
    hashes = {
        name: h for h, name in (s.split() for s in receipt.read_text().splitlines())
    }
    for name in files:
        if sha(folder / name) != hashes[name]:
            raise ValueError("input drift: " + name)


def calculate(work, weights):
    check(weights, ["event.npz", "roles.npz"], B / "kit.sha256")
    check(work, [k + ".f32" for k in SIZES], B / "numerical.sha256")
    gen = Generator(weights)
    return {
        "columns": COLUMNS,
        "rows": {
            k: [support(gen, x) for x in matrix(work / (k + ".f32"), n)]
            for k, n in SIZES.items()
        },
    }


def calibrate(train, columns, retention):
    """Equivalent to requiring each (1 + #cal <= score)/(n + 1) > alpha/d.

    Calibration covers the complete familiar sample. The native event route
    is checked separately. Rows within a scenario share information.
    """
    if retention not in CUTS or not columns or len(train) != SIZES["train"]:
        raise ValueError("invalid calibration")
    rank = (100 - retention) * (len(train) + 1) // (100 * len(columns))
    if rank < 1:
        raise ValueError("insufficient calibration size")
    return {COLUMNS[j]: sorted(r[j] for r in train)[rank - 1] for j in columns}


def accept(row, thresholds):
    return bool(row[0]) and all(
        row[COLUMNS.index(name)] >= cut for name, cut in thresholds.items()
    )


def answers():
    """Read Q66b dated captions and six-field targets only after fixing cutoffs."""
    gold = load(B / "panel-open.json")["cases"]
    picks = load(B / "open-bare.json")["picks"]
    for target, (_, text, _) in zip(gold, picks, strict=True):
        yield (
            target["regime"],
            text,
            {k: v for k, v in target["fact"].items() if k != "day"},
        )
    captions = load(B / "captions.json")
    for target, r in zip(
        load(B / "trial-labels.json"), load(B / "vector-rows.json"), strict=True
    ):
        yield "trial", captions[r[-1][6]] if r[-1] else None, target["fact"]


def summarize(records):
    if tuple(records["columns"]) != COLUMNS:
        raise ValueError("wrong feature order")
    rows = records["rows"]
    for k, n in SIZES.items():
        a = np.asarray(rows[k])
        if (
            a.shape != (n, len(COLUMNS))
            or not np.isfinite(a).all()
            or not np.isin(a[:, 0], [0, 1]).all()
        ):
            raise ValueError("invalid support table")
    rules = {"no_filter": {}}
    for name, cols in FIELDS.items():
        for target in CUTS:
            rules[f"{name}_{target}"] = calibrate(rows["train"], cols, target)
    groups = {}
    for r, (group, text, gold) in zip(
        rows["open"] + rows["trial"], answers(), strict=True
    ):
        if bool(text) != bool(r[0]):
            raise ValueError("event routing drift")
        parsed = parse(text) if text else None
        if text and parsed is None:
            raise ValueError("malformed decision")
        sample = (r, parsed == gold)
        groups.setdefault(group, []).append(sample)
        if group in ("names", "verbs", "both"):
            groups.setdefault("unsupported", []).append(sample)
    out = {}
    for key, cuts in rules.items():
        result = {}
        for group, panel in groups.items():
            missing = sum(not r[0] for r, _ in panel)
            retained = [ok for r, ok in panel if accept(r, cuts)]
            result[group] = {
                "n": len(panel),
                "missing_route": missing,
                "new_deferrals": len(panel) - missing - len(retained),
                "kept": len(retained),
                "correct": sum(retained),
                "wrong": len(retained) - sum(retained),
            }
        out[key] = {
            "thresholds": cuts,
            "groups": result,
            "calibration_kept": sum(accept(r, cuts) for r in rows["train"]),
        }
    return {
        "field": "Q66b dated six-field selection",
        "calibration": "Q66b familiar train, 192 blocks of 8. Inclusion at threshold. Nominal ranks only.",
        "inputs": {
            k: sha(B / k)
            for k in (
                "numerical.sha256",
                "kit.sha256",
                "panel-open.json",
                "open-bare.json",
                "vector-rows.json",
                "captions.json",
                "trial-labels.json",
            )
        },
        "rules": out,
    }


def replay(work=None, weights=None, *, write=False):
    if (work is None) != (weights is None) or (write and work is None):
        raise ValueError("supply both numerical inputs and weights to regenerate")
    scores = ROOT / "unknown-scores.json"
    result = ROOT / "unknown.json"
    records = load(scores) if work is None else calculate(work, weights)
    report = summarize(records)
    if write:
        save(scores, records)
        save(result, report)
    elif report != load(result) or (
        work is not None and records["rows"] != load(scores)["rows"]
    ):
        raise ValueError("Q66c unknown replay drift")
    return report


# Locked before examining the 640 new vector responses.
SEAL = "78eab07bf4252bad57fd5ddf7674d53cc281cfa9f7716ec3ff7f91fd322feb6d"
SWAPS = ("names", "verbs", "both")


def transfer_stats(rows):
    """Count retained routes. A passed unsupported row cannot earn an exact fact."""
    if sha(ROOT / "unknown.json") != SEAL:
        raise ValueError("threshold drift")
    rules = load(ROOT / "unknown.json")["rules"]
    scores = np.asarray(rows)
    if (
        scores.shape != (640, len(COLUMNS))
        or not np.isfinite(scores).all()
        or not np.isin(scores[:, 0], [0, 1]).all()
    ):
        raise ValueError("malformed transfer scores")
    report = {}
    for name, rule in rules.items():
        kept = [accept(r, rule["thresholds"]) for r in rows]
        groups = {}
        matched = {}
        for i, lab in enumerate(load(ROOT / "labels.json")):
            k = lab["kind"]
            groups.setdefault(k, []).append(i)
            if k in ("known", *SWAPS):
                local = matched.setdefault(lab["block"], {})
                if k in local:
                    raise ValueError("duplicate control")
                local[k] = kept[i]
                if k != "known":
                    groups.setdefault("unsupported", []).append(i)
            else:
                groups.setdefault("familiar", []).append(i)
        if len(matched) != 32 or any(len(m) != 4 for m in matched.values()):
            raise ValueError("expected 32 complete control quartets")
        totals = {}
        for k, idx in groups.items():
            fired = sum(rows[i][0] for i in idx)
            passes = sum(kept[i] for i in idx)
            totals[k] = {
                "n": len(idx),
                "missing_route": len(idx) - fired,
                "new_deferrals": fired - passes,
                "kept": passes,
            }
        report[name] = {
            "groups": totals,
            "known_kept_and_swap_blocked": {
                k: sum(m["known"] and not m[k] for m in matched.values()) for k in SWAPS
            },
            "known_kept_and_all_swaps_blocked": sum(
                m["known"] and not any(m[k] for k in SWAPS) for m in matched.values()
            ),
        }
    return report


def transfer(work=None, weights=None, *, write=False):
    if (work is None) != (weights is None) or (write and work is None):
        raise ValueError("supply transfer folder and weights to regenerate")
    path = ROOT / "unknown-transfer.json"
    if work is None:
        saved = load(path)
        rows, digest = saved["rows"], saved["queries.f32"]
    else:
        check(weights, ["event.npz", "roles.npz"], B / "kit.sha256")
        if sha(work / "queries.json") != sha(ROOT / "queries.json"):
            raise ValueError("wrong order")
        gen = Generator(weights)
        rows = [support(gen, x) for x in matrix(work / "queries.f32", 640)]
        digest = sha(work / "queries.f32")
    summary = {
        "target": "coverage, not reranked accuracy",
        "queries.f32": digest,
        "queries.json": sha(ROOT / "queries.json"),
        "labels.json": sha(ROOT / "labels.json"),
        "unknown.json": SEAL,
        "columns": list(COLUMNS),
        "rows": rows,
        "rules": transfer_stats(rows),
    }
    if write:
        save(path, summary)
    elif summary != load(path):
        raise ValueError("Q66c transfer drift")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--work", type=Path, help="Q66b private inputs")
    mode.add_argument("--transfer", type=Path, help="Q66c private inputs")
    mode.add_argument(
        "--transfer-replay", action="store_true", help="Replay Q66c public scores"
    )
    parser.add_argument("--weights", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.transfer or args.transfer_replay:
        summary = transfer(args.transfer, args.weights, write=args.write)
    else:
        summary = replay(args.work, args.weights, write=args.write)
    for rule, values in summary["rules"].items():
        print(rule, {k: v["kept"] for k, v in values["groups"].items()})
