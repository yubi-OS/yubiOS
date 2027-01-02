"""Post-seal evaluation. No labels feed the scorer. See q57/README.md."""

import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
import q57_design_check
import q57_links
import q57_probes
import q57_return
from q53_data import HERE, load, save, sha
from q55_freeze import digest
from q55b_generate import parse
from q56v_mutex import joint
from q57_cache import expanded, stream
from q57_decide import WAVES, blind, read, vectors
from q57_ledger import SHIFT_LIMIT, judge
from q57_replica import stress


def flat(pools):
    return [a for p in pools for a in p]


def checked(root):
    seal = load(root / "seal.json")
    for folder, hashes in ((HERE, seal["code"]), (root, seal["files"])):
        for n, h in hashes.items():
            if sha(folder / n) != h:
                raise ValueError(f"changed {n}")
    return load(root / "blind.json")


def flags(f, g):
    if f is None:
        return [0] * 6
    return [
        int(f == g),
        int((f["actor"], f["recipient"]) == (g["actor"], g["recipient"])),
        *[int(f[k] == g[k]) for k in ("negative", "count", "item", "verb")],
    ]


def scores(pred, truth):
    return np.asarray([flags(f, g) for f, g in zip(pred, truth, strict=True)])


def totals(y):
    return dict(
        zip(("facts", "roles", "polarity", "count", "item", "verb"), y.sum(0).tolist())
    )


def contrast(base, trial, draws):
    d = trial.astype(int) - base.astype(int)
    sampled = d.reshape(len(d) // 16, 16).sum(1)[draws].sum(1) / len(d)
    return {
        "repairs": int((d > 0).sum()),
        "harms": int((d < 0).sum()),
        "delta": float(d.mean()),
        "interval": np.quantile(sampled, [0.025, 0.975]).tolist(),
    }


def crossed(pred, truth):
    counts = defaultdict(Counter)
    for f, g in zip(pred, truth, strict=True):
        for neg in (False, True):
            q = {**g, "actor": g["recipient"], "recipient": g["actor"], "negative": neg}
            for scope, context in [
                ("limited", SHIFT_LIMIT),
                ("open", "Several handoffs were possible during this shift."),
            ]:
                expected = (
                    "unknown"
                    if scope == "open" or g["negative"]
                    else ("supported" if neg else "contradicted")
                )
                for policy in ("free", "conditional", "global"):
                    guess = judge([f], q, context, policy) if f else "defer"
                    c = counts[policy]
                    c["queries"] += 1
                    c["correct"] += int(guess == expected)
                    c["unknown_called_contradiction"] += int(
                        guess == "contradicted" and expected == "unknown"
                    )
                    c["deferred"] += int(guess == "defer")
                    c["open_correct" if scope == "open" else "limited_correct"] += int(
                        guess == expected
                    )
    return dict(counts)


def oracle_pairs(pools, groups, picks):
    totals = defaultdict(Counter)
    for pool in pools:
        for a, b in combinations(pool, 2):
            if a["scenario"] != b["scenario"]:
                continue
            ids = [digest(r["text"]) for r in (a, b)]
            packs = [(groups[key], picks[key]) for key in ids]
            truth = [a["gold"], b["gold"]]
            rule = "same" if truth[0]["actor"] == truth[1]["actor"] else "opposite"
            count = totals[a["family"]]
            count["pairs"] += 1
            for name, selection in (
                ("q56", [p["q56"] for _, p in packs]),
                ("supplied", joint(*packs, rule)),
            ):
                if selection is None:
                    count["unresolved"] += 1
                    continue
                frame = [
                    parse(g["options"][i]["text"])
                    for (g, p), i in zip(packs, selection)
                ]
                s = scores(frame, truth)
                count[name + "_both_roles"] += int(s[:, 1].all())
                count[name + "_both_facts"] += int(s[:, 0].all())
    return dict(totals)


def summaries(wave, rows, outputs, indices, truth, draws):
    values = {k: scores(v, truth) for k, v in outputs.items()}
    base = values["q56"]
    report = {}
    for name, y in values.items():
        report[name] = {
            **totals(y),
            "accepted": sum(f is not None for f in outputs[name]),
            "vs_q56": contrast(base[:, 0], y[:, 0], draws),
        }
    gains = values["gain"]
    sections = {}
    for key in ("family", "voice", "order"):
        sections[key] = {}
        for value in sorted({r[key] for r in rows}):
            m = np.array([r[key] == value for r in rows])
            sections[key][value] = {
                "n": int(m.sum()),
                "q56": totals(base[m]),
                "gain": totals(gains[m]),
            }
    return {
        "wave": wave,
        "n": len(rows),
        "arms": report,
        "gain_role_delta": contrast(base[:, 1], gains[:, 1], draws),
        "gain_vs_local": contrast(values["local"][:, 0], gains[:, 0], draws),
        "changed": sum(a != b for a, b in zip(indices["q56"], indices["gain"])),
        "groups": sections,
        "cross": {k: crossed(outputs[k], truth) for k in ("q56", "gain")},
    }


def evaluate(
    root,
    wave,
    data,
    src,
    anchors,
    groups,
    picks,
    decisions,
    model,
    settings,
    extra,
    feedback,
):
    pools = data[wave]
    rows = flat(pools)
    truth = [r["gold"] for r in rows]
    keys = [digest(r["text"]) for r in rows]
    draws = np.random.default_rng(57038).integers(0, len(pools), (10000, len(pools)))
    indices = {k: [picks[t][k] for t in keys] for k in ("cosine", "q56", "hard")}
    indices["sign_lock"] = indices.pop("hard")
    for arm in decisions[0]["arms"]:
        indices[arm] = flat([d["arms"][arm] for d in decisions])
    indices["gap"] = [
        picks[t]["q56"] if (picks[t]["gap"] or 0) >= 0.03495850299285841 else None
        for t in keys
    ]
    indices["conservative"] = [
        picks[t]["q56"] if picks[t]["cos"][picks[t]["q56"]] >= 0.9995 else None
        for t in keys
    ]
    captions = {}
    outputs = {}
    initial = {}
    for arm, idx in indices.items():
        captions[arm] = [
            groups[k]["options"][picks[k]["return"][i]]["text"]
            if i is not None
            else None
            for i, k in zip(idx, keys)
        ]
        outputs[arm] = [parse(s) for s in captions[arm]]
        initial[arm] = [
            parse(groups[k]["options"][i]["text"]) if i is not None else None
            for i, k in zip(idx, keys)
        ]
    outputs["expanded"] = [
        parse(expanded(groups[k])["options"][extra[k][1]]["text"]) for k in keys
    ]
    report = summaries(wave, rows, outputs, indices, truth, draws)
    report["pre_return"] = {
        arm: totals(scores(v, truth))
        for arm, v in initial.items()
        if arm in ("gain", "q56")
    }
    available = [
        [
            any(o["frame"] == g for o in fn(groups[k])["options"])
            for g, k in zip(truth, keys)
        ]
        for fn in (lambda x: x, expanded)
    ]
    report["offered"] = [sum(row) for row in available]
    report["routes"] = dict(Counter(groups[k]["route"] for k in keys))
    report["oracle_pairs"] = oracle_pairs(pools, groups, picks)
    report["matched_pairs"] = {}
    checks = Counter()
    enriched = []
    returned = []
    trace = []
    for j, pool in enumerate(pools):
        dec = decisions[j]
        sub = []
        after = []
        for i, r in enumerate(pool):
            h = 16 * j + i
            cap = captions["gain"][h]
            sub.append(
                dict(r, output=outputs["gain"][h], caption=cap, x=src[r["text"]])
            )
            trace.append(
                {
                    "index": h,
                    "pool": j,
                    "source": r["text"],
                    "stamp": r["time"],
                    "cue": r["cue"],
                    "event": r["event"],
                    "family": r["family"],
                    "gold": r["gold"],
                    "offered": available[0][h],
                    "purchased": i in dec["info"]["gain"]["bought"],
                    "cluster": dec["info"]["gain"]["labels"][i],
                    "q56": captions["q56"][h],
                    "gain": cap,
                    "local": captions["local"][h],
                    "expanded": outputs["expanded"][h],
                }
            )
            after.append(
                dict(r, x=feedback[cap], unknown=r["family"] in ("hidden", "dispute"))
            )
        enriched.append(sub)
        returned.append(after)
        for k in ("gain", "full", "vector", "small", "random"):
            checks["requests_" + k] += len(dec["info"][k]["bought"])
        checks["coupled_pairs"] += len(dec["info"]["messages"])
        checks["contradictory_cycles"] += int(
            dec["info"]["gain"]["debug"]["parity_conflict"]
        )
        checks["large_components"] += dec["info"]["gain"]["debug"][
            "fallback_components"
        ]
        a, b = vectors(pool[::-1], src, anchors, groups, picks)
        rev = blind(a, b, anchors, j, model, settings)
        checks["permutation_changes"] += sum(
            x != y for x, y in zip(rev["arms"]["gain"][::-1], dec["arms"]["gain"])
        )
    for arm in ("q56", "gain", "local"):
        c = defaultdict(Counter)
        for p, block in enumerate(pools):
            for i, j in combinations(range(len(block)), 2):
                if block[i]["scenario"] != block[j]["scenario"]:
                    continue
                y = scores(
                    [outputs[arm][p * 16 + t] for t in (i, j)],
                    [block[t]["gold"] for t in (i, j)],
                )
                a = c[block[i]["family"]]
                a["pairs"] += 1
                a["facts"] += int(y[:, 0].all())
                a["roles"] += int(y[:, 1].all())
        report["matched_pairs"][arm] = dict(c)
    save(root / (wave + "-trace.json"), trace)
    report["audit"] = dict(checks)
    links = {}
    for a in ("vector", "gain", "full", "shuffle", "small", "random"):
        inputs = [
            [
                dict(r, output=outputs[a][16 * j + i], caption=captions[a][16 * j + i])
                for i, r in enumerate(pool)
            ]
            for j, pool in enumerate(enriched)
        ]
        links[a] = q57_links.evaluate(inputs, [d["info"][a] for d in decisions])
        if a == "shuffle":
            # In this control the displayed time records were permuted.
            for key in ("distinct_event_pairs", "distinct_same_six_fields"):
                links[a][key].pop("caption_collision_after_purchase", None)
    report["field_changes"] = {
        k: contrast(
            scores(outputs["q56"], truth)[:, i],
            scores(outputs["gain"], truth)[:, i],
            draws,
        )
        for i, k in enumerate(("facts", "roles", "polarity", "count", "item", "verb"))
    }

    def with_x(split):
        return [
            [
                dict(r, x=src[r["text"]], unknown=r["family"] in ("dispute", "hidden"))
                for r in p
            ]
            for p in data[split]
        ]

    probes = q57_probes.run(with_x("reference"), with_x(wave), with_x("calibration"))
    probes["S15_text_only"] = q57_probes.Search(returned).focus()
    save(root / (wave + "-links.json"), links)
    save(root / (wave + "-probes.json"), probes)
    save(root / (wave + "-results.json"), report)
    return report


def regenerate(root, weights):
    decisions = checked(root)
    data, _, _, _, picks = read(root)
    selection = load(root / "selections.json")
    plan = q57_return.prepare(weights, root, selection)
    if plan["missing"] and not (root / "reread0.f32").exists():
        raise ValueError("complete supplemental embeddings first")
    report = {}
    for wave in WAVES:
        rows = flat(data[wave])
        baseline = [picks[digest(r["text"])]["q56"] for r in rows]
        gains = flat([d["arms"]["gain"] for d in decisions[wave]])
        truth = [r["gold"] for r in rows]
        after = {}
        for arm, idx in (("q56", baseline), ("gain", gains)):
            names = [(r["text"], i) for r, i in zip(rows, idx)]
            outcome = q57_return.audit(weights, root, names, rows=True)
            if outcome["complete"] != len(rows):
                raise ValueError("unresolved return list")
            report["supplement"] = outcome.pop("supplement")
            frames = [r["frame"] for r in outcome.pop("rows")]
            after[arm] = scores(frames, truth)
            report[wave + "_" + arm] = {
                **outcome,
                "correct": totals(after[arm]),
                "reasoning": crossed(frames, truth),
            }
        draws = np.random.default_rng(57038).integers(0, 40, (10000, 40))
        report[wave + "_fields"] = {
            k: contrast(after["q56"][:, i], after["gain"][:, i], draws)
            for i, k in enumerate(
                ("facts", "roles", "polarity", "count", "item", "verb")
            )
        }
        report[wave + "_paired"] = contrast(
            after["q56"][:, 0], after["gain"][:, 0], draws
        )
    save(root / "regenerated.json", report)


def run(root):
    decisions = checked(root)
    data, src, anchors, groups, picks = read(root)
    settings = load(root / "fit.json")
    feedback, manifest = stream(root, "feedback")
    if manifest != load(root / "rank.json")["feedback"]:
        raise ValueError("feedback drift")
    if sha(root / "expanded.json") != load(root / "more.json")["expanded"]:
        raise ValueError("expansion drift")
    extra = load(root / "expanded.json")
    audit = q57_design_check.run(data)
    open_keys = [digest(t) for t in stress()]
    audit["open"] = {
        "n": len(open_keys),
        "event_route": sum(groups[k]["route"] == "event" for k in open_keys),
        "accepted": sum(max(picks[k]["cos"]) >= 0.9995 for k in open_keys),
    }
    save(root / "audit.json", audit)
    for wave in WAVES:
        r = evaluate(
            root,
            wave,
            data,
            src,
            anchors,
            groups,
            picks,
            decisions[wave],
            settings["model"],
            settings["settings"],
            extra,
            feedback,
        )
        print(wave, r["arms"]["q56"], r["arms"]["gain"])


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    run(folder)
    if len(sys.argv) > 2:
        regenerate(folder, Path(sys.argv[2]))
