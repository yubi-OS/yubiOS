"""Independent public arithmetic for Q65e. Numerical inference still requires the private kit."""

import json
from collections import Counter
from pathlib import Path

import numpy as np
import q65c_mechanism as mechanism
import q65c_replay
import q65d_replay
from q53_data import load
from q65_recount import C_SIZES, FAMILIES, SOURCE
from q65_run import Q65E


def _require(ok, name):
    if not ok:
        raise ValueError("Q65e inconsistent " + name)


def _paired(test, before, after, size, draws, audit=None):
    """Reconstruct both tails using integer convolution, retaining sign-flip ties."""
    rows = test["registry_counts"]
    _require(
        len(rows) == 16
        and all(
            n == size and all(type(z) is int and 0 <= z <= n for z in (a, b))
            for a, b, n in rows
        ),
        "blocks",
    )
    diff = np.array([b - a for a, b, _ in rows])
    _require(
        sum(a for a, _, _ in rows) == before and sum(b for _, b, _ in rows) == after,
        "paired totals",
    )
    dist = Counter({0: 1})
    for d in diff.tolist():
        step = Counter()
        for k, count in dist.items():
            step[k + d] += count
            step[k - d] += count
        dist = step
    gain = after - before
    tail = sum(v for k, v in dist.items() if abs(k) >= abs(gain)) / 65536
    limits = np.percentile(diff[draws].sum(axis=1) / (16 * size), [2.5, 97.5]).tolist()
    wins, losses = test["repairs"], test["losses"]
    _require(
        test["interval"] == limits
        and test["two_sided"] == tail
        and test["gain"] == gain == wins - losses
        and test["pass_gain"] is (limits[0] > 0 and tail <= 0.05),
        "paired inference",
    )
    _require(
        sum(max(0, b - a) for a, b, _ in rows)
        <= wins
        <= sum(min(n - a, b) for a, b, n in rows),
        "transition bounds",
    )
    if audit is not None:
        expected = {k: v for k, v in test.items() if k != "registry_counts"}
        expected.update(before=before, after=after, n=16 * size)
        _require(audit == expected, "paired recount")


def _tables(result, audit, trial):
    counts = result["counts"]
    sizes = {**C_SIZES, "authored": 160}
    for f in FAMILIES:
        sizes[f] = 512
        sizes.update({f + "_" + v: 256 for v in ("clean", "neutral", "cue")})
    _require(audit["counts"].keys() == sizes.keys(), "recount groups")
    for group, n in sizes.items():
        for path, arms, fields in (
            ("whole", trial.arms, ("exact", "direction")),
            ("source", SOURCE, ("exact", "false_alarm")),
        ):
            independent = audit["counts"][group][path]
            _require(set(independent) == set(arms), "recount arms")
            for arm in arms:
                c = counts[group][path][arm]
                _require(
                    c["n"] == n
                    and independent[arm] == {k: c.get(k, 0) for k in fields}
                    and all(0 <= c.get(k, 0) <= n for k in fields),
                    "recount",
                )
                if path == "whole":
                    width = 9 if arm in trial.narrow else 29
                    _require(
                        c["feedback"] == width * c["returned"]
                        and c["returned"]
                        == counts[group]["whole"]["stock"]["returned"],
                        "candidate budget",
                    )
    for path in ("source", "whole"):
        for arm, c in counts["authored"][path].items():
            for k in ("n", "exact", "false_alarm"):
                _require(
                    c[k]
                    == sum(
                        counts[g][path][arm][k] for g in ("single", "dual", "empty")
                    ),
                    "authored total",
                )
    draws = np.random.default_rng(50159).integers(16, size=(20000, 16))
    total = 0
    for f in FAMILIES:
        tests = result["paired"][f]
        rec = audit["paired"][f]
        narrow = {
            "nine_stock": "stock",
            "nine_prior": "q65_nine",
            "nine_q65c": "q65c_nine",
        }
        if trial == Q65E:
            narrow["nine_q65d"] = "q65d_nine"
        whole = counts[f]["whole"]
        for name, base in [*((a, a) for a in trial.arms[:-1]), *narrow.items()]:
            target = "nine" if name in narrow else trial.target
            for field in (
                "exact",
                "direction",
                "negative",
                "verb",
                *(("offered",) if name not in narrow else ()),
            ):
                row = (
                    rec[name][field]
                    if name != "nine_prior" and field in ("exact", "direction")
                    else None
                )
                _paired(
                    tests[name][field],
                    whole[base][field],
                    whole[target][field],
                    32,
                    draws,
                    row,
                )
                total += 1
        clean = counts[f + "_clean"]["whole"]
        for arm in trial.arms[:-1]:
            row = rec["clean"][arm] if arm in ("stock", "q56", "refit") else None
            _paired(
                tests["clean"][arm],
                clean[arm]["exact"],
                clean[trial.target]["exact"],
                16,
                draws,
                row,
            )
            total += 1
        _paired(
            tests["clean_nine"],
            clean["stock"]["exact"],
            clean["nine"]["exact"],
            16,
            draws,
            rec["clean"]["nine"],
        )
        total += 1
        source = counts[f]["source"]
        for arm in SOURCE:
            if arm != "bound":
                _paired(
                    tests["source"][arm],
                    source[arm]["exact"],
                    source["bound"]["exact"],
                    32,
                    draws,
                    rec["source"][arm],
                )
                total += 1
    return total


def _transitions(report, result, readers):
    for name in mechanism.GROUPS:
        groups = [f + "_clean" for f in FAMILIES] if name == "clean" else [name]
        row = report["whole"][name]
        for after, controls in readers.items():
            for before in controls:
                for field in mechanism.FIELDS:
                    c = row[after][before][field]
                    w, l, h = c["repairs"], c["losses"], c["same_correct"]
                    _require(
                        min(c.values()) >= 0
                        and w + l + h + c["both_wrong"] == row["n"]
                        and w + l <= c["changed"] <= row["n"] - h,
                        "transition counts",
                    )
                    for arm, correct in ((before, l + h), (after, w + h)):
                        key = "negative" if field == "polarity" else field
                        obs = [result["counts"][g]["whole"][arm] for g in groups]
                        _require(
                            sum(t["n"] for t in obs) == row["n"]
                            and (
                                field == "actor" or sum(t[key] for t in obs) == correct
                            ),
                            "transition margins",
                        )
    for g in ("guard", "empty"):
        for stage, method in (("pre_menu", "direct"), ("post_menu", "bound")):
            c = result["counts"][g]["source"][method]
            _require(
                report["source"][g][stage]
                == {k: c[k] for k in ("false_alarm", "emitted")},
                "nonassertions",
            )


def _delivery(report, result, trial):
    for name, c in result["counts"].items():
        row = report["source"][name]
        bound = c["source"]["bound"]
        _require(
            row["n"] == bound["n"]
            and row["exact"] == bound["exact"]
            and row["g5_exact"] == row["exact"] - row["lost"] + row["repaired"],
            "source return",
        )
    groups = [*FAMILIES, *(f + "_clean" for f in FAMILIES), "single", "open"]
    routed = 0
    for name in groups:
        table = result["counts"][name]["whole"]
        routed += table["stock"]["returned"]
        chart = report["stages"]["counts"][name]
        _require(
            chart["n"] == table["stock"]["n"]
            and chart.get("event", 0) == table["stock"]["returned"],
            "chart coverage",
        )
        for arm in trial.returns:
            v = report["vector"][name][arm]
            c = table[arm]
            n = c["returned"]
            _require(
                v["n"] == c["n"]
                and v.get("emitted", 0) == n
                and v.get("exact", 0) == c["exact"],
                "delivery denominator",
            )
            if n:
                same = v["same"] - v["wrong_retained"]
                _require(
                    0 <= same <= min(v["exact"], v["second_exact"])
                    and v["second_exact"] - same <= n - v["same"]
                    and v["same"] <= n
                    and 0 <= v["g5_exact"] <= n
                    and 0 <= v["g5_repair"] <= v["g5_change"] <= n,
                    "readback",
                )
    runtime = report["runtime"]
    _require(
        runtime["reports"] == 1960
        and all(runtime[a] == routed for a in ("stock", "nine", trial.target)),
        "live parity",
    )
    ledger = load(Q65E.root.parent / "q64/ledger.json")
    _require(
        report["journal_regression"]
        == {k: v for k, v in ledger.items() if k != "row_sha256"},
        "journals",
    )
    expected = {}
    for f in FAMILIES:
        rows = report["vector"][f]
        expected[f + "_nine"] = rows["nine"]["g5_exact"] > rows["stock"]["g5_exact"]
        expected[f + "_wide"] = rows[trial.target]["g5_exact"] > max(
            rows[a]["g5_exact"] for a in ("stock", "q56")
        )
    _require(expected == report["passive"], "passive decisions")
    return all(expected.values())


def _decisions(result):
    _require(result["guard_regression"]["n"] == 2008, "archive")
    # Apply the original Q65c predicates with only the challenger name changed.
    counts = dict(result["counts"])
    for name in ("single", "request_clean", "agenda_clean"):
        row = counts[name]
        counts[name] = dict(row, whole=dict(row["whole"], q65c=row["whole"]["q65e"]))
    floors = {k.replace("q65e_", "q65c_"): v for k, v in result["preservation"].items()}
    q65c_replay.check_decisions(dict(result, counts=counts, preservation=floors))


def check(root):
    """Verify all public gates. A failed experiment is a valid replay outcome."""
    root = Path(root)

    def read(name):
        return load(root / (name + ".json"))

    result = read("results")
    delivery = read("delivery")
    inventory = read("inventory")
    seal = read("seal")
    lists = read("lists")
    _require(
        inventory["counts"] == C_SIZES
        and not any(inventory["overlap"].values())
        and lists["codec"] == lists["observations"] == 1960 + read("design")["spans"]
        and seal["arms"] == list(Q65E.arms)
        and seal["extra"] == delivery["extra"]["rows"],
        "inventory",
    )
    paired = _tables(result, read("recount"), Q65E)
    _transitions(read("mechanism"), result, mechanism.E_READERS)
    _decisions(result)
    report = read("warrants-results")
    q65d_replay.check_warrants(report, inventory["archive"], confirmation="q65e")
    fresh = report["fresh"]
    for stage in ("direct", "bound"):
        n = fresh["q65e"][stage]["all"]["complete"]
        _require(
            report["checks"][stage + "_gain"]
            is (
                n
                > max(fresh[k][stage]["all"]["complete"] for k in ("original", "q65c"))
            ),
            "strict evidence gain",
        )
    gates = {
        key: all(result[key].values()) for key in ("vector", "preservation", "source")
    }
    gates["delivery"] = _delivery(delivery, result, Q65E)
    gates["warrants"] = report["passed"]
    gates["joint"] = all(gates.values())
    _require(read("gates") == gates, "joint decision")
    return {"paired": paired, "numerical": False, "gates": gates}


if __name__ == "__main__":
    print(json.dumps(check(Q65E.root)))
