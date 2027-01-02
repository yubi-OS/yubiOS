"""Public recount from ordered differences, with separate private rank verification."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q55_frames import PAST, PEOPLE
from q55b_generate import parse
from q66c_measure import delivered
from q66d_residual import (
    LEX,
    METHODS,
    ROOT,
    ROWS,
    TOL,
    TRIAL,
    VERBS,
    edit,
    initial,
    pick,
)


def validate(t):
    if t["rows"].tolist() != ROWS or t["verbs"].tolist() != list(VERBS):
        raise ValueError("axis order")
    for key, dims in {
        "first": (),
        "first_back": (2,),
        "angles": (2, 3, len(VERBS)),
        "attempt": (2, 3),
        "offset": (2, 3),
        "back": (2, 3),
        "norm": (2, 3),
    }.items():
        v = t[key]
        if v.shape != (len(ROWS), *dims):
            raise ValueError("trace shape")
        limit = 1.0 if key == "angles" else 2.000001
        if key in ("first", "offset", "angles", "norm") and (
            not np.isfinite(v).all() or np.max(abs(v)) > limit
        ):
            raise ValueError("invalid trace scalar")
    if t["attempt"].dtype.kind != "i":
        raise ValueError("attempt type")


def replay(t, i, pair):
    """Reconstruct choices from scores alone, including early stopping and shared offers."""
    _, c = pair
    results = {}
    for h, (name, s) in enumerate(zip(("q65e", "q66c"), pair, strict=True)):
        results[name] = ((parse(s), s, t["first_back"][i, h]), {})
    f = parse(c)
    union = {}
    for h, method in enumerate(METHODS):
        offers = {}
        winner = results["q66c"][0]
        best = 0.0
        n = t["norm"][i, h, 0]
        if n != t["norm"][i, 0, 0] or (not f and n):
            raise ValueError("initial residual")
        short = []
        for k in range(3):
            pos = i, h, k
            j = t["attempt"][pos]
            score = t["angles"][pos]
            gap = t["offset"][pos]
            norm = t["norm"][pos]
            back = t["back"][pos]
            if norm < 0 or abs(n * n - 2 * best - norm * norm) > TOL:
                raise ValueError("residual identity")
            if k and t["attempt"][i, h, k - 1] == -1 and j != -1:
                raise ValueError("proposal after stop")
            if gap > n * n / 2 + TOL or gap < n * n / 2 - 2 - TOL:
                raise ValueError("impossible cosine")
            if j == -1:
                if norm or gap or score.any() or back:
                    raise ValueError("padded proposal")
            else:
                if not f or norm < TOL:
                    raise ValueError("proposal after stop")
                base = VERBS.index(winner[0]["verb"])
                if score[base] != 0:
                    raise ValueError("verb origin")
                if k == 0:
                    short = pick(score, {base}, 3)
                if j != pick(score, set(range(len(VERBS))) - set(short), 1)[0]:
                    raise ValueError("proposal order")
                short.remove(j)
                v = VERBS[j]
                text = edit(f, v)
                choice = ({**f, "verb": v}, text, back)
                if text in union and union[text] != (gap, choice):
                    raise ValueError("inconsistent shared key")
                union[text] = offers[text] = (gap, choice)
                if gap - best > TOL:
                    best, winner = gap, choice
            results[method + str(k + 1)] = winner, offers.copy()
    best = 0.0
    winner = results["q66c"][0]
    for gap, choice in union.values():
        if gap - best > TOL:
            best, winner = gap, choice
    results["union"] = winner, union
    return results


SENDER_FILE = "residual-edits.json"


def public_replay(record, i, pair):
    """Validate only observed edits. The private replay also recomputes ranks."""
    if set(record) != {"row", "q65e_minus_q66c", *METHODS} or record["row"] != ROWS[i]:
        raise ValueError("unexpected sender fields or row")

    def scalar(value):
        if (
            type(value) not in (int, float)
            or not np.isfinite(value)
            or abs(value) > 2.000001
        ):
            raise ValueError("invalid cosine difference")

    results = {}
    for name, start in zip(("q65e", "q66c"), pair, strict=True):
        results[name] = ((parse(start), start, None), {})
    if pair[1]:
        scalar(record["q65e_minus_q66c"])
    elif record["q65e_minus_q66c"] is not None:
        raise ValueError("missing route with cosine")
    f = results["q66c"][0][0]
    union = {}
    for method in METHODS:
        attempts = record[method]
        if not isinstance(attempts, list) or len(attempts) > 3 or (attempts and not f):
            raise ValueError("invalid edit budget")
        best = 0.0
        offers = {}
        winner = results["q66c"][0]
        for k in range(3):
            if k < len(attempts):
                attempt = attempts[k]
                if set(attempt) != {"index", "cosine_minus_q66c"}:
                    raise ValueError("invalid public edit")
                j = attempt["index"]
                if (
                    type(j) is not int
                    or not 0 <= j < len(VERBS)
                    or VERBS[j] == f["verb"]
                ):
                    raise ValueError("invalid edit verb")
                gap = attempt["cosine_minus_q66c"]
                scalar(gap)
                text = edit(f, VERBS[j])
                choice = ({**f, "verb": VERBS[j]}, text, None)
                if text in offers or text in union and union[text] != (gap, choice):
                    raise ValueError("duplicate or inconsistent shared offer")
                union[text] = offers[text] = (gap, choice)
                if gap - best > TOL:
                    best, winner = gap, choice
            results[method + str(k + 1)] = winner, offers.copy()
    best = 0.0
    winner = results["q66c"][0]
    for gap, choice in union.values():
        if gap - best > TOL:
            best, winner = gap, choice
    results["union"] = winner, union
    return results


def receipts(trace):
    """Explicit allowlist. No prototype arrays, norms or unattempted scores."""
    validate(trace)
    records = []
    for i, pair in enumerate(initial()):
        private = replay(trace, i, pair)
        record = {
            "row": ROWS[i],
            "q65e_minus_q66c": float(trace["first"][i]) if pair[1] else None,
        }
        for h, method in enumerate(METHODS):
            records_for_method = []
            for k in range(3):
                pos = i, h, k
                j = int(trace["attempt"][pos])
                if j == -1:
                    break
                records_for_method.append(
                    {
                        "index": j,
                        "cosine_minus_q66c": float(trace["offset"][pos]),
                    }
                )
            record[method] = records_for_method
        if any(
            choice[0][:2] != private[arm][0][:2]
            for arm, choice in public_replay(record, i, pair).items()
        ):
            raise ValueError("private/public choice mismatch")
        records.append(record)
    return records


def read_public(root):
    records = load(root / SENDER_FILE)
    rows = [
        public_replay(r, i, pair)
        for i, (r, pair) in enumerate(zip(records, initial(), strict=True))
    ]
    return records, rows


def target(row):
    f = row["fact"]
    if f["verb"]:
        return f
    v = {w: v for v, w in LEX.items()}.get(row["action"])
    return {**f, "verb": v}


def judge(f, gold):
    if not f:
        return "missing"
    if f == gold:
        return "match"
    if {**f, "negative": not f["negative"]} == gold:
        return "opposite_sign"
    return "different_fact"


def measure(choice, offers, start, text, gold):
    f, caption, back = choice
    ret = parse(back)
    if back and not ret:
        raise ValueError("invalid readback")
    direct = judge(f, gold)
    returned = judge(ret, gold)
    yes = direct == "match"
    after = returned == "match"
    added = f is not None and f["verb"] not in PAST
    c = Counter(
        n=1,
        missing=int(not f),
        literal=int(caption == text),
        direct=int(yes),
        returned=int(after),
        returned_literal=int(back == text),
        returned_missing=int(not ret),
        stable_wrong=int(f is not None and not yes and f == ret),
        frame_change=int(f != ret),
        judgment_drift=int(direct != returned),
        return_loss=int(yes and not after),
        return_repair=int(not yes and after),
        repair=int(yes and start != gold),
        loss=int(not yes and start == gold),
        changed=int(f != start),
        new_verb=int(added),
        unsupported_new_verb=int(added and f["verb"] != gold["verb"]),
        unsupported_verb=int(f is not None and f["verb"] != gold["verb"]),
        substituted_name=int(
            f is not None
            and any(
                gold[k] not in PEOPLE and f[k] != gold[k]
                for k in ("actor", "recipient")
            )
        ),
        offered_exact=int(
            start == gold or any(v[1][0] == gold for v in offers.values())
        ),
        offered_target_verb=int(
            bool(start and start["verb"] == gold["verb"])
            or any(v[1][0]["verb"] == gold["verb"] for v in offers.values())
        ),
        added_positions=len(offers),
        base_positions=29 * int(bool(f)),
        available_predicate=int(gold["verb"] in LEX),
    )
    for prefix, z in (("", f), ("returned_", ret)):
        for field in gold:
            c[prefix + field] = int(bool(z and z[field] == gold[field]))
        c[prefix + "roles"] = int(
            bool(z and all(z[k] == gold[k] for k in ("actor", "recipient")))
        )
    return c


def direct_only(result):
    """Drop all metrics requiring private readback. No imputation."""
    hidden = {
        "stable_wrong",
        "frame_change",
        "judgment_drift",
        "return_loss",
        "return_repair",
    }

    def strip(counts):
        return {
            k: v
            for k, v in counts.items()
            if not k.startswith("returned") and k not in hidden
        }

    return {
        **result,
        "totals": {
            group: {arm: strip(c) for arm, c in arms.items()}
            for group, arms in result["totals"].items()
        },
    }


def score(root=ROOT, private=None):
    manifest = load(root / "residual-inputs.json")
    for name, digest in manifest["trial"].items():
        if sha(TRIAL / name) != digest:
            raise ValueError("archive drift")
    records, rows = read_public(root)
    if private is not None:
        if receipts(private) != records:
            raise ValueError("private/public mismatch")
        rows = [replay(private, i, pair) for i, pair in enumerate(initial())]
    # Only scoring has access to reference answers or original prose.
    labels = load(TRIAL / "reports-gold.json") + load(TRIAL / "open-gold.json")
    reports = load(TRIAL / "reports.json") + load(TRIAL / "open.json")
    caps = load(TRIAL / "captions.json")
    returns = {
        caps[int(k)]: delivered(v, parse(caps[int(k)]))[1]
        for k, v in load(TRIAL / "delivery.json").items()
    }
    orders = load(TRIAL / "orders.json")
    with np.load(TRIAL / "differences.npz", allow_pickle=False) as z:
        gaps = z["direct"]
    max_gap = 0.0
    totals = defaultdict(lambda: defaultdict(Counter))
    keys = defaultdict(set)
    seen = {}
    for ix, (i, arms) in enumerate(zip(ROWS, rows, strict=True)):
        gold = target(labels[i])
        start, s, _ = arms["q66c"][0]
        if start:
            mapping, menus, *_ = orders[i]
            _, j, _, r = menus[mapping[-1]]
            max_gap = max(
                max_gap, float(abs(records[ix]["q65e_minus_q66c"] + gaps[r, j]))
            )
        groups = (
            ["all", "controls"]
            if i < 5120
            else ["all", "vocabulary", labels[i]["kind"]]
        )
        if labels[i]["kind"] in ("both", "verbs"):
            groups.append("covered_verb" if gold["verb"] in LEX else "absent_verb")
        if start:
            groups.append(
                "active_start" if edit(start, start["verb"]) == s else "other_start"
            )
        for name, (choice, offers) in arms.items():
            for _, (_, caption, back) in [(0.0, choice), *offers.values()]:
                if caption and seen.setdefault(caption, back) != back:
                    raise ValueError("inconsistent return")
            counts = measure(choice, offers, start, reports[i], gold)
            if name in ("q65e", "q66c"):
                counts["archived_wide_return"] = int(returns.get(choice[1]) == gold)
                counts.pop("offered_exact")
                counts.pop("offered_target_verb")
            keys[name].update(offers)
            for group in groups:
                totals[group][name].update(counts)
    if len(seen) != manifest["distinct_readback_keys"]:
        raise ValueError("key count")
    result = {
        "totals": totals,
        "distinct_edits": {k: len(v) for k, v in keys.items()},
        "max_initial_gap_vs_archive": max_gap,
        "attempts": sum(len(r[m]) for r in records for m in METHODS),
        "trace_sha256": sha(root / SENDER_FILE),
    }

    return result if private is not None else direct_only(result)


def check_delivery(result):
    for group in result["totals"].values():
        for c in group.values():
            if (
                c["returned"] != c["direct"] - c["return_loss"] + c["return_repair"]
                or c["judgment_drift"] < c["return_loss"] + c["return_repair"]
            ):
                raise ValueError("delivery count mismatch")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", type=Path)
    p.add_argument("--base", type=Path)
    args = p.parse_args()
    root = args.write or ROOT
    if args.base:
        with np.load(
            args.base / "extension/residual-trace.npz", allow_pickle=False
        ) as z:
            out = score(root, dict(z))
        check_delivery(out)
        if args.write:
            save(root / "residual.json", out)
        elif out != load(root / "residual.json"):
            raise ValueError("private return mismatch")
    elif args.write:
        p.error("writing delivery scores needs --base")
    else:
        out = score(root)
        result = load(root / "residual.json")
        if out != direct_only(result):
            raise ValueError("sender recount mismatch")
        check_delivery(result)
        print("Recounted direct scores. Delivery checked as aggregates only.")
    for name, c in out["totals"]["all"].items():
        print(name, [c[k] for k in ("direct", "repair", "loss", "added_positions")])
