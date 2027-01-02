"""Q66d offline BGE-M3 replay. Never load target labels in the inference path."""

import argparse
from pathlib import Path

import numpy as np
import torch
from q53_data import load, save, sha
from q54_decoder import unit
from q55b_generate import parse
from q61_run import Frozen
from q64_events import readback
from q64_run import menu, passive
from q66_switch import archive, matrix
from q66_switch_run import readers
from q66_transport import codec
from q66c_event import Event
from q66c_inventory import evidence
from q66c_keys import add, replace
from q66c_run import choose
from q66d_panel import ROOT


def stream(bank, path, tag, needed, stage):
    batch = sorted(needed - bank.keys())
    if tag == stage:
        save(path / (tag + ".json"), batch)
        print(tag, len(needed), len(batch))
        return False
    if load(path / (tag + ".json")) != batch:
        raise ValueError("unexpected keys")
    add(bank, path, tag)
    return True


def infer(path, weights, stage, transfer=False, *, output=ROOT):
    torch.set_num_threads(1)
    prior = path.parent / "prior"
    trial = path.parent / "trial"
    bank = archive(path.parent / "primary")
    for directory, tags in [
        (prior, ["keys", "extras", "feedback", "diagnostics"]),
        (trial, ["keys", "feedback"]),
    ]:
        for tag in tags:
            add(bank, directory, tag)
    texts = load(path / "queries.json")
    x = matrix(path / "queries.f32", len(texts))
    reader = Event(weights)
    if transfer:
        from q66d_transfer import refit

        for tag in ("keys", "feedback"):
            add(bank, path.parent / "d", tag)
        if refit(reader, trial) != load(ROOT / "transfer-fit.json"):
            raise ValueError("refit drift")
    lists = []
    ids = set()
    for row in x:
        m = menu(reader.wide, row)
        if not m:
            lists.append(None)
            continue
        d = reader.details(row)
        alt = replace(m, d["event"])
        assert len(m) == 29 and parse(m[0])["count"] == d["original"]
        lists.append([m, alt, d["p"]])
        ids.update(m + alt)
    if not stream(bank, path, "keys", ids, stage):
        return
    sel = readers(weights)[1]
    chosen = set()
    orders = []
    for row, entry in zip(x, lists, strict=True):
        if not entry:
            orders.append(None)
            continue
        m, alt, p = entry
        k = choose(row, m[:9], sel, bank)[0]
        j, scores = choose(row, m, sel, bank)
        a, other = choose(row, alt, sel, bank) if p is not None else (j, scores)
        orders.append(
            {
                "menu": m,
                "alt": alt,
                "nine": k,
                "wide": j,
                "other": a,
                "p": p,
                "differences": (np.stack([scores, other]) - scores[j]).tolist(),
            }
        )
        chosen.update((m[k], m[j], alt[a]))
    returns = {s: menu(reader.wide, bank[s]) for s in sorted(chosen)}
    needed = {t for s, opts in returns.items() for t in list(passive(parse(s))) + opts}
    if not stream(bank, path, "feedback", needed, stage):
        return
    receipts = {}
    frozen = Frozen(bank)
    for s, m in returns.items():
        back = readback(parse(s), frozen)
        j, scores = choose(bank[s], m, sel, bank) if m else (None, None)
        receipts[s] = [
            back["actor"],
            back["margin"],
            m,
            j,
            (scores - scores[j]).tolist() if m else None,
            float(1 - unit(bank[s])[0] @ unit(bank[m[j]])[0]) if m else None,
        ]
    save(
        output / ("transfer-receipts.json" if transfer else "routing-receipts.json"),
        {
            "queries": texts,
            "codec": codec(texts, x),
            "inputs": {
                f.name: sha(f)
                for tag in ("queries", "keys", "feedback")
                for ext in ("json", "f32")
                if (f := path / (tag + "." + ext)).exists()
            },
            "purchases": {
                k: len(load(path / (k + ".json"))) for k in ("keys", "feedback")
            },
            "support": evidence(weights, x),
            "orders": orders,
            "delivery": receipts,
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("weights", type=Path)
    p.add_argument("stage", choices=["keys", "feedback", "deliver"])
    p.add_argument("--transfer", action="store_true")
    infer(**vars(p.parse_args()))
