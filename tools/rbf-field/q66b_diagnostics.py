"""Open-set vector coverage and chart diagnostics. No contribution to deployment."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import Generator, parse
from q63_predicate import AllVerbs
from q64_run import chart, menu
from q66_switch import matrix
from q66_switch_run import add_stream, pick, readers
from q66_transport import STAGES, codec, role_chart
from q66b_probe import OLD
from q66b_quantity import Dated, previous
from q66b_run import pair


def health(work, primary, original, weights, prepare):
    import torch

    torch.set_num_threads(1)
    bank = previous(primary, original)
    g = AllVerbs(Generator(weights))
    head = Dated()
    x = matrix(work / "open.f32", 128)
    choices = []
    for v in x:
        p = head.propose(g, v)
        choices.append(
            [
                menu(g, v),
                [o["text"] for o in p["options"]] if p["route"] == "event" else [],
            ]
        )
    bank_set = bank.keys() | set(load(work / "keys.json"))
    p = [pair(m[0]) if m else None for m, *_ in load(work / "offers.json")]
    roles = {k for z in set(p) if z for k in chart(z)}
    opens = {t for a in choices for m in a for t in m}
    needed = sorted((roles | opens) - bank_set, key=digest)
    if prepare:
        save(work / "diagnostics.json", needed)
        print(len(needed), len(opens), len(roles))
        return
    add_stream(work, "keys", load(work / "keys.json"), bank)
    add_stream(work, "diagnostics", needed, bank)
    models = readers(weights)
    heads = load(OLD / "switch-model.json")["heads"]
    picks = []
    for row, opts in zip(x, choices, strict=True):
        values = []
        for m in opts:
            ids, _ = pick(row, m, models, bank, heads)
            values.append(m[ids["q65e_29"]] if m else None)
        gap = None
        if all(values):
            a, b = unit(np.stack([bank[t] for t in values])) @ unit(row)[0]
            gap = float(b - a)
        picks.append([*values, gap])
    labels = load(work / "open-labels.json")
    groups = defaultdict(lambda: defaultdict(Counter))
    for (a, b, _), r, menus in zip(picks, labels, choices, strict=True):
        for name, t, m in zip(("q65e", "dated"), (a, b), menus, strict=True):
            f = parse(t) if t else {}
            gold = r["fact"]
            groups[r["regime"]][name].update(
                n=1,
                missing_route=int(not m),
                offered=int(any(parse(o) == gold for o in m)),
                exact=int(f == gold),
                wrong_verb=int(bool(f) and f["verb"] != gold["verb"]),
                wrong_pair=int(
                    bool(f)
                    and pair(t) != tuple(sorted((gold["actor"], gold["recipient"])))
                ),
            )
    save(
        work / "open-bare.json",
        {"groups": groups, "picks": picks, "distinct_keys": len(opens)},
    )
    texts = load(work / "trial.json")
    x = matrix(work / "trial.f32", len(texts))
    scores, meta = role_chart(texts, x, p, bank)
    targets = load(work / "trial-labels.json")
    signs = np.array(
        [
            1 if z and r["fact"]["actor"] == z[0] else -1
            for z, r in zip(p, targets, strict=True)
        ]
    )
    valid = np.array(
        [
            z == tuple(sorted((r["fact"]["actor"], r["fact"]["recipient"])))
            for z, r in zip(p, targets, strict=True)
        ]
    )
    meta["pair_present"] = int(valid.sum())
    meta["keys"] = len(roles)
    meta["role_correct"] = dict(
        zip(
            STAGES,
            ((scores[valid] * signs[valid, None]) > 0).sum(0).tolist(),
            strict=True,
        )
    )
    save(work / "stages.json", {"codec": codec(texts, x), "chart": meta})
    save(
        work / "margins.json",
        [
            [float(z) for z in row] if validrow else None
            for row, validrow in zip(scores, p, strict=True)
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("work", "primary", "original", "weights"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--prepare", action="store_true")
    health(**vars(parser.parse_args()))
