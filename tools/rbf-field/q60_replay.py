"""Offline Q60 replay. Never overwrite a published selection or result."""

import argparse
import shutil
import tempfile
from pathlib import Path

import q60_acquire
import q60_adapt
import q60_context
import q60_crop
import q60_dual
import q60_geometry
import q60_judge
import q60_matched
import q60_mix
import q60_run
import q60_score
import q60_selector
import q60_verify
import q60d_evaluate
import torch
from nexus_replay import compare, require
from q53_data import load, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import parse
from q57_cache import stream
from q59_results import dump
from q60_head import PANELS
from q60_panel import ROOT

SOURCES = ("first", "second", "challenge", "matched")


def public():
    """Recompute the primary scorecards, proof tests and sentence contrasts."""
    for b in (ROOT, ROOT / "replica"):
        for key, fun in (
            ("results", q60_score.evaluate),
            ("verification", q60_verify.evaluate),
        ):
            compare(fun(b), load(b / (key + ".json")), key)
        crop = load(b / "crop.json")
        compare(
            q60_crop.score(b, crop["indices"], crop["baseline_indices"]),
            crop["fixed"],
            "sentence contrast",
        )
        obj = load(b / "matched.json")
        require(obj["adapt_sha256"] == sha(b / "adapt.json"), "changed adaptation")
        require(obj["menu_sha256"] == sha(b / "menu.json"), "changed matched menu")
        for k, v in q60_matched.score(b, obj["indices"]).items():
            compare(v, obj[k], "matched " + k)
        mixed = load(b / "mix.json")
        require(mixed["matched_sha256"] == sha(b / "matched.json"), "changed controls")
        for k, v in q60_mix.score(b, mixed["indices"]).items():
            compare(v, mixed[k], "mixed " + k)
        judgments(b)
        for key, fun in (
            ("background", q60_context.inventory),
            ("crop", q60_crop.inventory),
        ):
            compare(fun(b)[2], load(b / (key + "-lock.json")), key)
    for key, fun in (
        ("example-receipt", q60d_evaluate.example),
        ("results", q60d_evaluate.report),
    ):
        compare(fun(), load(ROOT / "discovery" / (key + ".json")), key)
    print(
        "Public scorecards, source judgments, sentence contrasts and discovery passed"
    )


def judgments(b):
    """Check counts inferable from the delivered frames and premise checks."""
    table = load(b / "judge.json")
    proof = load(b / "verification.json")
    require(table["pairs"] == proof["pairs"], "pair count")
    for name in ("q56", "joint60"):
        row = table["readers"][name]
        sealed = proof["readers"][name]["selected"]
        require(row["contradicted"] == sealed["raw_contradictions"], "raw judgments")
        require(
            row["source_checked"] == sealed["verified_contradictions"], "source checks"
        )
        require(
            sum(row.get(k, 0) for k in ("supported", "contradicted", "unknown"))
            == table["pairs"],
            "judgment coverage",
        )
    return table


def sources(folder, public_dir):
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(public_dir / "panel.json", folder / "panel.json")
    texts = [r["text"] for r in load(folder / "panel.json")]
    batches(folder, "source", sorted(texts, key=digest))


def restore(raw, scratch):
    """Reference data, model parameters and CLS arrays stay outside git."""
    refs = []
    for key, name in zip(SOURCES, PANELS, strict=True):
        folder = scratch / key
        sources(folder, ROOT.parent / name)
        shutil.copyfile(ROOT.parent / name / "lists.json", folder / "lists.json")
        for f in (raw / key).glob("source*.f32"):
            shutil.copyfile(f, folder / f.name)
        refs.append(folder)
    return refs


def differences(original, current):
    require(original.keys() == current.keys(), "changed report keys")
    names = set(q60_run.ARMS)
    for group in (original, current):
        require(all(row.keys() == names for row in group.values()), "changed arms")
    result = {}
    for arm in q60_run.ARMS:
        changes = [k for k in original if original[k][arm] != current[k][arm]]
        result[arm] = {
            "changed_captions": changes,
            "changed_frames": [
                k for k in changes if parse(original[k][arm]) != parse(current[k][arm])
            ],
        }
    return result


def receipts(b, folder):
    """Separate repeated encoder calls from the original decision lock."""
    prior, now = [], []
    for root, dest in ((b, prior), (folder, now)):
        for name, key in (
            ("lists", "source"),
            ("return-lock", "batches"),
            ("delivery-lock", "batches"),
        ):
            dest.append(load(root / (name + ".json"))[key])
    prior.append(load(b / "context.json")["batches"])
    now.append(stream(folder, "background")[1])
    old, raw = ({k: v for d in group for k, v in d.items()} for group in (prior, now))
    require(old.keys() == raw.keys(), "batch inventory drift")
    require(all(old[k][0] == raw[k][0] for k in raw), "batch texts changed")
    return {
        "batches": raw,
        "changed_vector_batches": sorted(k for k in raw if old[k] != raw[k]),
        "original_lock": sha(b / "return-lock.json"),
        "replay_lock": sha(folder / "return-lock.json"),
        "choices": differences(
            load(b / "selected.json"), load(folder / "selected.json")
        ),
        "return_identical": sha(b / "received.json") == sha(folder / "received.json"),
        "original_decisions": sha(b / "selected.json"),
        "replay_decisions": sha(folder / "selected.json"),
    }


def prepare(refs, weights, b, folder):
    sources(folder, b)
    shutil.copyfile(b / "audit.json", folder / "audit.json")
    q60_context.prepare(folder)
    q60_crop.prepare(folder)
    compare(q60_selector.train(refs, weights, folder), load(ROOT / "model.json"), "fit")
    q60_acquire.freeze(weights, folder)
    require(sha(folder / "menu.json") == sha(b / "menu.json"), "changed candidate text")
    q60_run.choose(weights, refs, folder)
    q60_run.finish(weights, folder)


def diagnostics(refs, weights, b, folder):
    receipt = receipts(b, folder)
    yield "recollection", receipt
    yield "judge", q60_judge.report(folder, weights)
    yield "geometry", q60_geometry.report(refs, weights, folder)
    yield (
        "crop",
        q60_crop.report(
            folder,
            weights,
            reacquired=any(
                k.startswith(("source", "expand", "feedback"))
                for k in receipt["changed_vector_batches"]
            ),
        ),
    )
    adapt = q60_adapt.report(refs, weights, folder)
    dump(folder, "adapt", adapt)
    yield "adapt", adapt
    matched = q60_matched.report(refs, weights, folder)
    dump(folder, "matched", matched)
    yield "matched", matched
    yield "mix", q60_mix.report(refs, weights, folder)


def private(raw, scratch):
    refs = restore(raw, scratch)
    weights = raw / "weights"
    for tag, b in (("primary", ROOT), ("replica", ROOT / "replica")):
        folder = scratch / tag
        folder.mkdir()
        for f in (raw / tag).glob("*.f32"):
            shutil.copyfile(f, folder / f.name)
        prepare(refs, weights, b, folder)
        for key, obj in diagnostics(refs, weights, b, folder):
            compare(obj, load(b / (key + ".json")), tag + "/" + key)
        q60_dual.audit(refs, weights, folder)
        print(tag, "repeated encoder inputs and follow-up verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    public()
    if args.private:
        with tempfile.TemporaryDirectory() as tmp:
            private(args.private, Path(tmp))
