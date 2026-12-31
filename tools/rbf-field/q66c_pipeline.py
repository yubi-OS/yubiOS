"""Offline Q66c inference. Only the scorer can read fresh target labels."""

import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from q53_data import load, save, sha
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q61_run import Frozen
from q64_events import readback
from q64_run import chart, menu, passive
from q66_switch import matrix
from q66_switch_run import add_stream, readers
from q66_transport import STAGES, codec, role_chart
from q66c_event import Event
from q66c_inventory import evidence
from q66c_keys import add, cache, replace
from q66c_run import choose
from q66c_scenarios import ROOT, TRIAL
from q66c_switch import Switch

ARMS = ("original", "ordinary", "paired", "pilot", "unconditional", "event")
PREFIX = ("nine", "event_nine")


def previous(primary, original, prior, pilot):
    bank = cache(primary, original, prior)
    hashes = {
        s.split()[1]: s.split()[0]
        for s in (ROOT / "numerical.sha256").read_text().splitlines()
    }
    for tag in ("keys", "feedback"):
        for ext in (".json", ".f32"):
            if sha(pilot / (tag + ext)) != hashes[tag + ext]:
                raise ValueError("pilot input drift")
        add(bank, pilot, tag)
    return bank


def observations(work):
    texts = []
    streams = []
    for name, n in (("reports", 5120), ("open", 160)):
        strings = load(work / (name + ".json"))
        if len(strings) != n or strings != load(TRIAL / (name + ".json")):
            raise ValueError("query order")
        texts.extend(strings)
        streams.append(matrix(work / (name + ".f32"), n))
    return texts, np.vstack(streams)


def proposals(work, weights, bank, x, texts):
    reader = Event(weights)
    pilot = Switch(weights)
    save(work / "codec.json", codec(texts, x))
    save(work / "support.json", evidence(weights, x))
    ids = {}
    rows = []

    @lru_cache(maxsize=16384)
    def resolve(m, n):
        return [ids.setdefault(t, len(ids)) for t in replace(m, n)]

    for query in x:
        m = menu(reader.wide, query)
        if not m:
            rows.append(None)
            continue
        event = reader.details(query)
        pc, pp = pilot.read(query)
        estimates = pilot.dated.read(query)
        counts = [
            event["original"],
            estimates["count_plain"][0],
            estimates["count"][0],
            pc,
            event["event"],
            event["count"],
        ]
        if counts[0] != parse(m[0])["count"] or len(m) != 29:
            raise ValueError("native proposal drift")
        alternatives = list(dict.fromkeys(counts))
        menus = [resolve(tuple(m), n) for n in alternatives]
        rows.append(
            [
                [alternatives.index(n) for n in counts],
                menus,
                pp,
                event["p"],
                event["ranking"],
            ]
        )
    save(work / "menus.json", rows)
    save(work / "captions.json", list(ids))
    save(work / "keys.json", sorted(ids.keys() - bank.keys(), key=digest))
    print("direct keys", len(ids), len(ids.keys() - bank.keys()))


def select(work, weights, x, bank, captions):
    keys = readers(weights)[1]
    orders = []
    differences = []
    for row, query in zip(load(work / "menus.json"), x, strict=True):
        if not row:
            orders.append(None)
            continue
        mapping, menus, pp, p, ranking = row
        choices = []
        for mid, m in enumerate(menus):
            options = [captions[i] for i in m]
            j, cos = choose(query, options, keys, bank)
            if mid == 0:
                ref = cos[j]
            k = (
                choose(query, options[:9], keys, bank)[0]
                if mid in (0, mapping[-1])
                else None
            )
            choices.append([m, j, k, len(differences)])
            differences.append(cos - ref)
        orders.append([mapping, choices, pp, p, ranking])
    save(work / "orders.json", orders)
    np.savez_compressed(work / "differences.npz", direct=np.array(differences))
    return orders


def run(work, primary, original, prior, pilot, weights, phase):
    torch.set_num_threads(1)
    bank = previous(primary, original, prior, pilot)
    texts, x = observations(work)
    if phase == "prepare":
        proposals(work, weights, bank, x, texts)
        return
    captions = load(work / "captions.json")
    add_stream(work, "keys", sorted(set(captions) - bank.keys(), key=digest), bank)
    orders = (
        select(work, weights, x, bank, captions)
        if phase == "select"
        else load(work / "orders.json")
    )
    pairs = []
    chosen = set()
    for row in orders:
        if row is None:
            pairs.append(None)
            continue
        for m, j, k, _ in row[1]:
            chosen.add(captions[m[j]])
            if k is not None:
                chosen.add(captions[m[k]])
        f = parse(captions[row[1][0][0][0]])
        pairs.append(tuple(sorted((f["actor"], f["recipient"]))))
    gen = Event(weights).wide
    returns = {s: menu(gen, bank[s]) for s in sorted(chosen)}
    charts = {s for pair in set(pairs) if pair for s in chart(pair)}
    receivers = {t for s in chosen for t in passive(parse(s))}
    back = {t for m in returns.values() for t in m}
    need = sorted((charts | receivers | back) - bank.keys(), key=digest)
    if phase == "select":
        save(work / "feedback.json", need)
        print(
            "chosen, feedback keys, new",
            len(chosen),
            len(charts | receivers | back),
            len(need),
        )
        return
    add_stream(work, "feedback", need, bank)
    frozen = Frozen(bank)
    reader = readers(weights)[1]
    receipt = {}
    for i, s in enumerate(captions):
        if s not in chosen:
            continue
        result = readback(parse(s), frozen)
        m = returns[s]
        j, scores = choose(bank[s], m, reader, bank) if m else (None, None)
        receipt[str(i)] = [
            result["actor"],
            result["margin"],
            m,
            j,
            (scores - scores[j]).tolist() if m else None,
            float(1 - unit(bank[s])[0] @ unit(bank[m[j]])[0]) if m else None,
        ]
    save(work / "delivery.json", receipt)
    margins, meta = role_chart(texts, x, pairs, bank)
    save(
        work / "transport.json",
        {
            "arms": ARMS,
            "charts": len(charts),
            "receivers": len(receivers),
            "second": len(back),
            "selected": len(chosen),
            "new_keys": len(load(work / "keys.json")),
            "new_feedback": len(need),
            "stages": STAGES,
            "chart": meta,
            "margins": [
                r.tolist() if pair else None
                for r, pair in zip(margins, pairs, strict=True)
            ],
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("work", "primary", "original", "prior", "pilot", "weights"):
        parser.add_argument(key, type=Path)
    parser.add_argument("phase", choices=("prepare", "select", "deliver"))
    run(**vars(parser.parse_args()))
