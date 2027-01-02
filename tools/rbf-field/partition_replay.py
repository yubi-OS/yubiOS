"""Offline OMN-250 measurement. Reader sees one vector and its available keys."""

import argparse
from pathlib import Path

import numpy as np
import torch
from partition_panel import BYLINE_LOCK, ROOT
from q53_data import load, save, sha
from q55b_generate import parse
from q64_run import menu
from q66_switch import archive, matrix
from q66_switch_run import readers
from q66_transport import codec
from q66c_event import Event
from q66c_inventory import evidence, recount
from q66c_keys import add, replace
from q66c_run import choose
from q66d_score import gate
from q66d_transfer import refit
from ssm_partitions import HELD_OUT, blind_rows, digest, read, require, score

ARMS = ("default", "screened", "inventory")


def acquire(path, stage, name, texts, bank):
    missing = sorted(set(texts) - bank.keys())
    target = path / (name + ".json")
    if stage == name:
        require(not target.exists(), "refusing to overwrite " + name)
        save(target, missing)
        print(name, len(missing))
        return False
    require(read(target) == missing, "purchase drift in " + name)
    add(bank, path, name)
    return True


def pick(row, offered, reader, bank):
    if not offered:
        return None
    ix, values = choose(row, offered, reader, bank)
    return {
        "options": offered,
        "index": int(ix),
        "offsets": (values - values[ix]).tolist(),
    }


def caption(choice):
    return choice["options"][choice["index"]] if choice else None


def infer(base, weights, stage, path=ROOT):
    torch.set_num_threads(1)
    manifest, lock = read(path / "manifest.json"), read(path / "lock.json")
    require(digest(lock) == BYLINE_LOCK, "registered lock mismatch")
    observations = [r for s in HELD_OUT for r in blind_rows(manifest, lock, s)]
    texts = [r["text"] for r in observations]
    require(texts == read(path / "queries.json"), "unsealed queries")
    x = matrix(path / "queries.f32", len(texts))
    gen = Event(weights)
    require(
        refit(gen, base / "trial") == load(ROOT.parent / "transfer-fit.json"),
        "weight drift",
    )
    cost = load(ROOT.parent / "transfer.json")["cost"]
    require(cost == 32, "cost changed")
    reader = readers(weights)[1]
    bank = archive(base / "primary")
    for group in ("prior", "trial", "d", "transfer"):
        for k in ("keys", "feedback"):
            add(bank, base / group, k)
    offers = []
    for row in x:
        m = menu(gen.wide, row)
        d = gen.details(row) if m else None
        alt = replace(m, d["event"]) if m and gate(d["p"], cost) else m
        if d:
            d["count_cost2"] = d["count"]
            d["count"] = d["event"] if gate(d["p"], cost) else d["original"]
        offers.append((m, alt, d))
    if not acquire(path, stage, "keys", [t for m, a, _ in offers for t in m + a], bank):
        return None
    passes = evidence(weights, x)
    valid = recount(passes)["inventory"]
    rows = {}
    chosen = set()
    for obs, row, (m, a, d), keep in zip(observations, x, offers, valid, strict=True):
        first = pick(row, m, reader, bank)
        second = pick(row, a, reader, bank) if m != a else first
        rows[obs["id"]] = {
            "default": first,
            "screened": second,
            "accepted": bool(keep),
            "gate": d,
        }
        chosen.update(caption(c) for c in (first, second) if c)
    back = {t: menu(gen.wide, bank[t]) for t in sorted(chosen)}
    if not acquire(
        path, stage, "feedback", [t for m in back.values() for t in m], bank
    ):
        return None
    final = {t: pick(bank[t], m, reader, bank) for t, m in back.items()}
    return {
        "lock": digest(lock),
        "inputs": {
            n: sha(path / n)
            for k in ("queries", "keys", "feedback")
            for n in (k + ".json", k + ".f32")
        },
        "codec": codec(texts, x),
        "inventory": passes,
        "rows": rows,
        "return": final,
    }


def selected(row, arm):
    if arm == "inventory":
        return row["screened"] if row["accepted"] else None
    return row[arm]


def frame(choice):
    if choice is None:
        return None
    opts = choice["options"]
    ix = choice["index"]
    offsets = np.asarray(choice["offsets"])
    require(
        len(opts) == len(set(opts)) == 29
        and type(ix) is int
        and 0 <= ix < 29
        and offsets.shape == (29,)
        and np.isfinite(offsets).all()
        and offsets[ix] == 0
        and max(abs(offsets)) <= 2.000001,
        "invalid ordered scores",
    )
    f = parse(caption(choice))
    require(f is not None, "invalid frame")
    return f


def measure(data, path=ROOT):
    m, l, g = [read(path / (name + ".json")) for name in ("manifest", "lock", "gold")]
    require(digest(l) == data["lock"] == BYLINE_LOCK, "mismatched lock")
    blind = [r for s in HELD_OUT for r in blind_rows(m, l, s)]
    ids = [r["id"] for r in blind]
    require([r["text"] for r in blind] == read(path / "queries.json"), "query order")
    require(
        data["inputs"]
        == {
            n: sha(path / n)
            for k in ("queries", "keys", "feedback")
            for n in (k + ".json", k + ".f32")
        },
        "input drift",
    )
    require(set(data["rows"]) == set(ids), "missing or extra predictions")
    passes = recount(data["inventory"])
    accepted = passes["inventory"]
    expected = set()
    for i, routed in zip(ids, passes["no_filter"], strict=True):
        row = data["rows"][i]
        raw, alt, d = row["default"], row["screened"], row["gate"]
        require(all(bool(v) == bool(routed) for v in (raw, alt, d)), "route mismatch")
        if routed:
            old = d["original"]
            proposed = d["event"]
            corrected = proposed if gate(d["p"], 32) else old
            require(
                d["count"] == corrected
                and d["count_cost2"] == (proposed if gate(d["p"], 2) else old),
                "wrong gate cost",
            )
            require(
                all(parse(t)["count"] == old for t in raw["options"])
                and replace(raw["options"], corrected) == alt["options"],
                "quantity menu drift",
            )
            if old == corrected:
                require(raw == alt, "unchanged menu drift")
            expected.update([caption(raw), caption(alt)])
    require(set(data["return"]) == expected, "wrong return keys")
    require(
        [int(data["rows"][i]["accepted"]) for i in ids] == accepted,
        "inventory mismatch",
    )
    out = {}
    for split in HELD_OUT:
        gold = {r["id"]: g[r["id"]] for r in m[split]}
        summary = {}
        for arm in ARMS:
            choices = {i: selected(data["rows"][i], arm) for i in gold}
            direct = {i: frame(c) for i, c in choices.items()}
            returned = {
                i: frame(data["return"][caption(c)]) if c else None
                for i, c in choices.items()
            }
            correct = {i for i in gold if returned[i] == gold[i]}
            if arm == "default":
                baseline = correct
            summary[arm] = {
                "offered": sum(
                    int(any(parse(t) == gold[i] for t in c["options"]))
                    for i, c in choices.items()
                    if c
                ),
                "selected": score(m, l, split, gold, direct),
                "returned": score(m, l, split, gold, returned),
                "repairs": sorted(correct - baseline),
                "broken": sorted(baseline - correct),
            }
        out[split] = summary
    return out


def run():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "stage", choices=("keys", "feedback", "record", "verify", "recount")
    )
    ap.add_argument("--base", type=Path)
    ap.add_argument("--weights", type=Path)
    args = ap.parse_args()
    receipt = ROOT / "choices.json"
    target = ROOT / "scores.json"
    if args.stage == "recount":
        data = read(receipt)
    else:
        require(args.base and args.weights, "supply --base and --weights")
        data = infer(args.base, args.weights, args.stage)
        if data is None:
            return
        if args.stage == "record":
            require(not receipt.exists() and not target.exists(), "already recorded")
            save(receipt, data)
        require(read(receipt) == data, "inference drift")
    counts = measure(data)
    if args.stage == "record":
        save(target, counts)
    require(read(target) == counts, "scoring drift")
    for split, results in counts.items():
        for arm, r in results.items():
            print(
                split,
                arm,
                r["offered"],
                r["selected"]["correct"],
                r["returned"]["correct"],
                r["returned"]["abstained"],
                len(r["repairs"]),
                len(r["broken"]),
            )


if __name__ == "__main__":
    run()
