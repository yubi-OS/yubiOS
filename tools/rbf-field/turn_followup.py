"""Targeted, independently locked relative-clause follow-up."""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from nexus_field import digest, digest_text, load
from nexus_replay import require
from q55_logic import solve
from q55b_generate import parse
from turn_read import ARMS
from turn_relative_panel import check


def endpoints(hit):
    x = hit.reshape(32, 2, 4)
    out = x.reshape(2, 16, 2, 4).sum((1, 2))
    return {
        "hits": int(hit.sum()),
        "both": int(x.all(1).sum()),
        "blocks": int(x.all((1, 2)).sum()),
        "target": out[:, 1].tolist(),
        "other": int(hit.sum() - out[:, 1].sum()),
        "cells": out.tolist(),
    }


def compare(hit, base, draws):
    dx = hit.astype(int) - base.astype(int)
    changes = dx.reshape(32, 8)
    target = np.arange(len(dx)) % 4 == 1
    sample = changes.sum(1)[draws].sum((1, 2)) / 256
    return {
        "delta": float(dx.mean()),
        "interval": np.quantile(sample, [0.025, 0.975]).tolist(),
        "target_repairs": int(((dx > 0) & target).sum()),
        "target_harms": int(((dx < 0) & target).sum()),
        "other_repairs": int(((dx > 0) & ~target).sum()),
        "other_harms": int(((dx < 0) & ~target).sum()),
        "by_half": changes.reshape(2, 128).sum(1).tolist(),
    }


def evaluate(root):
    rows = load(root / "panel.json")
    check(rows)
    choices = load(root / "selected.json")
    received = load(root / "received.json")
    lock = load(root / "cycle-lock.json")
    routed = load(root / "routes.json")
    ids = [digest_text(r["text"]) for r in rows]
    require(
        set(ids) == set(choices) == set(routed) and len(ids) == len(choices) == 256,
        "panel coverage",
    )
    require(
        {s for v in choices.values() for s in v.values()} == set(received),
        "return coverage",
    )
    for file, seal, key in (
        ("panel", "audit", "sha256"),
        ("lists", "rank", "lists"),
        ("capture", "cycle-lock", "capture"),
        ("head", "cycle-lock", "head"),
        ("rank", "cycle-lock", "rank"),
        ("routes", "cycle-lock", "routes"),
        ("probe-lock", "cycle-lock", "probe-lock"),
        ("selected", "cycle-lock", "selected"),
        ("cycle-lock", "delivery-lock", "cycle"),
        ("received", "delivery-lock", "received"),
    ):
        require(
            digest(root / (file + ".json")) == load(root / (seal + ".json"))[key],
            "drift " + file,
        )
    require(
        len(received) == lock["unique"]
        and all(type(v) is bool for v in routed.values()),
        "return count or route",
    )
    target = np.arange(len(ids)) % 4 == 1
    gate = np.array([routed[k] for k in ids])
    changed = np.array([choices[k]["relative"] != choices[k]["projected"] for k in ids])
    require(not np.any(changed & ~gate), "changed outside gate")
    truth = [r["gold"] for r in rows]
    metrics, counts = {}, {}
    for arm in (*ARMS, "relative"):
        texts = [choices[k][arm] for k in ids]
        frames = [parse(t) for t in texts]
        require(all(frames), "invalid generated caption")
        role = np.array(
            [
                (a["actor"], a["recipient"]) == (b["actor"], b["recipient"])
                for a, b in zip(frames, truth, strict=True)
            ]
        )
        fact = np.array([a == b for a, b in zip(frames, truth, strict=True)])
        counts[arm] = {"role": role, "fact": fact}
        delivery = Counter()
        for i, text in enumerate(texts):
            back = received[text]["text"]
            frame = parse(back)
            delivery.update(
                same_string=text == back,
                same_frame=frames[i] == frame,
                returned_correct=frame == truth[i],
                persisted_wrong=frame == frames[i] and frame != truth[i],
            )
            for bit, name, label in [
                (4, "reverse_unknown", "unknown"),
                (2, "voice_supported", "supported"),
            ]:
                if not i & bit:
                    prediction = solve([frames[i]], frames[i ^ bit])["prediction"]
                    delivery[name] += int(prediction == label)
        metrics[arm] = {
            "role": endpoints(role),
            "fact": endpoints(fact),
            "delivery": dict(delivery),
        }
    draws = np.random.default_rng(271232).integers(16, size=(20000, 2, 16)) + np.array(
        [[0], [16]]
    )
    stats = {
        a: {k: compare(counts["relative"][k], v, draws) for k, v in counts[a].items()}
        for a in ARMS
    }
    return {
        "arms": metrics,
        "relative_vs": stats,
        "four_positive_lower_bounds": all(
            stats[a][k]["interval"][0] > 0
            for a in ("projected", "q56")
            for k in ("role", "fact")
        ),
        "probes_used": endpoints(gate),
        "changes_on_target": int((changed & target).sum()),
        "changes_on_controls": int((changed & ~target).sum()),
    }


def verify_gate(root):
    """Independent distance arithmetic on all source and generated keys."""
    from nexus_blind import mirror
    from nexus_projection import batches
    from turn_read import readout
    from turn_relative import keys

    source = batches(root, load(root / "lists.json")["source"])
    rank = load(root / "rank.json")
    bank = batches(
        root,
        rank["feedback"] | rank["mirrors"] | load(root / "cycle-lock.json")["probes"],
    )
    groups = load(root / "proposals.json")
    decisions = load(root / "selected.json")
    routes = load(root / "routes.json")
    obs, picks, gaps = readout(root)
    ix = {o["key"]: i for i, o in enumerate(obs)}
    available = 0
    rows = {r["text"]: r["gold"] for r in load(root / "panel.json")}
    for t, x in source.items():
        key = digest_text(t)
        options = groups[key]["options"]
        available += rows[t] in [o["frame"] for o in options]
        names = [o["text"] for o in options]
        for a in ARMS:
            require(decisions[key][a] == names[picks[a][ix[key]]], "baseline index")

        def d(s, x=x):
            return np.linalg.norm(x - bank[s]) ** 2 / 2

        probes = keys(options[0]["frame"])
        require(not set(probes).intersection(rows), "identical probe")
        da, db = map(d, probes)
        best = min(map(d, names + mirror(groups[key])[1:]))
        use = (
            min(da, db) + 1e-12 < best
            and abs(da - db) > 1e-12
            and min(map(d, names)) > 0.0005
            and abs(gaps["projected"][ix[key]]) > 1e-12
        )
        chosen = decisions[key]["projected"]
        if use:
            chosen = min(names[:5] + names[6:], key=d) if da < db else names[5]
        require(
            routes[key] == bool(use) and chosen == decisions[key]["relative"],
            "independent relative choice",
        )
    return {
        "checked": len(source),
        "available": available,
        "source_probe_collisions": 0,
    }


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    for name, fn in (("direct", verify_gate), ("results", evaluate)):
        (folder / (name + ".json")).write_text(
            json.dumps(fn(folder), sort_keys=True, indent=2, allow_nan=False) + "\n"
        )
