"""S0–S15 diagnostic and measured return paths for Q64. No training here."""

from collections import Counter, defaultdict
from functools import cache

import numpy as np
import ssm
import ssm_cross_route as route
from q53_data import load, save
from q55_freeze import digest
from q55b_generate import Generator, parse
from q57_cache import stream
from q61_run import Frozen
from q63_predicate import AllVerbs
from q64_events import decode, readback
from q64_panel import models
from q64_reader import Router
from q64_run import ARMS, chart, frozen, inputs
from q64_score import groups, record


def stages(rows, data, bank, options, *, group_fn=groups):
    """The chart observer sees a proposed dyad, never the correct role or verb."""
    parts = defaultdict(list)
    out = {}
    for r in rows:
        t = r["text"]
        m = options[digest(t)]["offered"]
        if m:
            names = tuple(sorted([m[0]["actor"], m[0]["recipient"]]))
            parts[names].append(t)
    maxerr = 0.0
    passed = 0
    for pair, texts in parts.items():
        refs = list(chart(pair))
        k = np.stack([bank[s] for s in refs])
        q = np.stack([data[t] for t in texts])
        obs, erased, meta = route.route(k, q)
        maxerr = max(maxerr, meta["walsh_error"])
        passed += meta["gate"]
        scores = np.column_stack(
            (
                route.lexical(refs, texts) @ route.Y,
                obs @ route.Y,
                erased[:, -1] @ route.Y,
            )
        )
        for t, s in zip(texts, scores, strict=True):
            out[digest(t)] = [pair[int(v < 0)] for v in s]
    counts = {}
    for name, rs in group_fn(rows):
        if any(len(r["facts"]) != 1 for r in rs):
            continue
        hits = Counter()
        for r in rs:
            g = r["facts"][0]
            k = digest(r["text"])
            hits["n"] += 1
            hits["event"] += k in out
            if k in out:
                m = options[k]["offered"][0]
                pair = {m["actor"], m["recipient"]} == {g["actor"], g["recipient"]}
                hits["names"] += pair
                for label, pred in zip(
                    (*route.SOURCES[:12], "unsigned_field"), out[k], strict=True
                ):
                    hits[label] += pair and pred == g["actor"]
        counts[name] = dict(hits)
    return {
        "banks": len(parts),
        "curve_applied": passed,
        "max_abs_walsh_error": maxerr,
        "counts": counts,
    }


def return_counts(rows, options, decoded):
    result = {}
    for name, group in groups(rows):
        if any(len(r["facts"]) != 1 for r in group):
            continue
        by_arm = {}
        for arm in ("q56", "q64"):
            c = Counter()
            for r in group:
                c["n"] += 1
                k = digest(r["text"])
                f = options[k]["frames"].get(arm)
                if f is None:
                    continue
                c["emitted"] += 1
                selected, blind, g5 = decoded[k, arm]
                if parse(selected) != f:
                    raise ValueError("wording lost fields")
                g = r["facts"][0]
                c["selected_exact"] += f == g
                c["blind_same"] += blind == f
                c["blind_exact"] += blind == g
                c["blind_wrong_retained"] += blind == f and f != g
                before = f["actor"] == g["actor"] and f["recipient"] == g["recipient"]
                after = (
                    sorted([f["actor"], f["recipient"]])
                    == sorted([g["actor"], g["recipient"]])
                    and g5 == g["actor"]
                )
                c["direction"] += before
                c["g5_direction"] += after
                c["g5_preserved"] += g5 == f["actor"]
                c["g5_preserved_wrong"] += g5 == f["actor"] and not before
                c["g5_losses"] += before and not after
                c["g5_repairs"] += after and not before
            by_arm[arm] = dict(c)
        result[name] = by_arm
    return result


def deliver(root, weights):
    data, _ = inputs(root, weights)
    choices = frozen(root, "choices")
    bank, meta = stream(root, "keys")
    extra, recorded = stream(root, "extra")
    if (
        meta != choices["keys"]
        or len(extra) != choices["extra"]
        or set(extra) & set(bank)
    ):
        raise ValueError("feedback drift")
    rows, options = record(root)
    feedback = Frozen(bank | extra | data)
    menus, picks = [load(root / (name + ".json")) for name in ("menu", "picks")]
    captions = list(bank)
    generator = Generator(weights)
    wide = AllVerbs(generator)
    router = Router(weights)

    @cache
    def received(t, arm):
        x = bank[t]
        g = wide.propose(x)
        if g["route"] != "event":
            return None
        keys = np.stack([feedback.bank[o["text"]] for o in g["options"]])
        selector = router if arm == "q64" else router.original
        chosen = ssm._pick(x, g, keys, selector)
        return chosen["frame"]

    decoded = {}
    for k, ids in picks.items():
        if ids:
            for arm in ("q56", "q64"):
                t = captions[menus[k][ids[ARMS.index(arm)]]]
                g5 = readback(parse(t), feedback)
                decoded[k, arm] = (t, received(t, arm), g5["actor"])
    fitted = models()
    checks = Counter()
    source = {}
    for name, group in groups(rows):
        if name in ("authored", "screened_singles"):
            continue
        c = Counter()
        for r in group:
            pred = decode(r["text"], fitted, generator, feedback, router)
            keys = r["branches"]["accepted"]
            got = [
                e["selection"]["frame"] if e["selection"] else None
                for e in pred["events"]
            ]
            if (
                pred["verified"]
                or pred["evidence"]["verified"]
                or got != [options[k]["frames"].get("q64") for k in keys]
            ):
                raise ValueError("source parity")
            checks["reports"] += 1
            after = []
            for k, e in zip(keys, pred["events"], strict=True):
                if not e["selection"]:
                    after.append(None)
                    continue
                checks["selected"] += 1
                f = e["selection"]["frame"]
                a = e["readback"]["actor"]
                if a != decoded[k, "q64"][2]:
                    raise ValueError("receiver drift")
                c["emitted"] += 1
                c["role_switches"] += a != f["actor"]
                after.append(
                    f if a == f["actor"] else dict(f, actor=f["recipient"], recipient=a)
                )
            c["n"] += 1
            c["selected_exact"] += got == r["facts"]
            c["g5_exact"] += after == r["facts"]
        source[name] = dict(c)
    result = {
        "extra": recorded,
        "runtime": dict(checks),
        "stages": stages(rows, data, bank, options),
        "source": source,
        "roundtrip": return_counts(rows, options, decoded),
    }
    save(root / "delivery.json", result)
    return result
