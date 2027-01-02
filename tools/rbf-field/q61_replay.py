"""Offline Q61 verification from public choices and, optionally, numerical inputs."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import q61_bias
import q61_boundary as detector
import q61_challenge as challenge
import q61_evaluate as evaluation
import q61_events
import q61_geometry as geometry
import q61_modifier as modifier
import q61_modifier_run as followup
import q61_run as run
import q61_scope as scope
import q61_slots
import q61_sources as sources
import torch
from nexus_replay import compare
from q53_data import HERE, load, sha
from q55_freeze import digest
from q55b_generate import Generator, parse
from q56v_acquire import verify
from q57_cache import stream
from q61_panel import ROOT
from refit_profiles import reference


def public(*, avx2=False):
    def check(name, value):
        path = ROOT / (name + ".json")
        if name in ("challenge-results", "scope-fit", "scope"):
            expected = json.loads(reference(path, avx2=avx2))
        else:
            expected = load(path)
        compare(value, expected, name)

    with TemporaryDirectory() as scratch:
        audit = sources.design(Path(scratch))
        frozen = json.loads(reference(ROOT / "audit.json", avx2=avx2))
        for k, v in audit.items():
            compare(v, frozen[k], k)
        for k, h in frozen["code"].items():
            if sha(HERE / (k + ".py")) != h:
                raise ValueError("different source " + k)
    check("results", evaluation.evaluate(ROOT))
    check("transport", evaluation.transport(ROOT))
    check("challenge", challenge.panel())
    check("challenge-results", challenge.report())
    path = HERE / "q61_holdout.json"
    diagnostic = scope.evaluate(load(path))
    diagnostic["holdout"] = sha(path)
    check("scope-fit", diagnostic["fit"])
    check("scope", diagnostic)
    with TemporaryDirectory() as scratch:
        folder = Path(scratch)
        modifier.prepare(folder)
        expected = reference(modifier.ROOT / "audit.json", avx2=avx2)
        if (folder / "audit.json").read_bytes() != expected:
            raise ValueError("different modifier fixture or fit")
    check("modifier/diagnostic", modifier.diagnostics())
    check("modifier/results", followup.evaluate())
    print("Public Q61 replay passed")


def runtime(raw, folder):
    """Reproduce every learned read through the opt-in source decoder."""
    rows, cuts, menus, picks = evaluation.read(folder)
    outputs = evaluation.assemble(rows, cuts, menus, picks)
    model = detector.fit()
    gen = Generator(raw / "weights")
    selector = verify(raw / "weights")
    a, _ = stream(folder, "source")
    b, _ = stream(folder, "feedback")
    cache = run.Frozen(a | b)
    count = 0
    for row in rows:
        text = row["text"]
        out = q61_events.decode_events(text, model, gen, cache, selector)
        if out["verified"]:
            raise ValueError("unverified output required")
        for expected, event in zip(
            outputs[row["id"]]["learned"], out["events"], strict=True
        ):
            start, end = expected["span"]
            actual = evaluation.caption(expected["menu"], expected["index"])
            if (
                event["verified"]
                or event["span"] != [start, end]
                or event["text"] != text[start:end]
                or event["options"] != expected["menu"]
                or event["index"] != expected["index"]
                or event["frame"] != parse(actual)
            ):
                raise ValueError("runtime mismatch " + row["id"])
            count += 1
    return {"reports": len(rows), "attempted": count, "verified": 0}


def check_modifier(raw, folder):
    model = modifier.fit()
    gen = Generator(raw / "weights")
    selector = verify(raw / "weights")
    v, _ = stream(folder, "variant")
    bank, _ = stream(folder, "probe")
    cache = run.Frozen(v | bank)
    cuts = load(folder / "cuts.json")
    picks = load(folder / "selected.json")
    menus = load(folder / "menu.json")
    for r in load(folder / "panel.json"):
        t = r["text"]
        out = q61_events.decode_events(t, model, gen, cache, selector)
        for e, s in zip(out["events"], cuts[r["id"]]["learned"], strict=True):
            k = digest(sources.carrier(t, *s))
            if (
                out["verified"]
                or e["verified"]
                or e["span"] != s
                or e["index"] != picks[k]
                or e["options"] != menus[k]
                or e["frame"] != parse(evaluation.caption(menus[k], picks[k]))
            ):
                raise ValueError("modifier runtime mismatch")


def private(raw, folder):
    for f in (raw / "q61").glob("*.f32"):
        shutil.copyfile(f, folder / f.name)
    sources.prepare(raw, folder)
    run.propose(raw, folder)
    run.select(raw, folder)
    run.receive(raw, folder)
    for name in (
        "audit",
        "panel",
        "cuts",
        "menu",
        "lists",
        "choices",
        "selected",
        "return",
        "received",
    ):
        if sha(folder / (name + ".json")) != sha(ROOT / (name + ".json")):
            raise ValueError("drift " + name)
    v, _ = run.inputs(raw, folder)
    compare(
        geometry.report(load(folder / "panel.json"), v),
        load(ROOT / "geometry.json"),
        "geometry",
    )
    compare(
        q61_bias.report(load(folder / "panel.json"), v, q61_slots.fit(raw)),
        load(ROOT / "bias.json"),
        "bias",
    )
    compare(runtime(raw, folder), load(ROOT / "runtime.json"), "runtime")
    alt = folder / "modifier"
    modifier.prepare(alt)
    for f in (raw / "modifier").glob("*.f32"):
        shutil.copyfile(f, alt / f.name)
    followup.propose(raw, alt)
    followup.select(raw, alt)
    for name in ("audit", "panel", "cuts", "menu", "lists", "choices", "selected"):
        f = name + ".json"
        if sha(alt / f) != sha(modifier.ROOT / f):
            raise ValueError("modifier drift " + name)
    check_modifier(raw, alt)
    print("Private Q61 replay passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--avx2", action="store_true", help="Use public Haswell receipts")
    mode.add_argument("--private", type=Path, help="extracted Q61 numerical archive")
    args = parser.parse_args()
    torch.set_num_threads(1)
    public(avx2=args.avx2)
    if args.private:
        with TemporaryDirectory() as directory:
            private(args.private.resolve(), Path(directory))
