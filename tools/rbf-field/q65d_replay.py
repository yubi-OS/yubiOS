"""Verify the Q65d aggregates or reconstruct both experiments from a private kit."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import q65_run
import q65c_mechanism as mechanism
import q65c_replay
import q65d_evidence_test as evidence
import q65d_fit
import q65d_panel as panel
import ssm_weights
import torch
from q53_data import load, save, sha
from q64_replay import restore
from q65_delivery import deliver
from q65_diagnostics import diagnostics
from q65_panel import FAMILIES
from q65_replay import gates as main_gates
from q65_score import score
from q65b_replay import verify_paired

TRIAL = q65_run.Q65D
ROOT = TRIAL.root


def fingerprints(kit=None):
    return q65c_replay.fingerprints(kit, root=ROOT)


def checkpoints(kit=None):
    """Link the trained correction to the three earlier panels, never this one."""
    fingerprints(kit)
    training = load(ROOT / "training.json")
    base = load(q65_run.DEFAULT.root / "fit.json")
    prior = load(q65_run.Q65B.root / "fit.json")
    history = []
    for archive in q65d_fit.PANELS:
        manifest = load(archive / "fingerprints.json")
        history.append(
            {
                "panel": manifest["inputs"]["panel.json"],
                "lists": manifest["inputs"]["lists.json"],
                "batches": manifest["source_batches"],
                "rows": 1536,
            }
        )
    here = Path(__file__).parent
    if (
        sha(q65_run.DEFAULT.root / "q65.npz") != base["model"]
        or sha(q65_run.Q65B.root / "q65b.npz") != prior["model"]
        or sha(here / "q65_reader.py") != base["reader"]
        or sha(here / "q65b_reader.py") != prior["reader"]
        or prior["base"] != base["model"]
        or training["base"] != base["model"]
        or training["training"] != history
        or training["rows"] != 4608
        or training["trainer"] != sha(q65d_fit.__file__)
        or training["model"] != sha(ROOT / "pair.npz")
        or sha(here / "q65d_source.py") != load(ROOT / "design.json")["source_code"]
    ):
        raise ValueError("Q65d checkpoint drift")


def _check_split(split, conditions, size):
    """Bound joint successes using each marginal and reconcile polarity totals."""
    if split["all"]["n"] != size or (size == 48 and split["positive"]["n"] != 24):
        raise ValueError("invalid evidence denominator")
    for part in ("all", "positive", "negative"):
        row = split[part]
        n = row["n"]
        hits = [row[c]["exact"] for c in conditions]
        if not (
            max(0, sum(hits) - (len(hits) - 1) * n) <= row["complete"] <= min(hits)
        ):
            raise ValueError("infeasible matched evidence counts")
        for c in conditions:
            v = row[c]
            if (
                min(v.values()) < 0
                or v["exact"] + v["false_alarm"] > n
                or v["false_alarm"] > v["emitted"]
                or (c == "asserted" and (v["false_alarm"] or v["exact"] > v["emitted"]))
            ):
                raise ValueError("infeasible evidence marginal")
    for key in ("n", "complete", *conditions):
        a, b, full = (split[group][key] for group in ("positive", "negative", "all"))
        expected = {k: a[k] + b[k] for k in full} if key in conditions else a + b
        if full != expected:
            raise ValueError("evidence polarity totals disagree")


def check_warrants(report, archive):
    """Audit the separate evidence gate. Passive readback remains diagnostic."""
    for k in ("warrants", "attribution"):
        if archive[k + ".json"] != report["inputs"][k]:
            raise ValueError("evidence input mismatch")
    fresh = report["fresh"]
    for reader in evidence.READERS:
        _check_split(report["development_direct"][reader], evidence.PAIR, 24)
        stages = fresh[reader]
        for stage in ("direct", "bound", "passive"):
            _check_split(stages[stage], evidence.TRIPLE, 48)
        for sign in ("positive", "negative"):
            for c in evidence.TRIPLE:
                direct, bound, passive = (
                    stages[s][sign][c] for s in ("direct", "bound", "passive")
                )
                if (
                    direct["unsupported"]
                    or direct["emitted"] != bound["emitted"] + bound["unsupported"]
                    or any(
                        bound[k] != passive[k]
                        for k in ("emitted", "unsupported", "false_alarm")
                    )
                    or (
                        c != "asserted"
                        and not direct["exact"] == bound["exact"] == passive["exact"]
                    )
                ):
                    raise ValueError("inconsistent evidence transport")
    checks = evidence.gates(fresh)
    if checks != report["checks"] or report["passed"] is not all(checks.values()):
        raise ValueError("warrants decision drift")


def gates(result, delivery, report):
    decisions = main_gates(result, delivery, trial=TRIAL)
    decisions["warrants"] = report["passed"]
    decisions["joint"] = decisions["joint"] and decisions["warrants"]
    return decisions


def transitions(report, result):
    """Cross-check repairs, losses and preserved choices against absolute totals."""
    for name in mechanism.GROUPS:
        group = report["whole"][name]
        labels = [f + "_clean" for f in FAMILIES] if name == "clean" else [name]

        def count(arm, key, labels=labels):
            return sum(result["counts"][g]["whole"][arm][key] for g in labels)

        for after, priors in mechanism.D_READERS.items():
            if count(after, "n") != group["n"]:
                raise ValueError("transition denominator drift")
            for before in priors:
                for field in mechanism.FIELDS:
                    row = group[after][before][field]
                    wins, losses, same = (
                        row["repairs"],
                        row["losses"],
                        row["same_correct"],
                    )
                    if (
                        min(row.values()) < 0
                        or wins + losses + same + row["both_wrong"] != group["n"]
                        or not wins + losses <= row["changed"] <= group["n"] - same
                    ):
                        raise ValueError("invalid transition counts")
                    key = "negative" if field == "polarity" else field
                    if field != "actor" and (
                        wins + same != count(after, key)
                        or losses + same != count(before, key)
                    ):
                        raise ValueError("transition disagrees with totals")
    for name in ("guard", "empty"):
        for side, method in (("pre_menu", "direct"), ("post_menu", "bound")):
            counts = result["counts"][name]["source"][method]
            if any(
                counts[k] != report["source"][name][side][k]
                for k in ("false_alarm", "emitted")
            ):
                raise ValueError("scope transition drift")


def check_recount(result, audit):
    for name, branches in audit["counts"].items():
        for branch, arms in branches.items():
            for arm, counts in arms.items():
                c = result["counts"][name][branch][arm]
                if any(c.get(k, 0) != v for k, v in counts.items()):
                    raise ValueError("aggregate recount drift")
    for family in FAMILIES:
        tests = result["paired"][family]
        for branch, fields in audit["paired"][family].items():
            for field, counts in fields.items():
                test = (
                    tests["clean_nine"]
                    if (branch, field) == ("clean", "nine")
                    else tests[branch][field]
                )
                blocks = test["registry_counts"]
                totals = [sum(col) for col in zip(*blocks, strict=True)]
                if totals != [counts[k] for k in ("before", "after", "n")] or any(
                    counts[k] != v for k, v in test.items() if k != "registry_counts"
                ):
                    raise ValueError("independent paired recount drift")
        whole = result["counts"][family]["whole"]
        for arm in TRIAL.arms[:-1]:
            for metric in ("exact", "direction"):
                if (
                    tests[arm][metric]["gain"]
                    != whole[TRIAL.target][metric] - whole[arm][metric]
                ):
                    raise ValueError("paired total drift")


def check_decisions(result):
    """Apply the unchanged Q65c rules with Q65d in the challenger slot."""
    if result["guard_regression"]["n"] != 1128 + 128 + 48:
        raise ValueError("incomplete historical controls")
    # Only the wide challenger changes name. Keep all baselines, including
    # stock, matched Q56, refit Q56, Q64b and Q65, in their original slots.
    counts = dict(result["counts"])
    for key in ("single", *(f + "_clean" for f in FAMILIES)):
        row = counts[key]
        counts[key] = dict(
            row, whole=dict(row["whole"], q65c=row["whole"][TRIAL.target])
        )
    floors = {
        k.replace(TRIAL.target + "_", "q65c_"): v
        for k, v in result["preservation"].items()
    }
    q65c_replay.check_decisions(dict(result, counts=counts, preservation=floors))


def aggregate():
    """Verify the public arithmetic without implying access to the observations."""
    checkpoints()
    inventory = load(ROOT / "inventory.json")
    menus = load(ROOT / "lists.json")
    seal = load(ROOT / "seal.json")
    delivery = load(ROOT / "delivery.json")
    size = sum(panel.SIZES.values()) + load(ROOT / "design.json")["spans"]
    if (
        list(TRIAL.arms) != seal["arms"]
        or inventory["counts"] != panel.SIZES
        or any(inventory["overlap"].values())
        or size != menus["observations"]
        or size != menus["codec"]
        or seal["extra"] != delivery["extra"]["rows"]
    ):
        raise ValueError("inventory or seal drift")
    result = load(ROOT / "results.json")
    comparisons = verify_paired(result["paired"])
    check_recount(result, load(ROOT / "recount.json"))
    transitions(load(ROOT / "mechanism.json"), result)
    check_decisions(result)
    report = load(ROOT / "warrants-results.json")
    check_warrants(report, inventory["archive"])
    decisions = gates(result, delivery, report)
    if not comparisons or decisions != load(ROOT / "gates.json"):
        raise ValueError("joint decision drift")
    return {"paired": comparisons, "numerical": False, "gates": decisions}


def check(folder, *names):
    for name in names:
        if sha(folder / name) != sha(ROOT / name):
            raise ValueError("Q65d replay drift in " + name)


def run(folder, kit):
    """Regenerate menus and choices. Never read archived decisions as inputs."""
    checkpoints(kit)
    for name in ("blind.json", *panel.ARCHIVES):
        shutil.copyfile(kit / name, folder / name)
    panel.inventory(folder)
    panel.prepare(folder)
    check(folder, "inventory.json", "design.json")
    weights = folder / "weights"
    ssm_weights.install(weights, replay=True)
    fit = load(kit / "fit.json")
    if (
        sha(Path(__file__).with_name("q65d_reader.py")) != fit["reader"]
        or sha(weights / "direction.npz") != fit["q56"]
        or sha(weights / "q64b-sign.json") != fit["polarity"]
    ):
        raise ValueError("Q65d reader drift")
    shutil.copyfile(q65_run.DEFAULT.root / "q65.npz", folder / "q65.npz")
    for tag in ("source", "span"):
        restore(folder, kit, tag)
    q65_run.propose(folder, weights, trial=TRIAL)
    (folder / "frozen").mkdir()
    shutil.copyfile(kit / "lists.json", folder / "frozen/lists.json")
    q65_run.frozen(folder, "lists", trial=TRIAL)
    restore(folder, kit, "keys")
    q65_run.choose(folder, weights, trial=TRIAL)
    q65_run.frozen(folder, "choices", trial=TRIAL)
    restore(folder, kit, "extra")
    delivery = deliver(folder, weights, trial=TRIAL)
    result = score(folder, trial=TRIAL)
    diagnostics(folder, trial=TRIAL)
    mechanism.run(folder, trial=TRIAL)
    check(
        folder,
        "delivery.json",
        "results.json",
        "recount.json",
        "diagnostics.json",
        "mechanism.json",
    )
    evidence.prepare(folder)
    restore(folder, kit, "wspan")
    evidence.feedback(folder, weights)
    restore(folder, kit, "wreturn")
    report = evidence.run(folder, weights)
    save(folder / "gates.json", gates(result, delivery, report))
    check(folder, "warrants-results.json", "gates.json")
    return {**aggregate(), "numerical": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, help="Extracted Q65d replay kit")
    parser.add_argument(
        "--fingerprints", action="store_true", help="Verify hashes only"
    )
    args = parser.parse_args()
    torch.set_num_threads(1)
    if args.fingerprints:
        print(json.dumps(fingerprints(args.private)))
    elif args.private:
        with TemporaryDirectory() as tmp:
            print(json.dumps(run(Path(tmp), args.private)))
    else:
        print(json.dumps(aggregate()))
