"""Produce label-blind Q57 decisions. Run before joining the evaluation targets."""

import sys
from pathlib import Path

import numpy as np
from q53_data import HERE, load, save, sha
from q55_freeze import digest
from q57_cache import stream
from q57_data import D
from q57_gain import acquire, edge_scores, fit, infer, observation, profile, shortlist

WAVES = ("test", "replica")
CUTS = (0.5, 0.65, 0.8, 0.9, 0.95, 0.99, 0.999)
GAINS = (0.25, 0.5, 0.75, 1.0)


def read(root):
    initial = load(root / "lists.json")
    rank = load(root / "rank.json")
    if (
        initial != load(D / "lists.json")
        or sha(root / "proposals.json") != initial["proposals"]
        or sha(root / "worlds.json") != load(D / "design.json")["worlds"]
        or sha(root / "picks.json") != rank["picks"]
        or sha(root / "lists.json") != rank["lists"]
    ):
        raise ValueError("freeze mismatch")
    src, s = stream(root, "source")
    anchors, w = stream(root, "window")
    if s != initial["source"] or w != initial["window"]:
        raise ValueError("changed data")
    return (
        load(root / "worlds.json"),
        src,
        anchors,
        load(root / "proposals.json"),
        load(root / "picks.json"),
    )


def vectors(pool, src, anchors, groups, picks):
    reports = []
    windows = []
    for row in pool:
        k = digest(row["text"])
        reports.append(profile(src[row["text"]], groups[k], picks[k]))
        windows.append((anchors.get(row["time"]), anchors.get(row["cue"])))
    return reports, windows


def purchase(reports, windows, anchors, bought, shuffle=False):
    observed = [None] * len(reports)
    for pos, i in enumerate(bought):
        idx = bought[(pos + 1) % len(bought)] if shuffle else i
        observed[i] = observation(reports[i], *windows[idx], anchors)
    return observed


def options(reports, windows, anchors, index, rate, random=False, shuffle=False):
    rng = np.random.default_rng(5790 + index) if random else None
    # Distribute the exact rate over successive fixed-size pools.
    count = lambda j: j * len(reports) * rate // 100
    bought = acquire(reports, shortlist(reports), count(index + 1) - count(index), rng)
    return bought, purchase(reports, windows, anchors, bought, shuffle)


def calibrate(model, reference, anchors, groups):
    scores = {g: {"complete": 0, "roles": 0, "polarity": 0} for g in (0, *GAINS)}
    links = {cut: [0, 0, 0] for cut in CUTS}
    for index, (reports, windows, rows) in enumerate(reference):
        _, notes = options(reports, windows, anchors, index, 25)
        edges = edge_scores(reports, notes, model)
        for gain, s in scores.items():
            choice = infer(reports, notes, model, edges, shrink=gain)[0]
            for r, i in zip(rows, choice, strict=True):
                f = groups[digest(r["text"])]["options"][i]["frame"]
                gold = r["gold"]
                s["complete"] += int(f == gold)
                s["roles"] += int(
                    f is not None
                    and all(f[k] == gold[k] for k in ("actor", "recipient"))
                )
                s["polarity"] += int(
                    f is not None and f["negative"] == gold["negative"]
                )
        for cut, counts in links.items():
            ids = infer(reports, notes, model, edges, cut=cut)[1]
            for i, a in enumerate(rows):
                for j, b in enumerate(rows[:i]):
                    if any(r["family"] in ("hidden", "dispute") for r in (a, b)):
                        continue
                    truth = a["event"] == b["event"]
                    pred = ids[i] == ids[j]
                    counts[0] += int(truth and pred)
                    counts[1] += int(pred and not truth)
                    counts[2] += int(truth and not pred)
    # Positive gain arm vs no intervention. Break ties toward smaller gain.
    chosen = max(
        GAINS,
        key=lambda g: (
            scores[g]["complete"],
            scores[g]["polarity"],
            scores[g]["roles"],
            -g,
        ),
    )

    def criterion(c):
        tp, fp, fn = links[c]
        return (
            tp > 0 and tp >= 0.95 * (tp + fp),
            2 * tp / max(2 * tp + fp + fn, 1),
            -fp,
            c,
        )

    cut = max(CUTS, key=criterion)
    return {
        "shrink": chosen,
        "cut": cut,
        "calibration": scores,
        "links_tp_fp_fn": links,
        "deploy": False,
        "fit": "reference only, positive dose and partition threshold on disjoint calibration pools",
    }


def blind(reports, windows, anchors, index, model, settings):
    arms = {}
    info = {}
    for name, rate in (
        ("vector", 0),
        ("small", 10),
        ("gain", 25),
        ("full", 100),
        ("random", 25),
        ("shuffle", 25),
    ):
        bought, notes = options(
            reports,
            windows,
            anchors,
            index,
            rate,
            random=name == "random",
            shuffle=name == "shuffle",
        )
        edges = edge_scores(reports, notes, model)
        pred, labels, debug, trace = infer(
            reports, notes, model, edges, shrink=settings["shrink"], cut=settings["cut"]
        )
        arms[name] = pred
        obj = {
            "labels": labels,
            "edges": [[i, j, e["link"]] for (i, j), e in edges.items()],
            "bought": bought,
            "cut": settings["cut"],
            "debug": debug,
        }
        if name in ("vector", "gain", "full", "shuffle", "random", "small"):
            info[name] = obj
        if name == "gain":
            info["messages"] = trace
            info["residual"] = [
                [i, j, e["k"], e["related"], e["window"]] for (i, j), e in edges.items()
            ]
            for other in ("reuse", "hard", "identity", "local", "unshrunk"):
                arms[other] = infer(
                    reports,
                    notes,
                    model,
                    edges,
                    mode=other if other != "unshrunk" else "soft",
                    shrink=1.0 if other == "unshrunk" else settings["shrink"],
                    cut=settings["cut"],
                )[0]
            if arms["reuse"] != [r["i"] for r in reports]:
                raise ValueError("self gain changed an independent optimum")
        if name == "full":
            arms["all_local"] = infer(reports, notes, model, edges, mode="local")[0]
    return {"arms": arms, "info": info}


def decide(root):
    data, src, anchors, groups, picks = read(root)

    def inputs(wave):
        return [vectors(pool, src, anchors, groups, picks) for pool in data[wave]]

    refs = inputs("reference")
    model = fit(
        [p for p, _ in refs],
        [purchase(p, w, anchors, list(range(len(p)))) for p, w in refs],
        data["reference"],
    )
    settings = calibrate(
        model,
        [
            (p, w, r)
            for (p, w), r in zip(
                inputs("calibration"), data["calibration"], strict=True
            )
        ],
        anchors,
        groups,
    )
    save(root / "fit.json", {"model": model, "settings": settings})
    results = {}
    selections = []
    for wave in WAVES:
        results[wave] = []
        for index, (p, w) in enumerate(inputs(wave)):
            prediction = blind(p, w, anchors, index, model, settings)
            results[wave].append(prediction)
            for row, a, choice in zip(
                data[wave][index], p, prediction["arms"]["gain"], strict=True
            ):
                for i in sorted({a["i"], choice}):
                    selections.append([row["text"], i])
    save(root / "blind.json", results)
    save(root / "selections.json", selections)
    save(
        root / "seal.json",
        {
            "files": {
                n: sha(root / n)
                for n in (
                    "rank.json",
                    "fit.json",
                    "blind.json",
                    "selections.json",
                    "worlds.json",
                )
            },
            "code": {
                n: sha(HERE / n)
                for n in (
                    "q57_cache.py",
                    "q57_gain.py",
                    "q57_partition.py",
                    "q57_decide.py",
                    "q57_data.py",
                    "q57_replica.py",
                )
            },
        },
    )
    print("Sealed", sha(root / "seal.json"))


if __name__ == "__main__":
    decide(Path(sys.argv[1]))
