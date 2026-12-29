"""Replay the separate commitment panel on source spans with identical feedback."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import q65c_commitment
import q65c_scope_run as trial
import ssm
import ssm_codec
import ssm_weights
import torch
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import Generator, parse
from q57_cache import stream
from q61_run import Frozen
from q61_sources import carrier
from q64_reader import Router
from q64_replay import restore
from q64b_panel import accepted
from q65_delivery import orient
from q65_events import decode

ROOT = trial.ROOT


def metrics(pairs):
    return {
        "exact": sum(g == p for g, p in pairs),
        "unsupported": sum(p.count(None) for _, p in pairs),
        "false": sum(not g and any(p) for g, p in pairs),
        "emitted": sum(sum(bool(f) for f in p) for _, p in pairs),
    }


def evaluate(folder, weights):
    lock = load(ROOT / "scope-lock.json")
    if (
        sha(folder / "second.json") != lock["challenge"]
        or sha(Path(q65c_commitment.__file__)) != lock["reader"]
        or sha(ROOT / "COMMITMENT.md") != lock["trial"]
    ):
        raise ValueError("commitment protocol changed")
    vectors, receipts = stream(folder, "span")
    keys, key_hash = stream(folder, "keys")
    if set(vectors) & set(keys):
        raise ValueError("duplicate inputs")
    cache = Frozen(vectors | keys)
    generator = Generator(weights)
    router = Router(weights)
    model = q65c_commitment.fit()
    menus = load(folder / "menu.json")
    tables = {}
    for t, x in vectors.items():
        recovered, z = ssm_codec.unpack(ssm_codec.pack(t, x))
        if recovered != t or z.tobytes() != x.tobytes():
            raise ValueError("changed span")
        m = menus[digest(t)]
        if not m:
            tables[t] = ([], None, None)
            continue
        if len(m) != 29 or trial.menu(generator, z) != m[:9]:
            raise ValueError("changed menu")
        opts = [{"text": s, "frame": parse(s)} for s in m]
        bank = np.stack([cache.bank[s] for s in m])
        frames = [
            ssm._pick(z, {"route": "event", "options": opts[:n]}, bank[:n], reader)[
                "frame"
            ]
            for n, reader in ((9, router.original), (29, router))
        ]
        tables[t] = ([o["frame"] for o in opts], *frames)
    cuts = load(folder / "cuts.json")
    rows = load(folder / "panel.json")
    outcomes = []
    for r in rows:
        t = r["text"]
        c = cuts[digest(t)]
        result = decode(t, model, generator, cache, commitment=True)
        if (
            result["scope"] != c["after"]
            or result["verified"]
            or result["evidence"]["verified"]
        ):
            raise ValueError("trace or verification drift")
        if len(result["events"]) == 2 and result["evidence"]["partitions"] != [
            "00",
            "01",
        ]:
            raise ValueError("excluded a possible partition")
        pred = {"old": [tables[carrier(t, a, b)][2] for a, b in c["old"]], "stock": []}
        for variant in ("prior", "before", "after"):
            selected = []
            direct = []
            for m in accepted(c[variant]):
                opts, stock, _ = tables[carrier(t, *m["span"])]
                f = m["frame"]
                direct.append(f)
                selected.append(f if f in opts else None)
                if variant == "after":
                    pred["stock"].append(stock)
            pred[variant] = selected
            pred[variant + "_direct"] = direct
        actual = [
            e["selection"]["frame"] if e["selection"] else None
            for e in result["events"]
        ]
        if pred["after"] != actual:
            raise ValueError("changed membership")
        pred["received"] = [
            orient(f, e["readback"]["actor"]) if f else None
            for f, e in zip(actual, result["events"], strict=True)
        ]
        outcomes.append(pred)
    save(folder / "outputs.json", outcomes)
    groups = {}
    for key in ("single", "dual", "empty", "authored", "withheld", "confirmed"):
        pairs = [
            (r["facts"], p)
            for r, p in zip(rows, outcomes, strict=True)
            if r["type"] == key
            or (key == "authored" and r["type"] in ("single", "dual", "empty"))
        ]
        groups[key] = {
            "n": len(pairs),
            "repairs": sum(p["before"] != g == p["after"] for g, p in pairs),
            "losses": sum(p["before"] == g != p["after"] for g, p in pairs),
            **{name: metrics([(g, p[name]) for g, p in pairs]) for name in outcomes[0]},
        }
    if [v["n"] for v in groups.values()] != [96, 16, 48, 160, 128, 128]:
        raise ValueError("incomplete groups")
    authored = groups["authored"]
    gates = {
        key: groups[key]["after"]["exact"] > groups[key]["old"]["exact"]
        for key in ("single", "dual", "authored")
    }
    gates["stock"] = authored["after"]["exact"] > authored["stock"]["exact"]
    gates["prior"] = authored["after"]["exact"] >= authored["prior"]["exact"]
    for key in ("empty", "withheld"):
        gates[key] = all(
            groups[key][m]["false"] == 0 for m in ("after_direct", "after")
        )
    gates["matched"] = groups["confirmed"]["after_direct"]["exact"] == 128
    report = {
        "groups": groups,
        "gates": gates,
        "passed": all(gates.values()),
        "spans": len(vectors),
        "feedback": len(keys),
        "fingerprints": {
            name: sha(folder / (name + ".json"))
            for name in ("panel", "cuts", "menu", "outputs")
        },
        "vectors": digest(json.dumps([receipts, key_hash], sort_keys=True)),
    }
    save(folder / "scope-results.json", report)
    return report


def replay(folder, kit, prior):
    import q65c_regression
    from q65c_replay import fingerprints

    fingerprints(prior)
    weights = folder / "weights"
    ssm_weights.install(weights, replay=True)
    shutil.copyfile(kit / "second.json", folder / "second.json")
    trial.prepare(folder, prior)
    restore(folder, kit, "span")
    trial.propose(folder, weights)
    restore(folder, kit, "keys")
    report = evaluate(folder, weights)
    if report != load(ROOT / "scope-results.json") or q65c_regression.regression(
        prior
    ) != load(ROOT / "scope-regression.json"):
        raise ValueError("scope replay drift")
    return {"reproduced": True, "new_source": report["gates"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", required=True, type=Path)
    parser.add_argument("--followup", required=True, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp:
        print(json.dumps(replay(Path(tmp), args.followup, args.private)))
