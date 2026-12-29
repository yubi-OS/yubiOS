"""Replay Q65b from public decisions or a private archive of raw CLS batches."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import q65_reader
import q65_run
import q65b_panel
import q65b_reader
import ssm_weights
import torch
from q53_data import load, save, sha
from q55_freeze import digest
from q64_replay import restore
from q64b_panel import accepted
from q65_delivery import deliver
from q65_diagnostics import diagnostics
from q65_replay import gates
from q65_score import groups, score

TRIAL = q65_run.Q65B
ROOT = TRIAL.root


def check(folder, *names):
    for name in names:
        if sha(folder / name) != sha(ROOT / name):
            raise ValueError("Q65b replay drift in " + name)


def prepare(folder, history=None):
    """Verify both checkpoints and rebuild the panel, cuts and input order."""
    base = q65_run.DEFAULT.root
    fit = load(ROOT / "fit.json")
    prior = load(base / "fit.json")
    if (
        sha(base / "q65.npz") != prior["model"]
        or sha(Path(q65_reader.__file__)) != prior["reader"]
        or fit["base"] != prior["model"]
        or sha(ROOT / "q65b.npz") != fit["model"]
        or sha(Path(q65b_reader.__file__)) != fit["reader"]
    ):
        raise ValueError("Q65b base or specialist changed")
    shutil.copyfile(base / "q65.npz", folder / "q65.npz")
    if history is not None:
        q65b_reader.train(history, folder)
        check(folder, "q65b.npz", "fit.json")
    else:
        shutil.copyfile(ROOT / "q65b.npz", folder / "q65b.npz")
    q65b_panel.inventory(folder)
    q65b_panel.prepare(folder)
    check(folder, "inventory.json", "panel.json", "design.json")


def public_feedback(folder):
    """Check aggregate gains and recompute the literal scope from public inputs."""
    import q65b_feedback

    aggregate = q65b_feedback.read("results")
    paired = q65b_feedback.read("audit")
    if aggregate["picks"] != sha(ROOT / "feedback-picks.json"):
        raise ValueError("changed diagnostic choices")
    cuts = load(folder / "cuts.json")
    for name, rs in groups(load(folder / "panel.json"), trial=TRIAL):
        report = aggregate["counts"][name]
        direct = sum(
            [m["frame"] for m in accepted(cuts[digest(r["text"])]["trace"])]
            == r["facts"]
            for r in rs
        )
        if report["source"]["direct"] != direct or report["source"]["n"] != len(rs):
            raise ValueError("source mismatch")
        if name not in paired:
            continue
        for tag, pairs in paired[name].items():
            c = report[tag]
            for pair, stats in pairs.items():
                a, b = pair.split("_vs_")
                if (
                    c.get("n", 0) != stats["n"]
                    or c.get(a, 0) - c.get(b, 0) != stats["gain"]
                    or stats["repairs"] - stats["losses"] != stats["gain"]
                ):
                    raise ValueError("aggregate comparison drift")


def supplemental(folder, kit):
    """Never turn partial feedback into a complete promotion decision."""
    import q65b_audit
    import q65b_cache_delivery
    import q65b_charts
    import q65b_feedback
    import q65b_scope_check

    if kit is not None:
        for name in (
            "feedback-captions.json",
            "auxiliary.json",
            "auxiliary.f32",
            "charts.json",
            "charts.f32",
        ):
            shutil.copyfile(kit / name, folder / name)
        weights = folder / "weights"
        ssm_weights.install(weights, replay=True)
        for stem in q65b_feedback.read("lists")["source"]:
            shutil.copyfile(kit / "vectors" / (stem + ".f32"), folder / (stem + ".f32"))
        cache = kit / "historical.f32"
        q65b_feedback.choose(folder, weights, cache)
        check(folder, "feedback-picks.json")
        q65b_feedback.report(folder)
        q65b_audit.hits(folder)
        check(folder, "feedback-results.json")
        q65b_cache_delivery.run(folder, weights, cache)
        q65b_charts.run(folder)
        check(folder, "charts-check.json")
        q65b_scope_check.run(folder, kit / "evidence.json")
        check(folder, "feedback-delivery.json", "scope-check.json")
        q65b_audit.audit(folder)
        check(folder, "feedback-audit.json")
    public_feedback(folder)
    return {
        "supplemental_recount": True,
        "numerical": kit is not None,
        "full_trial": False,
        "promotion": False,
    }


def verify_paired(tree):
    """Recreate every interval and sign-flip tail from 16 dyad totals."""
    from ssm_arch_reader import paired_test

    if "registry_counts" in tree:
        if len(tree["registry_counts"]) != 16:
            raise ValueError("missing dyad")
        recomputed = paired_test(tree["registry_counts"])
        if (
            any(tree[k] != v for k, v in recomputed.items())
            or tree["gain"] != tree["repairs"] - tree["losses"]
        ):
            raise ValueError("paired inference drift")
        return 1
    return sum(verify_paired(v) for v in tree.values())


def run(folder, kit=None, history=None):
    prepare(folder, history)
    if not (ROOT / "seal.json").exists():
        return dict(supplemental(folder, kit), refit=history is not None)
    public_feedback(folder)
    weights = folder / "weights"
    if kit is not None:
        ssm_weights.install(weights, replay=True)
        # Keep the historical comparison kit byte-identical. Q65b loads the
        # separately verified specialist from the repository.
        for tag in ("source", "span"):
            restore(folder, kit, tag)
        q65_run.propose(folder, weights, trial=TRIAL)
        check(folder, "lists.json")
        restore(folder, kit, "keys")
        q65_run.choose(folder, weights, trial=TRIAL)
        q65_run.frozen(folder, "choices", trial=TRIAL)
        restore(folder, kit, "extra")
        delivery = deliver(folder, weights, trial=TRIAL)

        import q65b_mechanism

        q65b_mechanism.run(folder)
        check(folder, "mechanism.json")
    else:
        result = load(ROOT / "results.json")
        recorded = load(ROOT / "gates.json")
        for name, rs in groups(load(folder / "panel.json"), trial=TRIAL):
            counts = result["counts"][name]
            if any(
                c["n"] != len(rs) for branch in counts.values() for c in branch.values()
            ):
                raise ValueError("group denominator mismatch")
            if (
                counts["source"]["direct"]["exact"]
                != load(ROOT / "feedback-results.json")["counts"][name]["source"][
                    "direct"
                ]
            ):
                raise ValueError("direct scope changed")
        comparisons = verify_paired(result["paired"])
        if not comparisons:
            raise ValueError("no paired comparisons")
        for family, tests in result["paired"].items():
            for a in ("stock", "refit", "q56"):
                z = tests[a]["exact"]
                if (
                    z["gain"] != z["repairs"] - z["losses"]
                    or z["gain"]
                    != result["counts"][family]["whole"]["q65b"]["exact"]
                    - result["counts"][family]["whole"][a]["exact"]
                ):
                    raise ValueError("paired total mismatch")
        # The public decision records only the outcome of the live return test.
        # Recompute that test from the numerical inputs in the private branch.
        decisions = {
            key: bool(result[key]) and all(result[key].values())
            for key in ("vector", "preservation", "source")
        }
        decisions["delivery"] = recorded["delivery"]
        decisions["joint"] = all(decisions.values())
        if decisions != recorded:
            raise ValueError("gate drift")
        return {
            "aggregate_checks": True,
            "live_delivery_recomputed": False,
            "paired_comparisons": comparisons,
            "numerical": False,
            "refit": history is not None,
            "gates": decisions,
        }
    choices = load(folder / "choices.json")
    if (
        choices["fit"] != sha(ROOT / "fit.json")
        or choices["model"] != sha(folder / "q65.npz")
        or choices["code"] != sha(Path(q65b_reader.__file__))
    ):
        raise ValueError("Q65b choices refer to a different model")
    result = score(folder, trial=TRIAL)
    diagnostics(folder, trial=TRIAL)
    decisions = gates(result, delivery, trial=TRIAL)
    save(folder / "gates.json", decisions)
    check(folder, "results.json", "recount.json", "diagnostics.json", "gates.json")
    return {
        "reproduced": True,
        "live_delivery_recomputed": True,
        "numerical": kit is not None,
        "refit": history is not None,
        "gates": decisions,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, help="Extracted Q65b CLS archive")
    parser.add_argument(
        "--supplemental",
        action="store_true",
        help="Replay the separate cache and no-feedback controls",
    )
    parser.add_argument(
        "--history",
        type=Path,
        help="Refit the specialist using package62, package63, package64 and package64b",
    )
    args = parser.parse_args()
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp:
        if args.supplemental:
            prepare(Path(tmp), args.history)
            print(json.dumps(supplemental(Path(tmp), args.private)))
        else:
            print(json.dumps(run(Path(tmp), args.private, args.history)))
