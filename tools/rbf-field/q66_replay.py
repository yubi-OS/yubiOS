"""Offline reproduction with public data. No external model or raw vectors."""

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from q53_data import load, save, sha
from q55b_generate import parse
from q66_evaluate import ROOT, predict, records, score
from q66_expand import VERBS, evaluate
from q66_followup import run
from q66_interference import audit as paired
from q66_interference import controls
from q66_paraphrase import views
from q66_switch_audit import audit


def check_expansion():
    hashes = {
        name: value
        for value, name in (
            line.split() for line in (ROOT / "inputs.sha256").read_text().splitlines()
        )
    }
    expanded = load(ROOT / "expanded.json")
    para = load(ROOT / "paraphrase-results.json")
    edits = load(ROOT / "interference.json")
    for item in (
        expanded["files"],
        para["new_inputs"],
        load(ROOT / "transport.json")["sha256"],
        load(ROOT / "receipts.json")["files"],
    ):
        for name, expected in item.items():
            if name in hashes and hashes[name] != expected:
                raise ValueError("numerical manifest drift " + name)
            if (ROOT / name).exists() and sha(ROOT / name) != expected:
                raise ValueError("replay input drift " + name)
    if (
        expanded["verbs"] != list(VERBS)
        or sha(Path(__file__).with_name("q66_expand.py")) != expanded["reader"]
    ):
        raise ValueError("changed verb diagnostic")
    frames = [
        parse(m[p["indices"]["q65e_29"]]) if m else None
        for m, p in zip(
            load(ROOT / "menu.json"), load(ROOT / "picks.json"), strict=True
        )
    ]
    if (
        evaluate(frames, expanded["indices"], load(ROOT / "gold.json"))
        != expanded["groups"]
    ):
        raise ValueError("expansion totals drift")
    for report, build, key, stem in [
        (para, views, "groups", "paraphrase"),
        (edits, controls, "counts", "edits"),
    ]:
        text, labels = zip(*build(ROOT))
        with TemporaryDirectory() as temp:
            stream = Path(temp) / "text.json"
            save(stream, list(text))
            if sha(stream) != hashes[stem + ".json"]:
                raise ValueError("intervention wording drift")
        if evaluate(report["frames"], report["choices"], labels) != report[key]:
            raise ValueError("wording counts drift")
    if (
        edits["prior"] != sha(ROOT / "paraphrase-results.json")
        or paired(
            ROOT,
            edits["frames"],
            edits["choices"],
            [label for _, label in controls(ROOT)],
        )
        != edits["paired"]
    ):
        raise ValueError("paired intervention drift")


def replay():
    check_expansion()
    for line in (ROOT / "design.sha256").read_text().splitlines():
        expected, name = line.split()
        if sha(ROOT / name) != expected:
            raise ValueError("design drift " + name)
    for f, h in load(ROOT / "receipts.json")["code"].items():
        if sha(Path(__file__).with_name(f)) != h:
            raise ValueError("vector code drift " + f)
    if load(ROOT / "switch-audit.json") != audit(ROOT):
        raise ValueError("independent vector audit disagrees")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        save(work / "records.json", [r["text"] for r in records()])
        shutil.copyfile(ROOT / "overlap.json", work / "overlap.json")
        predict(work)
        gates = score(work)
        run(work)
        for output in (
            "readback",
            "source-picks",
            "source-results",
            "followup",
            "followup-picks",
        ):
            name = output + ".json"
            if load(work / name) != load(ROOT / name):
                raise ValueError("public replay drift " + name)
    return gates


if __name__ == "__main__":
    print("Replayed source decisions and audited sealed choices", replay())
