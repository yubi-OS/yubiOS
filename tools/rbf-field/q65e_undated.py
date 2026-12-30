"""Rebuild the day-removal sensitivity study in a disposable checkout."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import q65_run
import q65d_confirm_panel as design
import q65d_evidence_test as evidence
import q65d_replay
import q65e_check
import q65e_panel
import q65e_source
import ssm_weights
import torch
from q53_data import load, save, sha
from q64_replay import restore
from q65_delivery import deliver
from q65_score import score
from q65c_mechanism import run as changes
from q65d_precision import panel

TRIAL = q65_run.Q65E
ROOT = TRIAL.root


def undated(folder):
    records = q65e_panel.rows(folder)
    edits = []
    for r in records:
        if r["type"] not in ("request", "agenda"):
            continue
        old = r["text"]
        r["text"] = old.replace(" on Monday afternoon.", ".").replace(
            " on Saturday.", "."
        )
        if old != r["text"]:
            edits.append(r)
    if len(edits) != 384 or sum(r["facts"][0]["negative"] for r in edits) != 192:
        raise ValueError("wrong number of day phrases")
    return records


def summary(folder):
    checks = q65e_check.check(folder)
    r = load(folder / "results.json")
    d = load(folder / "delivery.json")
    data = {
        "audit": checks,
        "precision": panel(r["paired"]),
        "menus": load(folder / "lists.json")["observations"],
        "removed": 384,
        "competitive": {},
        "clean": {},
        "authored": {},
        "source": {},
        "evidence": load(folder / "warrants-results.json")["checks"],
    }
    for f in (
        "request",
        "agenda",
        "single",
        "authored",
        "dual",
        "two",
        "guard",
        "empty",
    ):
        data["source"][f] = r["counts"][f]["source"]["bound"]
    for arm in (
        "stock",
        "q56",
        "refit",
        "q65_nine",
        "q65",
        "q65d_nine",
        "q65d",
        "nine",
        "q65e",
    ):
        data["authored"][arm] = r["counts"]["single"]["whole"][arm]["exact"]
        for f in ("request", "agenda"):
            v = r["counts"][f]["whole"][arm]
            cell = {k: v[k] for k in ("n", "exact", "direction", "negative", "verb")}
            if arm in d["vector"][f]:
                cell["passive"] = d["vector"][f][arm]["g5_exact"]
            data["competitive"].setdefault(f, {})[arm] = cell
            data["clean"].setdefault(f, {})[arm] = r["counts"][f + "_clean"]["whole"][
                arm
            ]["exact"]
    return data


def _rebuild(work, primary, supplement):
    # The helpers use trial-relative public files. Create new receipts only in scratch.
    if (
        ROOT != work / "papers/data/rbf-field/q65e"
        or not (work / "scratch-only").exists()
    ):
        raise RuntimeError("refusing to replace the registered trial")
    folder = work / "run"
    folder.mkdir()
    for name in ("blind.json", *q65e_panel.ARCHIVES):
        shutil.copyfile(primary / name, folder / name)
    design.inventory(
        folder,
        make_rows=undated,
        history_fn=q65e_panel.history,
        archives=q65e_panel.ARCHIVES,
        seed=q65e_panel.SEED,
    )
    design.prepare(folder, make_rows=undated, source=q65e_source)
    for n in ("inventory", "design"):
        shutil.copyfile(folder / (n + ".json"), ROOT / (n + ".json"))
    save(
        folder / "private-receipts.json",
        {"inputs": {"design.json": sha(folder / "design.json")}},
    )
    weights = work / "weights"
    ssm_weights.install(weights, replay=True)
    shutil.copyfile(q65_run.DEFAULT.root / "q65.npz", folder / "q65.npz")
    for tag in ("source", "span"):
        restore(folder, supplement, tag)
    q65_run.propose(folder, weights, trial=TRIAL)
    (folder / "frozen").mkdir()
    shutil.copyfile(folder / "lists.json", folder / "frozen/lists.json")
    meta = load(folder / "lists.json")
    save(ROOT / "lists.json", {k: meta[k] for k in load(ROOT / "lists.json")})
    restore(folder, supplement, "keys")
    q65_run.choose(folder, weights, trial=TRIAL)
    for base in (ROOT, folder):
        shutil.copyfile(ROOT / "undated-seal.json", base / "seal.json")
    q65_run.frozen(folder, "choices", trial=TRIAL)
    restore(folder, supplement, "extra")
    d = deliver(folder, weights, trial=TRIAL)
    r = score(folder, trial=TRIAL)
    changes(folder, trial=TRIAL)
    evidence.prepare(folder, confirmation="q65e")
    restore(folder, primary, "wspan")
    evidence.feedback(folder, weights, confirmation="q65e")
    restore(folder, primary, "wreturn")
    e = evidence.run(folder, weights, confirmation="q65e")
    if e != load(ROOT / "warrants-results.json"):
        raise ValueError("unmodified triplet drift")
    save(folder / "gates.json", q65d_replay.gates(r, d, e, TRIAL))
    save(work / "outcome.json", summary(folder))


def run(primary, supplement):
    q65d_replay.checkpoints(primary, TRIAL)
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        (work / "scratch-only").touch()
        code = work / "tools/rbf-field"
        shutil.copytree(
            Path(__file__).resolve().parent,
            code,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        shutil.copytree(ROOT.parent, work / "papers/data/rbf-field")
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(code / Path(__file__).name),
                str(primary.resolve()),
                str(supplement.resolve()),
                "--scratch",
                str(work),
            ],
            check=True,
            cwd=work,
        )
        data = load(work / "outcome.json")
        if data != load(ROOT / "undated.json"):
            raise ValueError("day-removal outcome drift")
        print(json.dumps({**data["audit"], "numerical": True}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("supplement", type=Path)
    parser.add_argument("--scratch", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    torch.set_num_threads(1)
    if args.scratch:
        _rebuild(args.scratch, args.primary, args.supplement)
    else:
        run(args.primary, args.supplement)
