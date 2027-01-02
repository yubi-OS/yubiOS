"""Check Q65c aggregates or regenerate every decision from the private inputs."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import q65_run
import q65c_ablation
import q65c_confirm_panel
import q65c_final_panel
import q65c_mechanism
import q65c_panel
import ssm_weights
import torch
from q53_data import load, save, sha
from q64_replay import restore
from q65_delivery import deliver
from q65_diagnostics import diagnostics
from q65_panel import FAMILIES
from q65_replay import gates
from q65_score import score
from q65b_replay import verify_paired

TRIAL = q65_run.Q65C
ROOT = TRIAL.root


def check(folder, *names, root=ROOT):
    for name in names:
        if sha(folder / name) != sha(root / name):
            raise ValueError("Q65c replay drift in " + name)


def fingerprints(kit=None, root=ROOT):
    """Corroborate local code and weights, then private inputs if supplied."""
    manifest = load(root / "fingerprints.json")
    if manifest["algorithm"] != "SHA-256":
        raise ValueError("unknown fingerprint format")
    here = Path(__file__).resolve().parents[2]
    if root == here / "papers/data/rbf-field/q65e" and kit:
        from q65e_panel import ARCHIVES

        private = load(kit / "private-receipts.json")
        required = {
            "blind.json",
            "cuts.json",
            "menu.json",
            "captions.json",
            "lists.json",
            "fit.json",
            "panel.json",
            "design.json",
            *ARCHIVES,
        }
        if set(private["inputs"]) != required:
            raise ValueError("incomplete private receipt")
        manifest["inputs"] = private["inputs"]
        manifest["source_batches"] = private["source_batches"]
    for key, base in (("repository", here), ("inputs", kit)):
        if base is None:
            continue
        for name, expected in manifest[key].items():
            actual = sha(base / name)
            if actual != expected:
                if key == "repository" and root != q65_run.Q65E.root:
                    # Preserve the historical locks. Only the enumerated
                    # public dispatcher transitions may replace a prior digest.
                    changes = load(q65_run.Q65E.root / "dispatch.json")
                    if changes.get(name) == {"before": expected, "after": actual}:
                        continue
                raise ValueError("Q65c fingerprint mismatch " + name)
    if kit and load(kit / "lists.json")["source"] != manifest["source_batches"]:
        raise ValueError("source manifest mismatch")
    return {
        key: len(manifest[key])
        for key in ("repository", "inputs")
        if kit or key == "repository"
    }


def checkpoints():
    fingerprints()
    base = load(q65_run.DEFAULT.root / "fit.json")
    prior = load(q65_run.Q65B.root / "fit.json")
    here = Path(__file__).parent
    if (
        sha(q65_run.DEFAULT.root / "q65.npz") != base["model"]
        or base["model"] != prior["base"]
        or sha(q65_run.Q65B.root / "q65b.npz") != prior["model"]
        or sha(here / "q65b_reader.py") != prior["reader"]
        or sha(here / "q65_reader.py") != base["reader"]
        or sha(here / "q65c_source.py") != load(ROOT / "design.json")["source_code"]
    ):
        raise ValueError("Q65c checkpoint drift")


def transitions(report, result):
    for name, group in report["whole"].items():
        names = [f + "_clean" for f in FAMILIES] if name == "clean" else [name]

        def count(arm, key, names=names):
            return sum(result["counts"][g]["whole"][arm][key] for g in names)

        for after, priors in q65c_mechanism.READERS.items():
            if count(after, "n") != group["n"]:
                raise ValueError("transition denominator drift")
            for before in priors:
                for field, row in group[after][before].items():
                    wins, losses = row["repairs"], row["losses"]
                    if (
                        min(row.values()) < 0
                        or wins + losses + row["same_correct"] + row["both_wrong"]
                        != group["n"]
                        or not wins + losses
                        <= row["changed"]
                        <= wins + losses + row["both_wrong"]
                    ):
                        raise ValueError("invalid transition counts")
                    if field == "actor":
                        continue
                    key = "negative" if field == "polarity" else field
                    if wins + row["same_correct"] != count(after, key) or losses + row[
                        "same_correct"
                    ] != count(before, key):
                        raise ValueError("transition disagrees with totals")
    for name in ("guard", "empty"):
        for side, method in (("pre_menu", "direct"), ("post_menu", "bound")):
            c = result["counts"][name]["source"][method]
            if any(c[k] != v for k, v in report["source"][name][side].items()):
                raise ValueError("scope transition drift")


def check_decisions(result):
    """Reconstruct the three recognition gates directly from public tables."""
    counts = result["counts"]
    vector, preservation, source = {}, {}, {}
    for family in FAMILIES:
        tests = result["paired"][family]
        vector[family + "_nine"] = tests["nine_stock"]["exact"]["pass_gain"]
        for before in ("stock", "q56", "refit", "nine"):
            if before == "nine":
                clean, direction = tests["clean_nine"], tests["nine_stock"]["direction"]
            else:
                vector[family + "_" + before] = tests[before]["exact"]["pass_gain"]
                clean, direction = tests["clean"][before], tests[before]["direction"]
            preservation[family + "_" + before] = all(
                metric["interval"][0] >= -0.02 for metric in (clean, direction)
            )
        preservation[family + "_q64b"] = tests["q64b"]["exact"]["gain"] >= 0
        source[family] = tests["source"]["old"]["pass_gain"]
    singles = counts["single"]["whole"]
    vector["single"] = singles["nine"]["exact"] > singles["stock"]["exact"] and singles[
        "q65c"
    ]["exact"] > max(singles[k]["exact"] for k in ("refit", "q56", "stock"))
    preservation["single"] = singles["q65c"]["exact"] >= singles["q64b"]["exact"]
    for arm, baseline in (("nine", "q65_nine"), ("q65c", "q65")):
        preservation[arm + "_single_vs_q65"] = (
            singles[arm]["exact"] >= singles[baseline]["exact"]
        )
        preservation[arm + "_clean_vs_q65"] = (
            sum(
                counts[f + "_clean"]["whole"][arm]["exact"]
                - counts[f + "_clean"]["whole"][baseline]["exact"]
                for f in FAMILIES
            )
            >= 0
        )
    for name in ("single", "dual", "authored"):
        tables = counts[name]["source"]
        source[name] = tables["bound"]["exact"] > tables["old"]["exact"]
    tables = counts["authored"]["source"]
    source["matched_stock"] = tables["bound"]["exact"] > tables["stock"]["exact"]
    source["prior"] = tables["bound"]["exact"] >= tables["prior"]["exact"]
    for name in ("guard", "empty"):
        source[name] = counts[name]["source"]["bound"]["false_alarm"] == 0
    source["pre_menu"] = not any(
        counts[k]["source"]["direct"]["false_alarm"] for k in ("guard", "empty")
    )
    source["historical"] = result["guard_regression"]["proposals"] == 0
    for key, expected in (
        ("vector", vector),
        ("preservation", preservation),
        ("source", source),
    ):
        if expected != result[key]:
            raise ValueError("inconsistent gate " + key)


def aggregate(trial=TRIAL):
    """Public checks cannot recreate the withheld vector or text observations."""
    checkpoints()
    root = trial.root
    if trial in (q65_run.CONFIRM, q65_run.FINAL):
        fingerprints(root=root)
    result = load(root / "results.json")
    delivery = load(root / "delivery.json")
    inventory = load(root / "inventory.json")
    size = sum(inventory["counts"].values()) + load(root / "design.json")["spans"]
    menus = load(root / "lists.json")
    seal = load(root / "seal.json")
    if (
        list(trial.arms) != seal["arms"]
        or inventory["counts"] != q65c_panel.SIZES
        or size != menus["observations"]
        or size != menus["codec"]
        or seal["extra"] != delivery["extra"]["rows"]
    ):
        raise ValueError("inventory or seal drift")
    comparisons = verify_paired(result["paired"])
    audit = load(root / "recount.json")
    for name, branches in audit["counts"].items():
        for branch, arms in branches.items():
            for arm, counts in arms.items():
                c = result["counts"][name][branch][arm]
                if any(c.get(k, 0) != v for k, v in counts.items()):
                    raise ValueError("aggregate recount drift")
    for name in FAMILIES:
        tests = result["paired"][name]
        counts = result["counts"][name]["whole"]
        for arm in trial.arms[:-1]:
            if (
                tests[arm]["exact"]["gain"]
                != counts["q65c"]["exact"] - counts[arm]["exact"]
            ):
                raise ValueError("paired total drift")
    transitions(load(root / "mechanism.json"), result)
    check_decisions(result)
    decisions = gates(result, delivery, trial=trial)
    if not comparisons or decisions != load(root / "gates.json"):
        raise ValueError("joint decision drift")
    return {"paired": comparisons, "numerical": False, "gates": decisions}


def run(folder, kit, trial=TRIAL):
    """Regenerate the menu and all selections without using stored choices."""
    checkpoints()
    root = trial.root
    confirmation = trial in (q65_run.CONFIRM, q65_run.FINAL)
    panel = {
        q65_run.CONFIRM: q65c_confirm_panel,
        q65_run.FINAL: q65c_final_panel,
        TRIAL: q65c_panel,
    }[trial]
    fingerprints(kit, root)
    fit = load(kit / "fit.json")
    if sha(Path(__file__).with_name("q65c_reader.py")) != fit["reader"]:
        raise ValueError("reader drift")
    history = panel.ARCHIVES if confirmation else ("old-evidence.json",)
    for file in ("blind.json", *history):
        shutil.copyfile(kit / file, folder / file)
    panel.inventory(folder)
    panel.prepare(folder)
    check(folder, "inventory.json", "design.json", root=root)
    weights = folder / "weights"
    ssm_weights.install(weights, replay=True)
    if (
        sha(weights / "direction.npz") != fit["q56"]
        or sha(weights / "q64b-sign.json") != fit["polarity"]
    ):
        raise ValueError("base field drift")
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
    check(folder, "delivery.json", root=root)
    result = score(folder, trial=trial)
    diagnostics(folder, trial=trial)
    q65c_mechanism.run(folder, trial=trial)
    check(folder, "mechanism.json", root=root)
    if not confirmation:
        q65c_ablation.run(folder, weights)
        check(folder, "ablation.json", root=root)
    save(folder / "gates.json", gates(result, delivery, trial=trial))
    check(
        folder,
        "results.json",
        "recount.json",
        "diagnostics.json",
        "gates.json",
        root=root,
    )
    return {**aggregate(trial), "numerical": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--private", type=Path, help="Extracted private Q65c replay directory"
    )
    parser.add_argument(
        "--fingerprints", action="store_true", help="Verify only the SHA-256 manifest"
    )
    parser.add_argument(
        "--confirmation",
        action="store_true",
        help="Run the fresh joint confirmation with the evidence amendment",
    )
    parser.add_argument(
        "--final", action="store_true", help="Check the fresh calibrated-verb trial"
    )
    args = parser.parse_args()
    if args.confirmation and args.final:
        parser.error("choose one trial")
    selected = q65_run.CONFIRM if args.confirmation else TRIAL
    if args.final:
        selected = q65_run.FINAL
    if args.fingerprints:
        print(json.dumps(fingerprints(args.private, selected.root)))
        raise SystemExit(0)
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp:
        print(
            json.dumps(
                run(Path(tmp), args.private, selected)
                if args.private
                else aggregate(selected)
            )
        )
