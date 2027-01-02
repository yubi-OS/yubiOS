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
import q65d_panel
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


def _panel(trial):
    if trial == q65_run.Q65E:
        import q65e_panel

        return q65e_panel
    if trial == TRIAL:
        return q65d_panel
    if trial == q65_run.D_CONFIRM:
        import q65d_confirm_panel

        return q65d_confirm_panel
    if trial == q65_run.D_VALIDATE:
        import q65d_validation_panel

        return q65d_validation_panel
    if trial == q65_run.D_RECOVERY:
        import q65d_recovery_panel

        return q65d_recovery_panel
    raise ValueError("unknown Q65d trial")


def evidence_mode(trial):
    if trial == q65_run.Q65E:
        return "q65e"
    return (
        "recovery"
        if trial in (q65_run.D_RECOVERY, q65_run.D_VALIDATE)
        else trial != TRIAL
    )


def fingerprints(kit=None, trial=TRIAL):
    return q65c_replay.fingerprints(kit, root=trial.root)


def checkpoints(kit=None, trial=TRIAL):
    """Link the trained correction to the three earlier panels, never this one."""
    fingerprints(kit, trial)
    source = "q65d_source.py" if trial == TRIAL else "q65d_complement.py"
    if trial in (q65_run.D_RECOVERY, q65_run.D_VALIDATE):
        source = "q65d_recovery.py"
    if trial == q65_run.Q65E:
        import q65e_fit

        source = "q65e_source.py"
        trained = load(trial.root / "training.json")
        if (
            trained["model"] != sha(trial.root / "construction.npz")
            or trained["trainer"] != sha(q65e_fit.__file__)
            or trained["controlled"] != 10752
            or trained["rows"] != 11136
            or len(trained["training"]) != 7
        ):
            raise ValueError("construction checkpoint drift")
        for path, entry in zip(q65e_fit.PANELS, trained["training"], strict=True):
            if entry["study"] != str(path.relative_to(ROOT.parent)) or entry[
                "rows"
            ] != (1536 if path in q65e_fit.C_PANELS else 1632):
                raise ValueError("construction training history drift")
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
        or sha(here / source) != load(trial.root / "design.json")["source_code"]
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


def check_warrants(report, archive, *, confirmation=False):
    """Audit the separate evidence gate. Passive readback remains diagnostic."""
    for k in () if confirmation == "q65e" else ("warrants", "attribution"):
        if archive[k + ".json"] != report["inputs"][k]:
            raise ValueError("evidence input mismatch")
    fresh = report["fresh"]
    for reader in evidence.readers(confirmation):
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
    checks = evidence.gates(fresh, confirmation=confirmation)
    if checks != report["checks"] or report["passed"] is not all(checks.values()):
        raise ValueError("warrants decision drift")


def gates(result, delivery, report, trial=TRIAL):
    decisions = main_gates(result, delivery, trial=trial)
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


def check_decisions(result, trial=TRIAL):
    """Apply the unchanged Q65c rules with Q65d in the challenger slot."""
    expected = {
        TRIAL: 1304,
        q65_run.D_CONFIRM: 1480,
        q65_run.D_RECOVERY: 1656,
        q65_run.D_VALIDATE: 1832,
    }[trial]
    if result["guard_regression"]["n"] != expected:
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


def aggregate(trial=TRIAL):
    """Verify the public arithmetic without implying access to the observations."""
    panel = _panel(trial)
    checkpoints(trial=trial)
    if trial == q65_run.Q65E:
        from q65e_check import check as check_e

        return check_e(trial.root)
    inventory = load(trial.root / "inventory.json")
    menus = load(trial.root / "lists.json")
    seal = load(trial.root / "seal.json")
    delivery = load(trial.root / "delivery.json")
    size = sum(panel.SIZES.values()) + load(trial.root / "design.json")["spans"]
    if (
        list(trial.arms) != seal["arms"]
        or inventory["counts"] != panel.SIZES
        or any(inventory["overlap"].values())
        or size != menus["observations"]
        or size != menus["codec"]
        or seal["extra"] != delivery["extra"]["rows"]
    ):
        raise ValueError("inventory or seal drift")
    result = load(trial.root / "results.json")
    comparisons = verify_paired(result["paired"])
    check_recount(result, load(trial.root / "recount.json"))
    transitions(load(trial.root / "mechanism.json"), result)
    check_decisions(result, trial)
    report = load(trial.root / "warrants-results.json")
    check_warrants(report, inventory["archive"], confirmation=evidence_mode(trial))
    decisions = gates(result, delivery, report, trial)
    if not comparisons or decisions != load(trial.root / "gates.json"):
        raise ValueError("joint decision drift")
    return {"paired": comparisons, "numerical": False, "gates": decisions}


def check(folder, *names, trial=TRIAL):
    for name in names:
        if sha(folder / name) != sha(trial.root / name):
            raise ValueError("Q65d replay drift in " + name)


def run(folder, kit, trial=TRIAL):
    """Regenerate menus and choices. Never read archived decisions as inputs."""
    panel = _panel(trial)
    confirmation = evidence_mode(trial)
    checkpoints(kit, trial)
    for name in ("blind.json", *panel.ARCHIVES):
        shutil.copyfile(kit / name, folder / name)
    panel.inventory(folder)
    panel.prepare(folder)
    if trial == q65_run.Q65E:
        check(folder, "inventory.json", trial=trial)
        shutil.copyfile(kit / "private-receipts.json", folder / "private-receipts.json")
        q65_run.frozen(folder, "design", trial=trial)
    else:
        check(folder, "inventory.json", "design.json", trial=trial)
    weights = folder / "weights"
    ssm_weights.install(weights, replay=True)
    fit = load(kit / "fit.json")
    selector = (
        "q65e_reader.py"
        if trial == q65_run.Q65E
        else "q65d_dual_reader.py"
        if trial == q65_run.D_VALIDATE
        else "q65d_confirm_reader.py"
        if confirmation
        else "q65d_reader.py"
    )
    if (
        sha(Path(__file__).with_name(selector)) != fit["reader"]
        or sha(weights / "direction.npz") != fit["q56"]
        or sha(weights / "q64b-sign.json") != fit["polarity"]
    ):
        raise ValueError("Q65d reader drift")
    shutil.copyfile(q65_run.DEFAULT.root / "q65.npz", folder / "q65.npz")
    for tag in ("source", "span"):
        restore(folder, kit, tag)
    q65_run.propose(folder, weights, trial=trial)
    (folder / "frozen").mkdir()
    shutil.copyfile(kit / "lists.json", folder / "frozen/lists.json")
    q65_run.frozen(folder, "lists", trial=trial)
    restore(folder, kit, "keys")
    q65_run.choose(folder, weights, trial=trial)
    q65_run.frozen(folder, "choices", trial=trial)
    restore(folder, kit, "extra")
    delivery = deliver(folder, weights, trial=trial)
    result = score(folder, trial=trial)
    diagnostics(folder, trial=trial)
    mechanism.run(folder, trial=trial)
    check(
        folder,
        "delivery.json",
        "results.json",
        "recount.json",
        "diagnostics.json",
        "mechanism.json",
        trial=trial,
    )
    evidence.prepare(folder, confirmation=confirmation)
    restore(folder, kit, "wspan")
    evidence.feedback(folder, weights, confirmation=confirmation)
    restore(folder, kit, "wreturn")
    report = evidence.run(folder, weights, confirmation=confirmation)
    save(folder / "gates.json", gates(result, delivery, report, trial))
    check(folder, "warrants-results.json", "gates.json", trial=trial)
    return {**aggregate(trial), "numerical": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, help="Extracted Q65d replay kit")
    parser.add_argument(
        "--fingerprints", action="store_true", help="Verify hashes only"
    )
    parser.add_argument(
        "--confirmation",
        action="store_true",
        help="Check the fresh three-reader qualification trial",
    )
    parser.add_argument(
        "--recovery", action="store_true", help="Check the fresh source recovery trial"
    )
    parser.add_argument(
        "--validation",
        action="store_true",
        help="Check the prospective dual-margin test",
    )
    parser.add_argument(
        "--q65e",
        action="store_true",
        help="Replay the Q65e construction and testimony trial",
    )
    args = parser.parse_args()
    if sum((args.recovery, args.confirmation, args.validation, args.q65e)) > 1:
        parser.error("choose one Q65d panel")
    selected = (
        q65_run.Q65E
        if args.q65e
        else q65_run.D_VALIDATE
        if args.validation
        else q65_run.D_RECOVERY
        if args.recovery
        else q65_run.D_CONFIRM
        if args.confirmation
        else TRIAL
    )
    torch.set_num_threads(1)
    if args.fingerprints:
        print(json.dumps(fingerprints(args.private, selected)))
    elif args.private:
        with TemporaryDirectory() as tmp:
            print(json.dumps(run(Path(tmp), args.private, selected)))
    else:
        print(json.dumps(aggregate(selected)))
