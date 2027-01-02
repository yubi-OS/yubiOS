"""Q66c count-only and inventory-screen sensitivity on archived Q65e reports.

No changed menu is purchased. Direction may change when the count changes.
On undated data only the archived percentile, not the original dyad wins, is
available here. Bound every bootstrap draw by the worst affected dyad.
"""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import Generator
from q63_predicate import AllVerbs
from q65_run import Q65E, frozen
from q66c_inventory import MODEL, evidence, recount
from q66c_switch import ROOT, previous_rows

OUTPUT = ROOT / "trial" / "preservation.json"
FAMILIES = ("request", "agenda")
ARMS = ("stock", "q56", "refit", "nine_stock")
FLOOR = -0.02


def limits(registered, lo, hi, draws):
    """Every actual gain lies between the two paired gains on each draw."""
    before, after, n = np.array(registered["registry_counts"]).T
    if (
        len(n) != 16
        or np.min(n) != np.max(n)
        or np.any(lo > hi)
        or np.any(after + lo < 0)
        or np.any(after + hi > n)
    ):
        raise ValueError("invalid dyad bounds")

    def quantile(shift):
        return float(
            np.percentile((after - before + shift)[draws].sum(axis=1) / n.sum(), 2.5)
        )

    if quantile(0) != registered["interval"][0]:
        raise ValueError("Q65e percentile drift")
    return [quantile(lo), quantile(hi)]


def classify(interval):
    low, high = interval
    if not -1 <= low <= high <= 1:
        raise ValueError("unordered interval")
    return "preserved" if low >= FLOOR else "failed" if high < FLOOR else "unresolved"


def screen(records, undated, filtered):
    base = load(Q65E.root / ("undated.json" if undated else "results.json"))
    draws = np.random.default_rng(50159).integers(16, size=(20000, 16))
    checks = {}
    for family in FAMILIES:
        for metric, size in (("clean", 16), ("direction", 32)):
            for arm in ARMS:
                changed = np.zeros(16, int)
                lo = np.zeros(16, int)
                hi = np.zeros(16, int)
                for rec in records:
                    if rec["family"] != family or rec["clean"] != (metric == "clean"):
                        continue
                    rejected = filtered and rec["rejected"]
                    if not (rejected or rec["changed"]):
                        continue
                    k = rec["block"]
                    changed[k] += 1
                    if undated:
                        lo[k] -= 1
                        hi[k] += int(metric == "direction" and not rejected)
                    else:
                        previous = rec["nine" if arm == "nine_stock" else "q65e"]
                        ok = previous[0 if metric == "clean" else 1]
                        lo[k] -= ok
                        hi[k] += int(metric == "direction" and not rejected) - ok
                if undated:
                    source = base["precision"][family + "_" + arm][metric]
                    prior = source["seed_lower"]
                    interval = [
                        max(-1, prior + int(lo.min()) / size),
                        min(1, prior + int(hi.max()) / size),
                    ]
                else:
                    reg = base["paired"][family]
                    source = (
                        reg[arm]["direction"]
                        if metric == "direction"
                        else reg["clean_nine"]
                        if arm == "nine_stock"
                        else reg["clean"][arm]
                    )
                    prior = source["interval"][0]
                    interval = limits(source, lo, hi, draws)
                checks[family + "_" + arm + "_" + metric] = {
                    "registered": prior,
                    "changed": int(changed.sum()),
                    "lower_percentile_range": interval,
                    "decision": classify(interval),
                }
    return {
        "checks": checks,
        "decisions": dict(Counter(c["decision"] for c in checks.values())),
    }


def summary(raw):
    result = {}
    for tag in ("primary", "undated"):
        rows = raw[tag]["affected"]
        if len({r["index"] for r in rows}) != len(rows):
            raise ValueError("duplicate affected row")
        total = raw[tag]["routed"]
        if total != 1627 or raw[tag]["n"] != 1632:
            raise ValueError("archive route drift")
        results = {}
        for name, filtered in (("count_only", False), ("inventory_and_count", True)):
            changed = sum(int(r["changed"]) for r in rows)
            rejected = sum(int(filtered and r["rejected"]) for r in rows)
            retained = total - sum(
                1 for r in rows if r["changed"] or (filtered and r["rejected"])
            )
            results[name] = {
                "count_before": total,
                "quantity_changes": changed,
                "withheld": rejected,
                "correct_count_retained": retained,
                **screen(rows, tag == "undated", filtered),
            }
        result[tag] = results
    return result


def run(primary, undated, weights):
    from q66c_event import Event

    if sha(primary / "panel.json") != load(Q65E.root / "inventory.json")["panel"]:
        raise ValueError("panel drift")
    rows = [
        r for r in load(primary / "panel.json") if r["type"] in (*FAMILIES, "single")
    ]
    picks = frozen(primary, "picks", trial=Q65E)
    receipt = frozen(primary, "choices", trial=Q65E)
    if sha(primary / "lists.json") != receipt["lists"] or receipt["arms"] != list(
        Q65E.arms
    ):
        raise ValueError("primary lists")
    lists = load(primary / "lists.json")
    for name in ("menu", "captions"):
        if sha(primary / (name + ".json")) != lists[name]:
            raise ValueError("primary menu")
    menus = load(primary / "menu.json")
    captions = load(primary / "captions.json")
    reader = Event(weights)
    gen = AllVerbs(Generator(weights))
    raw = {}
    for tag, folder in (("primary", False), ("undated", undated)):
        x, truth = previous_rows(primary, folder)
        support = recount(evidence(weights, x))
        eligible = support["inventory"]
        affected = []
        routed = 0
        for i, (row, v, gold, keep) in enumerate(
            zip(rows, x, truth, eligible, strict=True)
        ):
            if [gold] != row["facts"]:
                raise ValueError("target order")
            proposal = gen.propose(v)
            menu = proposal["options"] if proposal["route"] == "event" else []
            key = digest(row["text"])
            if not folder and [o["text"] for o in menu] != [
                captions[j] for j in menus[key]
            ]:
                raise ValueError("archived menu drift")
            if not menu:
                if keep:
                    raise ValueError("ineligible route")
                continue
            routed += 1
            if len(menu) != 29 or {o["frame"]["count"] for o in menu} != {
                gold["count"]
            }:
                raise ValueError(
                    "expected a correct archived count on every routed row"
                )
            count = int(reader.read(v))
            if count == gold["count"] and keep:
                continue
            rec = {
                "index": i,
                "family": row["type"],
                "clean": row.get("view") == "clean",
                "block": row.get("block"),
                "changed": count != gold["count"],
                "rejected": not keep,
            }
            if not folder:
                for width, arm in ((9, "nine"), (29, "q65e")):
                    j = picks[key][Q65E.arms.index(arm)]
                    if not 0 <= j < width:
                        raise ValueError("invalid choice")
                    f = menu[j]["frame"]
                    rec[arm] = [
                        int(f == gold),
                        int(all(f[k] == gold[k] for k in ("actor", "recipient"))),
                    ]
            affected.append(rec)
        raw[tag] = {
            "n": len(rows),
            "routed": routed,
            "routed_by_rule": {key: sum(flags) for key, flags in support.items()},
            "affected": affected,
        }
    return {
        "inputs": {
            f.name: sha(f)
            for f in (
                MODEL,
                OUTPUT.parent / "event-fit.json",
                OUTPUT.parent / "event.npz",
                primary / "panel.json",
                primary / "picks.json",
                Q65E.root / "results.json",
                Q65E.root / "undated.json",
            )
        },
        "method": "Q65e frozen selectors, count substitution before ranking. Changed count prevents exactness. Direction unknown unless rejected. No new keys.",
        "raw": raw,
        "results": summary(raw),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("primary", "undated", "weights"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    record = run(args.primary, args.undated, args.weights)
    if args.write and not OUTPUT.exists():
        save(OUTPUT, record)
    if record != load(OUTPUT):
        raise ValueError("preservation screen drift")
    for tag, v in record["results"].items():
        for rule, counts in v.items():
            print(tag, rule, {k: x for k, x in counts.items() if k != "checks"})
