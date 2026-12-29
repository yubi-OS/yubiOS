"""Check Q65c aggregates or regenerate every decision from the private inputs."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import q65_run
import q65c_ablation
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


def check(folder, *names):
    for name in names:
        if sha(folder / name) != sha(ROOT / name):
            raise ValueError("Q65c replay drift in " + name)


def fingerprints(kit=None):
    """Corroborate local code and weights, then private inputs if supplied."""
    manifest = load(ROOT / "fingerprints.json")
    if manifest["algorithm"] != "SHA-256":
        raise ValueError("unknown fingerprint format")
    here = Path(__file__).resolve().parents[2]
    for key, base in (("repository", here), ("inputs", kit)):
        if base is None:
            continue
        for name, expected in manifest[key].items():
            if sha(base / name) != expected:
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


def aggregate():
    """Public checks cannot recreate the withheld vector or text observations."""
    checkpoints()
    result = load(ROOT / "results.json")
    delivery = load(ROOT / "delivery.json")
    inventory = load(ROOT / "inventory.json")
    size = sum(inventory["counts"].values()) + load(ROOT / "design.json")["spans"]
    menus = load(ROOT / "lists.json")
    seal = load(ROOT / "seal.json")
    if (
        list(TRIAL.arms) != seal["arms"]
        or inventory["counts"] != q65c_panel.SIZES
        or size != menus["observations"]
        or size != menus["codec"]
        or seal["extra"] != delivery["extra"]["rows"]
    ):
        raise ValueError("inventory or seal drift")
    comparisons = verify_paired(result["paired"])
    audit = load(ROOT / "recount.json")
    for name, branches in audit["counts"].items():
        for branch, arms in branches.items():
            for arm, counts in arms.items():
                c = result["counts"][name][branch][arm]
                if any(c.get(k, 0) != v for k, v in counts.items()):
                    raise ValueError("aggregate recount drift")
    for name in FAMILIES:
        tests = result["paired"][name]
        counts = result["counts"][name]["whole"]
        for arm in TRIAL.arms[:-1]:
            if (
                tests[arm]["exact"]["gain"]
                != counts["q65c"]["exact"] - counts[arm]["exact"]
            ):
                raise ValueError("paired total drift")
    transitions(load(ROOT / "mechanism.json"), result)
    check_decisions(result)
    decisions = gates(result, delivery, trial=TRIAL)
    if not comparisons or decisions != load(ROOT / "gates.json"):
        raise ValueError("joint decision drift")
    return {"paired": comparisons, "numerical": False, "gates": decisions}


def run(folder, kit):
    """Regenerate the menu and all selections without using stored choices."""
    checkpoints()
    fingerprints(kit)
    fit = load(kit / "fit.json")
    if sha(Path(__file__).with_name("q65c_reader.py")) != fit["reader"]:
        raise ValueError("reader drift")
    for file in ("blind.json", "old-evidence.json"):
        shutil.copyfile(kit / file, folder / file)
    q65c_panel.inventory(folder)
    q65c_panel.prepare(folder)
    check(folder, "inventory.json", "design.json")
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
    q65_run.propose(folder, weights, trial=TRIAL)
    (folder / "frozen").mkdir()
    shutil.copyfile(kit / "lists.json", folder / "frozen/lists.json")
    q65_run.frozen(folder, "lists", trial=TRIAL)
    restore(folder, kit, "keys")
    q65_run.choose(folder, weights, trial=TRIAL)
    q65_run.frozen(folder, "choices", trial=TRIAL)
    restore(folder, kit, "extra")
    delivery = deliver(folder, weights, trial=TRIAL)
    check(folder, "delivery.json")
    result = score(folder, trial=TRIAL)
    diagnostics(folder, trial=TRIAL)
    q65c_mechanism.run(folder)
    q65c_ablation.run(folder, weights)
    save(folder / "gates.json", gates(result, delivery, trial=TRIAL))
    check(
        folder,
        "results.json",
        "recount.json",
        "diagnostics.json",
        "mechanism.json",
        "ablation.json",
        "gates.json",
    )
    return {**aggregate(), "numerical": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--private", type=Path, help="Extracted private Q65c replay directory"
    )
    parser.add_argument(
        "--fingerprints", action="store_true", help="Verify only the SHA-256 manifest"
    )
    args = parser.parse_args()
    if args.fingerprints:
        print(json.dumps(fingerprints(args.private)))
        raise SystemExit(0)
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp), args.private) if args.private else aggregate()))
