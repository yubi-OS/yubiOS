"""Join the sealed choices with truth. Each trial compares indices of one frozen list."""

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import HERE, load, save, sha
from q54_judgments import paired
from q55_audit import open_world, text_metrics
from q55_contrasts import summarize
from q55_frames import FIELDS, fact
from q55_freeze import digest
from q55_logic import solve
from q55b_generate import parse
from q55b_reference import blind, corrected
from q56_acquire import fresh
from q56_lock import PREVIOUS, D, check, history
from q56_rank import MODES, verify_fit
from ssm import eligible

ARMS = ("first", "cosine", *MODES)


def change(before, after, ids):
    delta = after.astype(int) - before.astype(int)
    return {
        **paired(delta, ids),
        "repairs": int((delta > 0).sum()),
        "breaks": int((delta < 0).sum()),
    }


def analysis(panel, rows, src, cache, groups, choices):
    keys = [digest(r["text"]) for r in rows]
    gold = [fact(r) for r in rows]
    options = [[o["text"] for o in groups[k]["options"]] for k in keys]
    available = np.array(
        [
            any(parse(s) == f for s in opts)
            for opts, f in zip(options, gold, strict=True)
        ]
    )
    pairs = defaultdict(list)
    for i, r in enumerate(rows):
        pairs[tuple(sorted((r["actor"], r["recipient"])))].append(i)
    ids = np.zeros(len(rows), dtype=int)
    for j, ix in enumerate(pairs.values()):
        ids[ix] = j
    actors_first = np.array(
        [r["text"].index(r["actor"]) < r["text"].index(r["recipient"]) for r in rows]
    )
    out = {
        "n": len(rows),
        "groups": len(pairs),
        "available": int(available.sum()),
        "routes": dict(Counter(groups[k]["route"] for k in keys)),
    }
    examples = [
        {
            "panel": panel,
            "id": r["id"],
            "text": r["text"],
            "gold": f,
            "options": opts,
            "available": bool(hit),
        }
        for r, f, opts, hit in zip(rows, gold, options, available, strict=True)
    ]
    flags = {}
    for arm in ARMS:
        texts = [opts[choices[k][arm]] for k, opts in zip(keys, options, strict=True)]
        frames = [parse(t) for t in texts]
        bits = np.array(
            [
                [f is not None and f[k] == r[k] for k in FIELDS]
                for f, r in zip(frames, gold, strict=True)
            ]
        )
        ok = bits.all(1)
        roles = bits[:, :2].all(1)
        flags[arm] = {"frame": ok, "roles": roles}
        cos = np.array(
            [
                np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y))
                for x, y in [
                    (src[r["text"]].astype(float), cache[t].astype(float))
                    for r, t in zip(rows, texts, strict=True)
                ]
            ]
        )
        accept = np.array(
            [
                eligible({"frame": f, "cosine": s})
                for f, s in zip(frames, cos, strict=True)
            ]
        )
        stats = {
            "frame": int(ok.sum()),
            "roles": int(roles.sum()),
            "fields": dict(zip(FIELDS, bits.sum(0).tolist(), strict=True)),
            "swaps": sum(
                bool(
                    f and f["actor"] == r["recipient"] and f["recipient"] == r["actor"]
                )
                for r, f in zip(gold, frames, strict=True)
            ),
            "exact_text": sum(t == r["text"] for t, r in zip(texts, rows, strict=True)),
            "mean_cosine": float(cos.mean()),
            "eligible": int(accept.sum()),
            "eligible_correct": int((accept & ok).sum()),
            "offered_missed": int((available & ~ok).sum()),
        }
        for name, mask in (
            ("actor_first", actors_first),
            ("recipient_first", ~actors_first),
            ("negative", np.array([r["negative"] for r in rows])),
        ):
            stats[name] = {
                "n": int(mask.sum()),
                "roles": int(roles[mask].sum()),
                "frame": int(ok[mask].sum()),
            }
        if panel == "fresh":
            double = [ix for ix in pairs.values() if len(ix) == 2]
            if len(double) != 32:
                raise ValueError("swap design")
            stats["matched"] = {
                "pairs": len(double),
                "both_roles": sum(int(roles[ix].all()) for ix in double),
                "both_frames": sum(int(ok[ix].all()) for ix in double),
                "both_reversed": sum(
                    int(
                        not roles[ix].any()
                        and all(
                            frames[i]
                            and frames[i]["actor"] == gold[i]["recipient"]
                            and frames[i]["recipient"] == gold[i]["actor"]
                            for i in ix
                        )
                    )
                    for ix in double
                ),
                "unknown": sum(
                    int(
                        frames[i] is not None
                        and frames[j] is not None
                        and solve([frames[i]], frames[j])["prediction"] == "unknown"
                    )
                    for i, j in double
                ),
            }
        if panel == "controlled":
            contrasts = summarize(rows, frames)
            stats["main"] = contrasts["judgments"]["correct"]
            stats["quantity"] = contrasts["count_and_voice_control"]["correct"]
        for ex, s in zip(examples, texts, strict=True):
            ex[arm] = s
        out[arm] = stats
    for arm in ("cosine", "first", "no_voice"):
        out["vs_" + arm] = {
            metric: change(flags[arm][metric], flags["q56"][metric], ids)
            for metric in ("roles", "frame")
        }
    if out["cosine"] != out["unsigned"]:
        raise ValueError("unsigned control")
    return out, examples


def audit(old, prior, previous, dest):
    verify_fit(dest)
    if sha(D / "choices.json") != sha(dest / "choices.json"):
        raise ValueError("choice mismatch")
    choices = load(D / "choices.json")
    _, prose, captions, records, src, cache, groups = history(old, prior, previous)
    check(previous, src, cache, groups, D / "history.json")
    current = fresh(dest)
    if current[-1] != load(D / "new-lock.json"):
        raise ValueError("new lock")
    if set(choices) != set(groups) | set(current[2]):
        raise ValueError("coverage")
    results, examples = {}, []
    for panel, rows in [
        ("controlled", corrected()),
        ("development", blind()),
        ("fresh", load(HERE / "q56_blind.json")),
    ]:
        inputs = current[:3] if panel == "fresh" else (src, cache, groups)
        scores, details = analysis(panel, rows, *inputs, choices)
        results[panel] = scores
        examples.extend(details)
        print(panel, [(a, scores[a]["roles"], scores[a]["frame"]) for a in ARMS])
    # Row-by-row checks against archived outputs, in addition to list digests.
    archived = {
        r["text"]: r["revision"] for r in load(PREVIOUS / "replication-rows.json")
    }
    for ex in examples:
        if ex["panel"] != "fresh" and ex["cosine"] != archived[ex["text"]]:
            raise ValueError("historical selection")

    def returned(t, a):
        k = digest(t)
        return groups[k]["options"][choices[k][a]]["text"]

    mapping = {
        arm: {t: returned(t, arm) for t in prose} for arm in ("cosine", "first", "q56")
    }
    past = load(PREVIOUS / "regression.json")
    if mapping["cosine"] != {r["input"]: r["output"] for r in past["open_returns"]}:
        raise ValueError("open baseline")
    stats, pred = open_world(
        old,
        prior,
        records,
        src,
        cache,
        {
            "q54": mapping["cosine"],
            "q55_first": mapping["first"],
            "q55": mapping["q56"],
        },
    )
    if (
        pred[0] != past["open_predictions"][0]
        or pred[1] != past["open_predictions"][-1]
    ):
        raise ValueError("original reader or baseline changed")
    results["open"] = {
        k: stats[v]
        for k, v in [
            ("source", "source"),
            ("cosine", "q54"),
            ("q56", "q55"),
            ("first", "q55_first"),
            ("vs_cosine", "vs_q54"),
        ]
    }
    for panel, strings in [("open", prose), ("caption", captions)]:
        entry = results.setdefault(panel, {})
        entry["n_texts"] = len(strings)
        entry["changed"] = sum(
            returned(s, "cosine") != returned(s, "q56") for s in strings
        )
        entry["routes"] = dict(Counter(groups[digest(t)]["route"] for t in strings))
        entry["reconstruction"] = {
            arm: text_metrics(strings, [returned(t, arm) for t in strings], src, cache)
            for arm in ("cosine", "q56")
        }
    full = results["fresh"]
    results["criteria"] = {
        "roles_and_frames_improve": all(
            x["gain"] > 0 for x in full["vs_cosine"].values()
        ),
        "lower_bounds_positive": all(
            x["ci"][0] > 0 for x in full["vs_cosine"].values()
        ),
        "stable_fields": all(
            full["q56"]["fields"][k] >= full["cosine"]["fields"][k]
            for k in ("negative", "count", "item")
        ),
        "transfer_target": full["q56"]["frame"] >= 0.75 * full["n"],
        "controlled": all(
            results["controlled"]["q56"][k] == n
            for k, n in (("exact_text", 256), ("main", 768), ("quantity", 256))
        ),
    }
    save(dest / "results.json", results)
    save(dest / "rows.json", examples)
    print(results["criteria"])


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
