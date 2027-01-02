"""Post-seal replication and matched policy interventions. No refitting on either wave."""

import sys
from collections import Counter, defaultdict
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
from q58_blind import ARMS
from q58_data import generate
from q58_measure import evaluate, fact_report, links, summarize
from q58_runtime import SourceIndex, pair_status
from q58v_data import CASES, ORIGINAL, WAVES, D


def reference(root, prior):
    """Retain only old reference and calibration vectors, in original order."""
    worlds = generate()[0]
    refs = [worlds[s] for s in ("reference", "calibration")]
    path = root / "reference.f32"
    if prior:
        src, manifest = stream(prior, "source")
        if manifest != load(ORIGINAL / "lists.json")["source"]:
            raise ValueError("reference drift")
        np.stack(
            [src[r["text"]] for pools in refs for pool in pools for r in pool]
        ).astype("<f4").tofile(path)
    x = np.fromfile(path, "<f4").reshape(320, 1024)
    for r, vector in zip(
        (r for pools in refs for pool in pools for r in pool), x, strict=True
    ):
        r["x"] = vector
    return refs


def control(index, option, claim):
    # Use the source-only control or the existing fixed lists. Never add options.
    kwargs = {} if option is None else {"candidates": option}
    out = index.answer(claim, **kwargs)
    if out["prediction"] != "defer" and not index.replay(claim, out, **kwargs):
        raise ValueError("certificate")
    return (out["prediction"], pair_status(out))


def twin(lines, item, options):
    """Report vectors and windows are identical on each side of each contrast."""
    if item["family"] == "copy":
        actual = ("contradicted", "same")
        inert = ("unknown", "ambiguous")
    elif item["family"] == "open":
        actual = ("inconsistent", "inconsistent")
        inert = ("supported", "distinct")
    else:
        raise ValueError("not a twin case")
    out = {}
    for key, rule in (
        ("actual", item["actual"]),
        ("plan", item["plan"]),
        ("quoted", '"' + item["actual"] + '"'),
        ("absent", None),
    ):
        index = SourceIndex(lines + ([rule] if rule else []))
        out[key] = {"gold": actual if key == "actual" else inert}
        for arm, opts in (("source", None), ("list", options)):
            out[key][arm] = control(index, opts, item["claims"][1])
    return out


def arm_report(rows, choices):
    """Split known comparisons from out-of-domain pairs. Score each pair once."""
    out = links(rows, choices)
    pred = [r["cluster"] for r in choices["readings"]]
    for i, j in combinations(range(len(rows)), 2):
        a, b = rows[i], rows[j]
        if a["scenario"] == b["scenario"]:
            out["within_" + a["family"]] += int(pred[i] == pred[j])
        elif pred[i] == pred[j]:
            out[
                "across_unresolved"
                if a["unknown"] or b["unknown"]
                else "across_determinate"
            ] += 1
    return out


def by_identity(traces):
    scored = [q for pool in traces for q in pool if not q["reverse"]]
    result = {}
    for arm in ("source", "winner", "list"):
        result[arm] = {}
        for label, subset in (
            (
                "feasible_positive",
                [r for r in scored if r["family"] not in ("deny", "dispute")],
            ),
            ("denial", [r for r in scored if r["family"] == "deny"]),
            ("conflict", [r for r in scored if r["family"] == "dispute"]),
        ):
            cells = Counter((q["target"], q["relation"][arm]) for q in subset)
            result[arm][label] = {
                f"{x} -> {y}": n for (x, y), n in sorted(cells.items())
            }
    return result


def score_pool(pool, requests, decisions, options, facts, src, feedback):
    lines, ordered = [], {}
    for i, r in enumerate(pool):
        line = r["text"]
        s, x = ssm_codec.unpack(ssm_codec.pack(line, src[line]))
        if s != line or x.tobytes() != src[line].tobytes():
            raise ValueError("transport")
        lines.append(s)
        opts = options[digest(s)]["options"]
        winner = decisions["bare"]["readings"][i]["baseline"]
        ordered[i] = [opts[winner]["text"]] + [
            o["text"] for j, o in enumerate(opts) if j != winner
        ]
        rec = {arm: decisions[arm]["readings"][i]["frame"] for arm in ARMS}
        ret = next(feedback)
        if ret["before"] != ordered[i][0]:
            raise ValueError("regeneration order")
        rec.update(
            {
                "gold": r["gold"],
                "q56": parse(ordered[i][0]),
                "return": ret["frame"],
                "available": any(o["frame"] == r["gold"] for o in opts),
            }
        )
        facts.append(rec)
    rules = sorted(r["rule"] for r in requests)
    queries = [q for r in requests for q in r["claims"]]
    traces, packed = evaluate(
        lines, rules, queries, ordered, decisions["quarter"]["bought"]
    )
    index = SourceIndex(lines + rules)
    if len(packed) != 4:
        raise ValueError("citation budget")
    for j, row in enumerate(traces):
        req = requests[j // 2]
        family = req["family"]
        ids = [i for i, r in enumerate(pool) if r["scenario"] == req["scenario"]]
        if len(ids) != 2 or row["source"]["records"] != ids:
            raise ValueError("retrieval mismatch")
        row.update(
            family=family,
            reverse=bool(j % 2),
            gold=CASES[family][4 + j % 2],
            target=CASES[family][-1],
        )
        a = index.answer(row["query"], candidates=ordered)
        if a["prediction"] != row["pred"]["list"]:
            raise ValueError("list drift")
        row["replay"] = index.replay(row["query"], a, candidates=ordered)
        if row["replay"] != (a["prediction"] != "defer"):
            raise ValueError("list replay")
        if j % 2 and traces[j - 1]["relation"] != row["relation"]:
            raise ValueError("claim-dependent identity")
    twins = {
        r["family"]: twin(lines, r, ordered)
        for r in requests
        if r["family"] in ("copy", "open")
    }
    return traces, twins


def measure(weights, root):
    seal = load(D / "seal.json")
    if any(sha(root / (k + ".json")) != v for k, v in seal.items()):
        raise ValueError("unsealed prediction")
    plan = load(D / "design.json")
    if any(sha(root / (k + ".json")) != v for k, v in plan["hashes"].items()):
        raise ValueError("panel mismatch")
    src, manifest = stream(root, "source")
    if manifest != load(D / "lists.json")["source"]:
        raise ValueError("changed source")
    refs, cal = reference(root, None)
    back = audit(weights, root, load(root / "selected.json"), rows=True)
    if back["missing_keys"]:
        raise ValueError("missing feedback")
    feedback = iter(back.pop("rows"))
    result = {"regenerated": back, "reference": sha(root / "reference.f32")}
    pools = load(root / "worlds.json")
    questions = load(root / "questions.json")
    groups = load(root / "proposals.json")
    decisions = iter(load(root / "blind.json"))
    inputs = iter(load(root / "inputs.json"))
    for wave in WAVES:
        traces, facts, twins = [], [], []
        edges = {arm: Counter() for arm in ARMS}
        for pool, req in zip(pools[wave], questions[wave], strict=True):
            if next(inputs) != [[r[k] for k in ("text", "time", "cue")] for r in pool]:
                raise ValueError("input alignment")
            pred = next(decisions)
            for arm in ARMS:
                edges[arm].update(arm_report(pool, pred[arm]))
            rows, contrasts = score_pool(pool, req, pred, groups, facts, src, feedback)
            traces.append(rows)
            twins.append(contrasts)
        probes = run(
            refs,
            [[dict(r, x=src[r["text"]]) for r in pool] for pool in pools[wave]],
            cal,
        )
        save(root / (wave + "-probes.json"), probes)
        twin_counts = defaultdict(Counter)
        for block in twins:
            for family, conditions in block.items():
                for arm in ("source", "list"):
                    tally = twin_counts[family + "_" + arm]
                    tally["n"] += 1
                    for kind, r in conditions.items():
                        tally[kind] += int(r[arm] == r["gold"])
                        tally["wrong"] += int(
                            r[arm] != r["gold"] and r[arm][0] != "defer"
                        )
                    tally["all_four"] += int(
                        all(r[arm] == r["gold"] for r in conditions.values())
                    )
        save(
            root / (wave + "-traces.json"),
            {"facts": facts, "decisions": traces, "twins": twins},
        )
        result[wave] = {
            "links": edges,
            "facts": fact_report(facts),
            "twins": twin_counts,
            "list_replays": sum(q["replay"] for p in traces for q in p),
            "positive_split": by_identity(traces),
            **summarize(traces),
        }
    if any(next(it, None) is not None for it in (inputs, decisions, feedback)):
        raise ValueError("trailing inputs")
    result["hashes"] = {
        p.name: sha(p)
        for p in sorted(root.glob("*-*.json"))
        if p.stem.endswith(("-traces", "-probes"))
    }
    save(root / "results.json", result)


if __name__ == "__main__":
    measure(*map(Path, sys.argv[1:]))
