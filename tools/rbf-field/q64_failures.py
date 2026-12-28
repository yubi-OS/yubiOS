"""Attribute selected-frame errors and changes to explicit switch combinations."""

from collections import Counter

from q53_data import save
from q55_freeze import digest
from q64_score import groups, record


def diagnostics(root):
    rows, bank = record(root)
    summary = {}
    examples = []
    for name, rs in groups(rows):
        if any(len(r["facts"]) != 1 for r in rs):
            continue
        c = Counter()
        by_form = {}
        for r in rs:
            g = r["facts"][0]
            case = bank[digest(r["text"])]
            frames = case["frames"]
            form = str(r.get("form", "other"))
            totals = by_form.setdefault(form, Counter())
            totals["n"] += 1
            totals["covered"] += g in case["offered"]
            for arm in ("q56", "wide", "q64"):
                totals[arm] += frames.get(arm) == g
            if not frames:
                c["non_event"] += 1
                continue
            a, b, f = [frames[k] for k in ("q56", "wide", "q64")]
            if any(f[k] != a[k] for k in ("count", "item", "negative")):
                raise ValueError("unintended field drift")
            c["neither_reader"] += f != a and f != b
            c["new_correct"] += f != a and f != b and f == g
            c["either_correct"] += g in (a, b)
            c["lost_either"] += g in (a, b) and f != g
            c["absent"] += g not in case["offered"]
            c["missed"] += g in case["offered"] and f != g
            if {a["actor"], a["recipient"]} != {g["actor"], g["recipient"]} or any(
                a[k] != g[k] for k in ("count", "item", "negative")
            ):
                c["fixed_wrong"] += 1
            else:
                role = int(a["actor"] == g["actor"])
                verb = int(a["verb"] == g["verb"])
                u = int(f["actor"] == g["actor"]) - role
                w = int(f["verb"] == g["verb"]) - verb
                c["role_term"] += u * verb
                c["verb_term"] += w * role
                c["interaction"] += u * w
            if name == "single":
                examples.append(
                    {
                        "id": r["id"],
                        "offered": g in case["offered"],
                        "q56": a,
                        "wide": b,
                        "q64": f,
                    }
                )
        if c["role_term"] + c["verb_term"] + c["interaction"] != sum(
            v["q64"] - v["q56"] for v in by_form.values()
        ):
            raise ValueError("inconsistent gain attribution")
        summary[name] = {"totals": dict(c), "forms": by_form}
    save(root / "diagnostics.json", {"groups": summary, "event_examples": examples})
    return summary
