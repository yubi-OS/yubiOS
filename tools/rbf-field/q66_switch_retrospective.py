"""Recount Q65e passive endpoints from sealed choices. Never edit its archives."""

import argparse
from collections import Counter
from functools import cache
from pathlib import Path

import torch
from q53_data import load, save
from q55_data import SIZE
from q55_freeze import digest
from q55b_generate import Generator, parse
from q61_run import Frozen
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_events import readback
from q64_run import menu, passive
from q64b_panel import accepted
from q65_delivery import orient as original
from q65_run import Q65E, frozen
from q65_score import groups
from q65d_guard_audit import inputs
from q66_switch import matrix
from q66_switch_run import orient


def replay(primary, weights):
    rows, _, menus, captions, keys, picks = inputs(primary, Q65E)
    checks = frozen(primary, "choices", trial=Q65E)
    cuts = load(primary / "cuts.json")
    bank = dict(zip(captions, keys, strict=True))
    extra = set()
    chosen = set()
    selected = {}
    for k, m in menus.items():
        selected[k] = {}
        if m:
            for arm in Q65E.returns:
                text = captions[m[picks[k][Q65E.arms.index(arm)]]]
                chosen.add(text)
                selected[k][arm] = parse(text)
    source = {}
    for r in rows:
        t = r["text"]
        k = digest(t)
        source[k] = []
        for mention in accepted(cuts[k]["trace"]):
            tag = digest(carrier(t, *mention["span"]))
            f = mention["frame"]
            bound = any(parse(captions[j]) == f for j in menus[tag])
            source[k].append(f if bound else None)
            if bound:
                extra.update(passive(f))
    gen = AllVerbs(Generator(weights))
    for t in sorted(chosen):
        extra.update(passive(parse(t)))
        extra.update(menu(gen, bank[t]))
    need = sorted(extra - bank.keys(), key=digest)
    if (
        len(need) != checks["extra"]
        or digest("\n".join(need)) != checks["extra_digest"]
    ):
        raise ValueError("Q65e extra key order")
    for i in range(0, len(need), SIZE):
        batch = need[i : i + SIZE]
        bank.update(
            zip(
                batch,
                matrix(primary / "vectors" / f"extra{i}.f32", len(batch)),
                strict=True,
            )
        )
    feedback = Frozen(bank)

    @cache
    def sender(text):
        return readback(parse(text), feedback)["actor"]

    def endpoints(frames):
        old = []
        new = []
        for f in frames:
            if f:
                actor = sender(passive(f)[0])
                old.append(original(f, actor))
                new.append(orient(f, actor))
            else:
                old.append(None)
                new.append(None)
        return old, new

    baseline = load(Q65E.root / "delivery.json")
    report = {"source": {}, "vector": {}}
    for group, rs in groups(rows, trial=Q65E, folder=primary):
        for arm in ("source", *(Q65E.returns if group in baseline["vector"] else ())):
            c = Counter()
            for r in rs:
                k = digest(r["text"])
                frames = source[k] if arm == "source" else [selected[k].get(arm)]
                old, new = endpoints(frames)
                c.update(
                    n=1,
                    original=int(old == r["facts"]),
                    corrected=int(new == r["facts"]),
                    flips=sum(x != y for x, y in zip(old, new, strict=True)),
                )
            if arm == "source":
                recorded = baseline["source"][group]
                report["source"][group] = c
            else:
                recorded = baseline["vector"][group][arm]
                report["vector"].setdefault(group, {})[arm] = c
                if c["flips"] != recorded.get("g5_change", 0):
                    raise ValueError("Q65e change count mismatch")
            if c["original"] != recorded.get("g5_exact", 0) or c["n"] != recorded["n"]:
                raise ValueError(f"Q65e historical passive mismatch {group}/{arm}")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("weights", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    result = replay(args.primary, args.weights)
    save(args.output, result)
    for key in ("request", "agenda", "single"):
        print(key, result["vector"][key]["q65e"])
