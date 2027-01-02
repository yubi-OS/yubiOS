"""Q66c replay. Only the scoring module reads fresh labels."""

import numpy as np
import torch
from q53_data import load, save
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q61_run import Frozen
from q64_events import readback
from q64_run import chart, menu, passive
from q66_switch import matrix
from q66_switch_run import add_stream, readers
from q66_transport import STAGES, codec, role_chart
from q66c_keys import args, cache
from q66c_switch import Switch


def choose(x, m, selector, bank):
    opts = [{"frame": parse(t), "text": t} for t in m]
    keys = np.stack([bank[t] for t in m])
    j = selector.select(x, {"route": "event", "options": opts}, keys)["index"]
    return j, unit(keys) @ unit(x)[0]


def first(work, weights, bank):
    switch = Switch(weights)
    selector = readers(weights)[1]
    offers = load(work / "menus.json")
    xs = matrix(work / "queries.f32", 640)
    raw = load(work / "queries.json")
    pack = codec(raw, xs)
    ix = [i for i in range(len(raw)) if i % 20 < 16]
    pairs = []
    table = {}

    def register(s):
        return table.setdefault(s, len(table))

    orders = []
    chosen = set()
    for i, ms in zip(ix, offers, strict=True):
        x = xs[i]
        k, p = switch.read(x)
        current = menu(switch, x)
        if not current:
            if any(ms):
                raise ValueError("route")
            pairs.append(None)
            orders.append(None)
            continue
        a = parse(ms[0][0])
        pairs.append(tuple(sorted([a["actor"], a["recipient"]])))
        which = 0 if k == a["count"] else 2
        if current != ms[which]:
            raise ValueError("runtime changed menu")
        picks = []
        offsets = []
        for m in ms:
            j, scores = choose(x, m, selector, bank)
            if not picks:
                ref = scores[j]
            chosen.add(m[j])
            picks.append(j)
            offsets.append((scores - ref).tolist())
        orders.append(
            [[[register(s) for s in m] for m in ms], picks, p, which, offsets]
        )
    save(work / "orders.json", orders)
    save(work / "captions.json", list(table))
    save(work / "codec.json", pack)
    save(work / "pairs.json", pairs)
    return chosen


def run(work, primary, original, b, weights, phase):
    torch.set_num_threads(1)
    bank = cache(primary, original, b)
    menus = load(work / "menus.json")
    direct = [{s for g in menus for s in g[j]} for j in range(3)]
    add_stream(work, "keys", sorted(set.union(*direct) - bank.keys(), key=digest), bank)
    if phase == "select":
        chosen = first(work, weights, bank)
    else:
        captions = load(work / "captions.json")
        chosen = {
            captions[m[j]]
            for r in load(work / "orders.json")
            if r
            for m, j in zip(*r[:2], strict=True)
        }
    pairs = [tuple(p) if p else None for p in load(work / "pairs.json")]
    charts = {t for p in set(pairs) if p for t in chart(p)}
    receivers = {t for s in chosen for t in passive(parse(s))}
    gen = Switch(weights).wide
    returns = {s: menu(gen, bank[s]) for s in sorted(chosen)}
    second = {t for m in returns.values() for t in m}
    need = sorted((charts | receivers | second) - bank.keys(), key=digest)
    if phase == "select":
        save(work / "feedback.json", need)
        print(
            "chart, passive, return, new",
            len(charts),
            len(receivers),
            len(second),
            len(need),
        )
        return
    add_stream(work, "feedback", need, bank)
    feedback = Frozen(bank)
    target = readers(weights)[1]
    receipt = {}
    for i, s in enumerate(captions):
        if s not in chosen:
            continue
        f = parse(s)
        response = readback(f, feedback)
        m = returns[s]
        j, gap = choose(bank[s], m, target, bank) if m else (None, None)
        receipt[str(i)] = [
            response["actor"],
            response["margin"],
            m,
            j,
            (gap - gap[j]).tolist() if m else None,
            float(1 - unit(bank[s])[0] @ unit(bank[m[j]])[0]) if m else None,
        ]
    save(work / "delivery.json", receipt)
    x = matrix(work / "queries.f32", 640)
    ix = [i for i in range(len(x)) if i % 20 < 16]
    texts = load(work / "queries.json")
    scores, meta = role_chart([texts[i] for i in ix], x[ix], pairs, bank)
    gated = {
        captions[key] for r in load(work / "orders.json") if r for key in r[0][r[3]]
    }
    save(
        work / "transport.json",
        {
            "arms": ["original", "paired", "ordinary", "selective"],
            "direct_keys": [*map(len, direct), len(gated)],
            "chart": meta,
            "charts": len(charts),
            "passive": len(receivers),
            "return": len(second),
            "captions": len(chosen),
            "stages": STAGES,
            "margins": [
                row.tolist() if p else None
                for row, p in zip(scores, pairs, strict=True)
            ],
        },
    )


if __name__ == "__main__":
    parser = args()
    parser.add_argument("phase", choices=("select", "deliver"))
    run(**vars(parser.parse_args()))
