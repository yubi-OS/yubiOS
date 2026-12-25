"""Join locked row-level choices to simulated EV02 sources. One source per arm."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from coverage_audit import claim
from q45_freeze import Source
from q48_data import digest, save
from q48_model import load
from q51_data import N, block
from q51_model import D


def evaluate(raw, out, i, model, block=block):
    texts, events, state, ids, y, _first, _ = block(i)
    facts = []
    target = []
    for j, t in enumerate(y):
        kind = state[t // 2] if t >= 0 else "unknown"
        facts.append(
            [claim(events[t])]
            if kind == "yes"
            else [claim(events[t]), claim(events[t ^ 1])]
            if kind == "conflict"
            else [claim(events[0], True)]
            if j == 96
            else []
        )
        target.append(ids.index(t) if kind == "yes" else -1)
    proposed = model["proposal"]
    receiver = model["receiver"]
    pred = np.asarray(out["events"]) * 2 + (np.array(out["m"][proposed]) < 0)
    pred[abs(np.array(out["m"][proposed])) <= 1e-10] = -1
    logs = {}

    def pay(label, rows, s):
        src = Source(raw, facts, events)
        log = []
        for j in rows:
            u = int(s[j])
            if u < 0:
                continue
            t = ids[u]
            reply = src.ask(j, t)
            n = 0
            if reply == "yes":
                proof, text, n = src.sent[j]
                a, v, b = events[t]
                assert proof == t and text == f"Report — {a} {v} {b}."
                assert (
                    texts[242 + u] == f"Report — {b} was {v} by {a}." and 0 < n <= 8192
                )
            assert (reply == "yes") == (target[j] == u)
            log.append([j, u, reply, n])
        src.ask.cache_clear()
        logs[label] = log
        good = [u for j, u, status, n in log if status == "yes"]
        stats = {
            "checks": len(log),
            "positive": len(good),
            "verified": len(set(good)),
            "bytes": sum(line[3] for line in log),
            "replies": dict(Counter(line[2] for line in log)),
        }
        for tag, key in [("old", "base"), ("new", receiver)]:
            hits = [u for u in good if out["read"][key][u] == u]
            stats[tag] = len(set(hits))
            stats[tag + "Total"] = len(hits)
            stats[tag + "Reached"] = len({u // 2 for u in hits})
            stats[tag + "Both"] = stats[tag] - stats[tag + "Reached"]
        return stats

    result = {}
    for name, p in out["plans"].items():
        if name.startswith("cost"):
            result[name] = pay(name, p["rows"], pred)
            result[name]["cost"] = result[name]["checks"] + p["extra"]
            result[name]["repeatNoAlternative"] = len(p["rows"]) - len(set(p["rows"]))
            continue
        data = {}
        pool = p["pool"]
        eligible = [j for j in pool if target[j] >= 0]
        assert (
            len(eligible)
            == len({target[j] for j in eligible})
            == (3 if name == "oneway" else 6)
        )
        for arm, values in p["claims"].items():
            s = dict(zip(pool, values, strict=True))
            choices = p["choices"][arm]
            assert len(set(choices)) == len(choices) <= len(pool) // 2
            if arm == "new":
                assert list(pred[pool]) == values
            stats = pay(name + "_" + arm, choices, s)
            stats["eligible"] = len(eligible)
            stats["oriented"] = sum(s[j] == target[j] for j in eligible)
            errors = Counter()
            for j in eligible:
                u = target[j]
                if s[j] < 0:
                    errors["tie"] += 1
                elif s[j] // 2 != u // 2:
                    errors["event"] += 1
                elif s[j] != u:
                    errors["reversal"] += 1
                elif j not in choices:
                    errors["unbought"] += 1
                elif out["read"][receiver if arm == "new" else "base"][u] != u:
                    errors["readback"] += 1
                else:
                    errors["delivered"] += 1
            stats["loss"] = dict(errors)
            assert errors["delivered"] == stats["new" if arm == "new" else "old"]
            data[arm] = stats
            if arm in ("base", "new"):
                alt = "base" if arm == "new" else "new"
                data[arm + "_otherOrder"] = pay(
                    name + "_" + arm + "_otherOrder", p["choices"][alt], s
                )
            if name == "primary" and arm == "base":
                data["random"] = pay(name + "_random", p["choices"]["random"], s)
        if "direct" in p["claims"]:
            for arm, order in [("direct", "new"), ("new", "direct")]:
                data[arm + "_on_" + order] = pay(
                    name + "_" + arm + "_on_" + order,
                    p["choices"][order],
                    dict(zip(pool, p["claims"][arm], strict=True)),
                )
        result[name] = data
    return result, logs


def run(root):
    blind = load(D / "blind.json")
    assert digest(root / "blind.json") == digest(D / "blind.json")
    for f in ["model", "manifest", "protocol"]:
        assert digest(D / (f + ".json")) == blind[f]
    model = load(D / "model.json")
    reports = []
    receipts = []
    for i in range(N):
        f = root / f"{i}.f32"
        p = root / f"{i}.blind"
        assert [digest(f), digest(p)] == blind["blocks"][str(i)]
        assert load(root / f"{i}.json") == block(i)[0]
        report, logs = evaluate(
            np.fromfile(f, "<f4").reshape(262, -1)[100:242], load(p), i, model
        )
        reports.append(report)
        receipts.append(logs)
    save(root / "reports.json", reports)
    save(root / "receipts.json", receipts)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
