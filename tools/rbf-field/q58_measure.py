"""Post-seal audit of Q58. Latent labels enter scoring, never retrieval or inference."""

import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
import ssm_codec
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import parse
from q57_cache import stream
from q57_probes import run
from q57_return import audit
from q58_blind import ARMS, WAVES
from q58_data import CASES, D, sentence
from q58_ledger import _sentence, read, verify
from q58_runtime import SourceIndex, pair_status


def counts(records):
    """Abstention is a failure on the full denominator and separate for risk."""
    possible = ("supported", "unknown")
    return {
        "n": len(records),
        "correct": sum(a == b for a, b in records),
        "deferred": sum(b == "defer" for _, b in records),
        "wrong": sum(b != "defer" and b != a for a, b in records),
        "possible": sum(a in possible for a, _ in records),
        "false_exclusions": sum(
            a in possible and b in ("contradicted", "inconsistent") for a, b in records
        ),
        "correct_conflict": sum(a == b == "inconsistent" for a, b in records),
        "confusion": {
            a: dict(Counter(y for t, y in records if t == a))
            for a in sorted({t for t, _ in records})
        },
    }


def paired(before, after):
    # Paired pool bootstrap. Each pool is one independent resampling block.
    a, b = np.asarray(before, dtype=int), np.asarray(after, dtype=int)
    delta = b - a
    rng = np.random.default_rng(58058)
    blocks = delta.mean(axis=1)
    sample = blocks[rng.integers(len(blocks), size=(10000, len(blocks)))].mean(axis=1)
    return {
        "repairs": int((delta > 0).sum()),
        "harms": int((delta < 0).sum()),
        "difference": float(delta.mean()),
        "interval": np.quantile(sample, [0.025, 0.975]).tolist(),
    }


def pack(index, budget):
    """Buy whole buckets, smallest first then fixed digest order. No fact values."""
    bundles = [
        (tuple(i for i, kind in b if kind == "fact"), digest(str(key)))
        for key, b in index.buckets.items()
    ]
    used = []
    for ids, _ in sorted(bundles, key=lambda kv: (len(kv[0]), kv[1])):
        if len(used) + len(ids) <= budget:
            used.extend(ids)
    return sorted(used)


def unsafe(index, query, candidates, drop):
    """Stress only. Keep the same routing and observed clock. Trust the winner or
    ignore rejected evidence. Neither control licenses an operational claim.
    """
    target = index.answer(query)
    rows = []
    for i in target["indices"]:
        text = index.lines[i]
        kind, _, keys = _sentence(text)
        if kind != "fact":
            rows.append(text)
            continue
        frame = parse(candidates[i][0])
        if drop:
            if verify(text, frame)["matched"]:
                rows.append(text)
        elif frame is None:
            return "defer"
        else:
            day, shift, site = keys[0][:3]
            time = f"{day} {shift}" + (f" at {site}" if len(keys) == 1 else "")
            rows.append(sentence(frame, time))
    return read(rows, query)["prediction"]


def evaluate(lines, rules, queries, lists, quarter):
    # The eight limits are supplied as ordinary sentences in the same corpus.
    # No family, scenario, pairing, event or true frame enters this function.
    idx = SourceIndex(lines + rules)
    top = {i: c[:1] for i, c in lists.items()}
    packed = pack(idx, 4)
    configs = {
        "source": {},
        "free": {"policy": "free"},
        "winner": {"candidates": top},
        "list": {"candidates": lists},
        "quarter": {"candidates": lists, "available": quarter},
        "packed": {"candidates": lists, "available": packed},
        "packed_source": {"available": packed},
    }
    traces = []
    for query in queries:
        results = {k: idx.answer(query, **v) for k, v in configs.items()}
        preds = {k: v["prediction"] for k, v in results.items()}
        preds["trust"] = unsafe(idx, query, top, False)
        preds["drop"] = unsafe(idx, query, top, True)
        traces.append(
            {
                "query": query,
                "pred": preds,
                "source": results["source"],
                "relation": {
                    k: pair_status(results[k]) for k in ("source", "winner", "list")
                },
                "recovered": results["list"].get("chosen", []),
            }
        )
    return traces, packed


def fact_report(rows):
    def roles(f):
        return (f["actor"], f["recipient"]) if f else None

    names = ("q56", *ARMS, "return")
    out = {}
    for arm in names:
        out[arm] = {
            "roles": sum(roles(r[arm]) == roles(r["gold"]) for r in rows),
            "facts": sum(r[arm] == r["gold"] for r in rows),
            "reversals": sum(roles(r[arm]) == roles(r["gold"])[::-1] for r in rows),
            "fields": {
                k: sum(bool(r[arm]) and r[arm][k] == r["gold"][k] for r in rows)
                for k in rows[0]["gold"]
            },
        }
        if arm != "q56":
            out[arm]["changes"] = paired(
                *[
                    np.array([r[k] == r["gold"] for r in rows]).reshape(-1, 16)
                    for k in ("q56", arm)
                ]
            )
    return {
        "n": len(rows),
        "available": sum(r["available"] for r in rows),
        "stable": sum(r["q56"] == r["return"] for r in rows),
        "arms": out,
    }


def links(pool, result):
    counts = Counter(links=0, true=0, false=0, unresolved=0, targets=0)
    pred = [r["cluster"] for r in result["readings"]]
    for i, j in combinations(range(len(pool)), 2):
        a, b = pool[i], pool[j]
        known = not (a["unknown"] or b["unknown"])
        same = a["event"] == b["event"]
        if known and same:
            counts["targets"] += 1
        if pred[i] == pred[j]:
            counts["links"] += 1
            counts["unresolved" if not known else "true" if same else "false"] += 1
    counts["requests"] = len(result["bought"])
    counts["received"] = sum(bool(pool[i]["time"]) for i in result["bought"])
    return counts


def summarize(traces):
    flat = [r for pool in traces for r in pool]
    all_arms = list(flat[0]["pred"])

    def flags(arm):
        return [[r["gold"] == r["pred"][arm] for r in pool] for pool in traces]

    out = {}
    for arm in all_arms:
        out[arm] = counts([(r["gold"], r["pred"][arm]) for r in flat])
        out[arm]["reverse"] = counts(
            [(r["gold"], r["pred"][arm]) for r in flat if r["reverse"]]
        )
        out[arm]["both"] = sum(
            all(r["gold"] == r["pred"][arm] for r in flat[i : i + 2])
            for i in range(0, len(flat), 2)
        )
    comparisons = {
        a + "_" + b: paired(flags(a), flags(b))
        for a, b in (
            ("trust", "winner"),
            ("trust", "list"),
            ("winner", "list"),
            ("drop", "list"),
            ("quarter", "packed"),
            ("free", "source"),
        )
    }
    by_rel = {
        k: counts([(r["target"], r["relation"][k]) for r in flat[::2]])
        for k in flat[0]["relation"]
    }
    return {"answers": out, "paired": comparisons, "identity": by_rel}


def measure(weights, root):
    seal = load(root / "seal.json")
    if any(sha(root / (k + ".json")) != v for k, v in seal.items()) or (
        (D / "seal.json").exists() and seal != load(D / "seal.json")
    ):
        raise ValueError("predictions changed")
    worlds = load(root / "worlds.json")
    questions = load(root / "questions.json")
    groups = load(root / "proposals.json")
    blind = load(root / "blind.json")
    src, meta = stream(root, "source")
    if meta != load(D / "lists.json")["source"]:
        raise ValueError("changed embeddings")

    def vectors(w):
        return [[dict(r, x=src[r["text"]]) for r in pool] for pool in worlds[w]]

    back = audit(weights, root, load(root / "selected.json"), rows=True)
    if back["missing_keys"]:
        raise ValueError("incomplete S15")
    feedback = iter(back.pop("rows"))
    output = {"regenerated": back}
    for wave in WAVES:
        probes = run(vectors("reference"), vectors(wave), vectors("calibration"))
        save(root / (wave + "-probes.json"), probes)
        edges = {a: Counter() for a in ARMS}
        traces = []
        facts = []
        for pool, req, choices in zip(
            worlds[wave], questions[wave], blind[wave], strict=True
        ):
            for arm in ARMS:
                edges[arm].update(links(pool, choices[arm]))
            lines = []
            lists = {}
            for i, r in enumerate(pool):
                text = r["text"]
                line, x = ssm_codec.unpack(ssm_codec.pack(text, src[text]))
                if line != text or x.tobytes() != src[text].tobytes():
                    raise ValueError("source drift")
                lines.append(line)
                opts = groups[digest(line)]["options"]
                j = choices["bare"]["readings"][i]["baseline"]
                lists[i] = [
                    opts[k]["text"]
                    for k in [j] + [k for k in range(len(opts)) if k != j]
                ]
                before = parse(lists[i][0])
                returned = next(feedback)
                if returned["before"] != lists[i][0]:
                    raise ValueError("feedback order")
                record = {a: choices[a]["readings"][i]["frame"] for a in ARMS}
                record.update(
                    {
                        "q56": before,
                        "return": returned["frame"],
                        "gold": r["gold"],
                        "available": any(o["frame"] == r["gold"] for o in opts),
                    }
                )
                facts.append(record)
            queries = [q for item in req for q in item["claims"]]
            rules = sorted(item["rule"] for item in req)
            results, packed = evaluate(
                lines, rules, queries, lists, choices["quarter"]["bought"]
            )
            if len(packed) != 4:
                raise ValueError("source budget")
            for j, result in enumerate(results):
                item = req[j // 2]
                case = item["family"]
                result.update(
                    family=case,
                    reverse=bool(j % 2),
                    gold=CASES[case][j % 2],
                    target=CASES[case][2],
                )
                want = [
                    i
                    for i, row in enumerate(pool)
                    if row["scenario"] == item["scenario"]
                ]
                if result["source"]["records"] != want:
                    raise ValueError("retrieval")
            traces.append(results)
        save(root / (wave + "-traces.json"), traces)
        save(root / (wave + "-facts.json"), facts)
        output[wave] = dict(facts=fact_report(facts), links=edges, **summarize(traces))
    if next(feedback, None) is not None:
        raise ValueError("extra returns")
    output["traces"] = {
        p.name: sha(p)
        for p in sorted(root.glob("*-*.json"))
        if p.stem.endswith(("-facts", "-traces", "-probes"))
    }
    save(root / "results.json", output)


if __name__ == "__main__":
    measure(*map(Path, sys.argv[1:]))
