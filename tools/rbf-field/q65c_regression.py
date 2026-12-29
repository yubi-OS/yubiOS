"""Post-hoc Q65c commitment regression on the original sealed observations.

No vector, proposal generator, second trial or fresh feedback is needed. The
amendment can remove original slots only. Evaluate Q56 on the very same
surviving slots, including failed routes. All returned quantities are aggregate.
"""

import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import q64b_panel
import q65_score
import q65c_commitment
from q53_data import load, sha
from q55_freeze import digest
from q64b_panel import accepted
from q65_panel import FAMILIES
from q65_run import DEFAULT, Q65B, Q65C
from q65c_scope_run import trace

METHODS = ("old", "prior", "stock", "direct", "bound")


def _sealed(prior):
    """Use the original inventory, choice seal and checks for both kit layouts."""
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name in ("inventory.json", "design.json"):
            shutil.copyfile(Q65C.root / name, folder / name)
        for name in ("panel", "lists", "menu", "picks", "choices", "cuts", "captions"):
            file = name + ".json"
            shutil.copyfile(prior / file, folder / file)
        (folder / "frozen").mkdir()
        # The public choice receipt commits to the private lists digest.
        shutil.copyfile(folder / "lists.json", folder / "frozen/lists.json")
        rows, bank = q65_score.record(folder, trial=Q65C)
        return rows, bank, load(folder / "cuts.json")


def _amend(row, cuts, model, revised):
    key = digest(row["text"])
    before, after = trace(model, row["text"], revised=revised)
    if before != cuts[key]["trace"]:
        raise ValueError("Q65c original trace drift")
    surviving = []
    slots = iter(row["branches"]["new"])
    for first, second in zip(before, after, strict=True):
        if accepted([first]):
            slot = next(slots)
            if accepted([second]):
                surviving.append(slot)
    facts = [m["frame"] for m in accepted(after)]
    if next(slots, None) is not None or len(surviving) != len(facts):
        raise ValueError("amendment changed the span inventory")
    return {
        **row,
        "branches": {**row["branches"], "new": surviving},
        "new_facts": facts,
    }


def _archive(prior, model, registered, revised):
    path = prior / "old-evidence.json"
    if sha(path) != load(Q65B.root / "scope-check.json")["challenge"]:
        raise ValueError("changed historical evidence")
    history = {
        "q64b": q64b_panel.rows(),
        "q65": load(DEFAULT.root / "panel.json"),
        "guarded": load(DEFAULT.root / "guarded-panel.json"),
        "q65b": load(Q65B.root / "panel.json"),
        "evidence": load(path),
    }
    panels = {}
    for name, data in history.items():
        n = 0
        for r in data:
            if r["type"] not in ("guard", "empty"):
                continue
            n += 1
            before, after = trace(model, r["text"], revised=revised)
            # The historic readers had zero proposals. Without proposals
            # there is no span to bind. Do not impute a menu result otherwise.
            if r["facts"] or accepted(before) or accepted(after):
                raise ValueError("archived guard regression")
        panels[name] = n
    total = sum(panels.values())
    if registered != {"n": total, "proposals": 0}:
        raise ValueError("archived denominators changed")
    return {
        "n": total,
        "panels": panels,
        "pre_menu": {"emitted": 0, "false_alarm": 0},
        "post_menu": {"emitted": 0, "false_alarm": 0},
        "bound_by_empty_input": True,
    }


def _summary(group, bank, amended, baseline):
    before = {m: Counter() for m in METHODS}
    after = {m: Counter() for m in METHODS}
    positives = {m: Counter() for m in ("direct", "bound")}
    for row in group:
        new = amended[row["id"]]
        for method in METHODS:
            a = q65_score.source(row, bank, method)
            b = q65_score.source(new, bank, method)
            before[method].update(a)
            after[method].update(b)
            if row["facts"] and method in positives:
                positives[method].update(
                    n=1,
                    before=a["exact"],
                    after=b["exact"],
                    repairs=int(b["exact"] > a["exact"]),
                    losses=int(b["exact"] < a["exact"]),
                )
    for m in METHODS:
        if dict(before[m]) != baseline[m]:
            raise ValueError("original source controls did not reproduce")
    return {"counts": after, "positive": positives}


def regression(prior, *, revised=False):
    """Check the original Q65c source criteria again, without replacing them."""
    prior = Path(prior)
    rows, bank, cuts = _sealed(prior)
    original = load(Q65C.root / "results.json")
    model = q65c_commitment.fit()
    historical = _archive(prior, model, original["guard_regression"], revised)
    amended = {r["id"]: _amend(r, cuts, model, revised) for r in rows}
    counts, positives, paired, gates = {}, {}, {}, {}
    for name, group in q65_score.groups(rows, trial=Q65C):
        summary = _summary(group, bank, amended, original["counts"][name]["source"])
        counts[name] = summary["counts"]
        if group and any(r["facts"] for r in group):
            positives[name] = summary["positive"]
        if name in FAMILIES:
            after = [amended[r["id"]] for r in group]
            paired[name] = q65_score.compare(
                after, bank, "old", "bound", path=q65_score.source
            )
            gates[name] = paired[name]["pass_gain"]
    for name in ("single", "dual", "authored"):
        s = counts[name]
        gates[name] = s["bound"]["exact"] > s["old"]["exact"]
    s = counts["authored"]
    gates["matched_stock"] = s["bound"]["exact"] > s["stock"]["exact"]
    gates["prior"] = s["bound"]["exact"] >= s["prior"]["exact"]
    guards = {}
    for name in ("guard", "empty"):
        gates[name] = not counts[name]["bound"]["false_alarm"]
        guards[name] = {
            stage: {
                side: {k: branch[method][k] for k in ("n", "false_alarm", "emitted")}
                for side, method in (("pre_menu", "direct"), ("post_menu", "bound"))
            }
            for stage, branch in (
                ("original", original["counts"][name]["source"]),
                ("amended", counts[name]),
            )
        }
    gates["pre_menu"] = all(not counts[k]["direct"]["false_alarm"] for k in guards)
    gates["historical"] = historical["pre_menu"]["emitted"] == 0
    if set(gates) != set(original["source"]):
        raise ValueError("source criteria changed")
    return {
        "post_hoc": True,
        "n": len(rows),
        "counts": counts,
        "positive": positives,
        "paired": paired,
        "guards": guards,
        "historical": historical,
        "gates": gates,
        "pass_source": all(gates.values()),
    }
