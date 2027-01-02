"""Q67e. Pure post-score recount of sealed S14 and S15 outputs."""

import json
from collections import Counter, defaultdict

import numpy as np
import q65e_source
from q55_frames import FIELDS
from q64b_panel import accepted
from q66d_annotations import validate
from q67_prose import panel as development
from q67_replay import ARMS, COSTS, choice
from q67_trace import ROOT, commit, frame
from q67e_inference import OUT, saved, source_input

DRAWS = 20000
SEED = 67005


def bag(events, dated=False):
    return Counter(
        tuple(e[k] for k in FIELDS) + ((e.get("day"),) if dated else ()) for e in events
    )


def metrics(row, predicted, returns=None, passive=None):
    """Keep the whole prediction denominator for fidelity scoring, even on a lost return."""
    targets = row["events"] if row["state"] == "asserted" else []
    ok = bool(targets)
    gold, output = bag(targets), bag(predicted)
    td = bag(targets, True)
    res = Counter(
        documents=1,
        nonempty=int(ok),
        nonassertable=int(not ok),
        targets=len(targets),
        outputs=len(predicted),
        hits=(gold & output).total(),
        extra=(output - gold).total(),
        missing=(gold - output).total(),
        exact_positive=int(ok and gold == output),
        exact=int(gold == output),
        time_targets=sum(e.get("day") is not None for e in targets),
        dated_hits=(td & bag(predicted, True)).total(),
        exact_positive_dated=int(ok and td == bag(predicted, True)),
        unsupported_docs=int(not ok and bool(predicted)),
        extras_docs=int(bool(output - gold)),
        unqualified_dated_matches=(gold & output).total()
        - (td & bag(predicted, True)).total(),
    )
    wrong = output - gold
    omitted = gold - output
    res["opposite_sign"] = sum(
        min(n, omitted[f[:-1] + (not f[-1],)]) for f, n in wrong.items()
    )
    if returns is not None:
        faithful = []
        passed = []
        delivered = []
        for direct, ret, actor in zip(predicted, returns, passive, strict=True):
            if ret is not None:
                delivered.append(ret)
            if ret == direct:
                faithful.append(direct)
            if direct["actor"] == actor:
                passed.append(direct)
        same = bag(faithful)
        res.update(
            loyal=len(faithful),
            lost_returns=len(predicted) - len(delivered),
            receiver_hits=(gold & bag(delivered)).total(),
            passive_hits=(gold & bag(passed)).total(),
            faithful=(gold & same).total(),
            faithful_with_day=(td & bag(faithful, True)).total(),
            receiver_only=(gold & bag(delivered)).total() - (gold & same).total(),
            selected_lost=(gold & output).total() - (gold & same).total(),
            exact_faithful_positive=int(ok and same == gold == output),
            exact_faithful=int(same == gold == output),
        )
    return res


def totals(stats):
    result = Counter()
    for row in stats:
        result.update(row)
    den = result["targets"] + result["outputs"]
    for name in ("hits", "faithful", "faithful_with_day"):
        if name in result:
            result[name + "_f1"] = 2 * result[name] / den if den else None
    return dict(result)


def compare(records):
    """Paired template groups. Exploratory, never evidence about independent authors."""
    groups = defaultdict(list)
    for family, a, b in records:
        groups[family].append((a, b))
    arrays = []
    for side in (0, 1):
        sums = [totals(pair[side] for pair in g) for g in groups.values()]
        arrays.append(
            np.array(
                [[x["faithful"], x["outputs"] + x["targets"]] for x in sums],
                dtype=np.int64,
            )
        )
    rng = np.random.default_rng(SEED)
    idx = rng.integers(len(groups), size=(DRAWS, len(groups)))
    diffs = []
    for num, den in (a[idx].sum(axis=1).T for a in arrays):
        if np.any(den == 0):
            return {"clusters": len(groups), "undefined": True}
        diffs.append(2 * num / den)
    return {
        "clusters": len(groups),
        "draws": DRAWS,
        "seed": SEED,
        "lower_05_over_12": float(np.quantile(diffs[1] - diffs[0], 0.05 / 12)),
        "delta": float(
            2 * arrays[1][:, 0].sum() / arrays[1][:, 1].sum()
            - 2 * arrays[0][:, 0].sum() / arrays[0][:, 1].sum()
        ),
        "documents_repaired": sum(
            b["exact_faithful"] > a["exact_faithful"] for _, a, b in records
        ),
        "documents_harmed": sum(
            b["exact_faithful"] < a["exact_faithful"] for _, a, b in records
        ),
    }


def selected(row, picks, feedback):
    direct, after, passive = [], [], []
    for c in picks:
        if c is None:
            continue
        f = feedback[c["caption"]]
        direct.append(c["fields"])
        after.append(f["committed"]["fields"] if f["committed"] else None)
        passive.append(f["passive_actor"])
    return metrics(row, direct, after, passive)


def source(rows, trace):
    studies = defaultdict(list)
    strata = defaultdict(lambda: defaultdict(list))
    pairs = defaultdict(list)
    prices = Counter()
    records = trace["carrier_records"]
    for i, (row, ts, events, ledger) in enumerate(
        zip(rows, trace["source"], trace["commitments"], trace["evidence"], strict=True)
    ):
        direct = accepted(ts)
        trial = accepted(trace["receipt_only_changes"].get(str(i), ts))
        r = {
            "source": metrics(row, [e["frame"] for e in direct]),
            "receipt": metrics(row, [e["frame"] for e in trial]),
        }
        for arm, evidence in (
            ("bound", ledger),
            ("guarded", trace["guarded_evidence"][i]),
        ):
            prices[arm + "_literal_match"] += int(evidence["source_match"])
            prices[arm + "_verified"] += int(evidence["verified"])
            if evidence["verified"]:
                raise ValueError("unauthorized ledger assertion")
        prices["silent"] += int(not ts)
        prices["only_deferred"] += int(bool(ts) and not direct)
        for target, item in zip(direct, events, strict=True):
            rec = records[item["carrier"]]
            menu = rec.get("menu", [])
            prices["carriers"] += 1
            prices["unrouted"] += int(not menu)
            for arm in ("bound", "guarded"):
                n = len(menu) if arm == "bound" else rec.get("cost", 0)
                prices[arm + "_first"] += n
                prices[arm + "_offer"] += int(target["frame"] in map(frame, menu[:n]))
                pick = item[arm]
                if not pick:
                    continue
                if (
                    pick != commit(menu[:n], pick["index"]).record()
                    or pick["fields"] != target["frame"]
                ):
                    raise ValueError("unlicensed selection")
                if arm == "guarded" and pick != choice(rec, "policy", "guarded")[0]:
                    raise ValueError("different guard")
                prices[arm + "_return"] += len(
                    trace["returns"][pick["caption"]]["menu"]
                )
                prices[arm + "_passive"] += 3
        for arm in ("bound", "guarded"):
            r[arm] = selected(row, [c[arm] for c in events], trace["returns"])
        c = row["collection"]
        for arm, m in r.items():
            studies[arm].append(m)
            for dimension in (c, row["family"], "state_" + row["state"]):
                strata[dimension][arm].append(m)
        pairs[c].append((row["cluster"], r["bound"], r["guarded"]))
    columns = (
        "targets",
        "outputs",
        "hits",
        "extra",
        "exact_positive",
        "unsupported_docs",
        "faithful",
        "faithful_with_day",
    )
    return {
        "cost": prices,
        "total": {k: totals(v) for k, v in studies.items()},
        "by": {
            d: {
                k: (
                    {key: n for key, n in totals(v).items() if key in columns}
                    if d not in ("A", "B")
                    else totals(v)
                )
                for k, v in entries.items()
            }
            for d, entries in strata.items()
        },
        "guard_minus_bound": {k: compare(v) for k, v in pairs.items()},
    }


def vector(rows, trace, bare):
    indexed = {r["text"]: r for r in rows}
    scores = defaultdict(list)
    pairs = defaultdict(list)
    for t, rec in zip(bare, trace["bare_records"], strict=True):
        row = indexed[t]
        for mode in COSTS:
            matched = {}
            for arm in ARMS:
                pick, n = choice(rec, mode, arm)
                if (
                    pick is not None
                    and pick != commit(rec["menu"][:n], pick["index"]).record()
                ):
                    raise ValueError("unoffered vector choice")
                options = bag(frame(s) for s in rec.get("menu", [])[:n])
                gold = bag(row["events"] if row["state"] == "asserted" else [])
                m = selected(row, [pick], trace["returns"])
                m.update(
                    first=n,
                    passive_slots=3 * int(pick is not None),
                    return_slots=len(trace["returns"][pick["caption"]]["menu"])
                    if pick
                    else 0,
                    offered_any=int(bool(options & gold)),
                    unrouted=int(not pick),
                )
                scores[mode + "_" + arm].append(m)
                matched[arm] = m
            for baseline in ("q56", "q65e"):
                key = f"{row['collection']}_{mode}_guarded_minus_{baseline}"
                pairs[key].append(
                    (row["cluster"], matched[baseline], matched["guarded"])
                )
    return {
        "total": {k: totals(v) for k, v in scores.items()},
        "paired": {k: compare(v) for k, v in pairs.items()},
    }


def run(trace):
    texts, bare = source_input()
    rows = json.loads((OUT / "fallback.json").read_bytes())
    for r in rows:
        validate(r, {k: r[k] for k in ("state", "events", "evidence", "alternatives")})
    previous = [*q65e_source.train_texts(), *(r["text"] for r in development())]
    for file in (
        "q67/challenge.json",
        "followup/expansion/panel.json",
        "followup/expansion/paired/panel.json",
    ):
        previous.extend(r["text"] for r in json.loads((ROOT / file).read_bytes()))
    norm = {" ".join(t.casefold().split()) for t in previous}
    overlap = sum(" ".join(t.casefold().split()) in norm for t in texts)
    if overlap:
        raise ValueError("additional disjoint sensitivity required")
    for ack in trace["returns"].values():
        c = ack["committed"]
        if c and c != commit(ack["menu"], c["index"]).record():
            raise ValueError("receiver drift")
    return {
        "normalized_text_matches": overlap,
        "checked_texts": len(norm),
        "source": source(rows, trace),
        "vector": vector(rows, trace, bare),
        "codec": trace["codec"],
        "inputs": trace["inputs"],
    }


if __name__ == "__main__":
    print(json.dumps(run(saved()), sort_keys=True, indent=2, allow_nan=False))
