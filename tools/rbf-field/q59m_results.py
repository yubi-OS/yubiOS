"""Label join after both decisions and return inventory have been sealed."""

from collections import Counter
from functools import lru_cache

import numpy as np
from nexus_replay import require
from q53_data import load, sha
from q55_freeze import digest
from q55b_generate import parse
from q59_results import dump
from q59m_panel import check
from q59m_run import FULL

frame = lru_cache(maxsize=8192)(parse)


def read(folder):
    for seal, fields in {
        "audit": {"panel": "sha256"},
        "rank": {"lists": "lists"},
        "capture": {"rank": "rank"},
        "head": {"capture": "capture"},
        "cycle-lock": {
            s: s
            for s in (
                "selected",
                "menu",
                "routes",
                "probe-lock",
                "order",
                "rank",
                "capture",
                "head",
            )
        },
        "delivery-lock": {"received": "received", "cycle-lock": "cycle"},
    }.items():
        lock = load(folder / (seal + ".json"))
        for file, field in fields.items():
            require(sha(folder / (file + ".json")) == lock[field], "drift " + file)
    rows = load(folder / "panel.json")
    check(rows)
    ids = [digest(r["text"]) for r in rows]
    menu, chosen, order, routes = [
        load(folder / (file + ".json"))
        for file in ("menu", "selected", "order", "routes")
    ]
    require(
        set(ids) == menu.keys() == chosen.keys() == order.keys() == routes.keys(),
        "missing choices",
    )
    returned = load(folder / "received.json")
    require(
        {s for choices in chosen.values() for s in choices.values()} == returned.keys(),
        "missing return",
    )
    require(
        len(returned) == load(folder / "cycle-lock.json")["unique"],
        "incorrect return count",
    )
    arms = chosen[ids[0]].keys()
    for k in ids:
        require(
            chosen[k].keys() == arms
            and len(set(menu[k])) == len(menu[k]) == 9
            and set(chosen[k].values()) <= set(menu[k]),
            "candidate drift",
        )
        require(order[k] in (-1, 0, 1), "invalid position")
    return (
        rows,
        [menu[k] for k in ids],
        [chosen[k] for k in ids],
        np.array([order[k] for k in ids]),
        returned,
    )


def endpoint(a):
    x = a.reshape(2, 16, 2, 2, 4)
    return {
        "hits": int(x.sum()),
        "family": x.sum((1, 2, 3, 4)).tolist(),
        "polarity": x.sum((0, 1, 3, 4)).tolist(),
        "by_cell": x.sum((0, 1, 2, 3)).tolist(),
        "both_roles": int(x.all(3).sum()),
        "both_signs": int(x.all(2).sum()),
        "both_signs_by_family": x.all(2).sum((1, 2, 3)).tolist(),
        "perfect_blocks": int(x.all((2, 3, 4)).sum()),
    }


def compare(a, b, draws):
    delta = a.astype(int) - b.astype(int)
    blocks = delta.reshape(32, -1).mean(1) * 100
    out = {
        "repairs": int((delta > 0).sum()),
        "harms": int((delta < 0).sum()),
        "change_pp": float(blocks.mean()),
    }
    for tag, indices in draws.items():
        out[tag] = np.quantile(blocks[indices].mean(1), [0.025, 0.975]).tolist()
    return out


def swapped(f):
    return dict(f, actor=f["recipient"], recipient=f["actor"])


def ceilings(options, truth):
    reach = []
    by_slot = Counter()
    for captions, gold in zip(options, truth, strict=True):
        frames = list(map(frame, captions))
        f = frames[0]
        require(
            all(frames)
            and frames[5] == swapped(f)
            and frames[7] == dict(f, negative=not f["negative"]),
            "option layout",
        )
        by_slot[
            next((str(i) for i, g in enumerate(frames) if g == gold), "absent")
        ] += 1
        reach.append(
            (
                gold in frames,
                gold in frames + [swapped(frames[6])],
                gold in frames + [swapped(frames[7])],
                gold in [*frames, *map(swapped, frames)],
            )
        )
    keys = ("frozen", "plus_reverse_verb", "plus_reverse_polarity", "plus_all_swaps")
    return {
        "first_match": dict(by_slot),
        **{k: endpoint(v) for k, v in zip(keys, np.array(reach).T, strict=True)},
    }


def evaluate(folder=FULL):
    rows, menus, choices, order, returned = read(folder)
    gold = [r["gold"] for r in rows]
    pos = np.array([r["position"] for r in rows])
    flags = {}
    out = {}
    for name in [*choices[0], "order_given"]:

        def pick(i, name=name):
            return choices[i][
                ("early" if pos[i] > 0 else "late") if name == "order_given" else name
            ]

        text = [pick(i) for i in range(len(rows))]
        pred = list(map(frame, text))
        back = [frame(returned[t]["text"]) for t in text]

        def test(keys, pred=pred):
            return np.array(
                [
                    all(f[k] == g[k] for k in keys)
                    for f, g in zip(pred, gold, strict=True)
                ]
            )

        role = test(("actor", "recipient"))
        verb = test(("verb",))
        fact = test(gold[0])
        retained = np.array([a == b for a, b in zip(pred, back, strict=True)])
        flags[name] = {
            "direction": role,
            "fact": fact,
            "both_signs": fact.reshape(32, 2, 8).all(1),
        }
        out[name] = {
            "direction": endpoint(role),
            "fact": endpoint(fact),
            "verb": endpoint(verb),
            "polarity": endpoint(test(("negative",))),
            "item_count": int(test(("item", "count")).sum()),
            "only_role_error": int((~role & verb).sum()),
            "only_verb_error": int((role & ~verb).sum()),
            "role_and_verb_error": int((~role & ~verb).sum()),
            "lost_available": sum(
                not ok and g in map(frame, menu)
                for ok, g, menu in zip(fact, gold, menus, strict=True)
            ),
            "return_frame": int(retained.sum()),
            "retained_errors": int((retained & ~fact).sum()),
            "returned_correct": sum(a == b for a, b in zip(back, gold, strict=True)),
            "negation_changes_actor": int(
                (role.reshape(32, 2, 8)[:, 0] != role.reshape(32, 2, 8)[:, 1]).sum()
            ),
            "negation_changes_verb": sum(
                pred[i]["verb"] != pred[i + 8]["verb"]
                for i in range(len(rows))
                if i % 16 < 8
            ),
            "verb_confusion": dict(
                Counter(
                    f"{g['verb']}>{f['verb']}"
                    for f, g in zip(pred, gold, strict=True)
                    if f["verb"] != g["verb"]
                )
            ),
        }
    rng = np.random.default_rng(590605)
    a, b = rng.integers(16, size=(2, 20000, 16))
    draws = {
        "stratified95": np.column_stack((a, 16 + b)),
        "matched95": np.column_stack((a, 16 + a)),
    }
    contrasts = {}
    for model, others in (
        ("linear59", ("q56",)),
        ("pooled", ("q56", "linear59")),
        ("focus", ("q56", "linear59", "pooled", "swap_gate", "order_given")),
        ("fusion", ("q56", "projected", "native_fusion", "gain_fusion")),
        ("native_fusion", ("q56",)),
        ("pair_two", ("pair_native",)),
    ):
        for base in others:
            contrasts[model + "__" + base] = {
                k: compare(v, flags[base][k], draws) for k, v in flags[model].items()
            }
    return {
        "order": endpoint(pos == order),
        "ceiling": ceilings(menus, gold),
        "arms": out,
        "comparisons": contrasts,
        "unique": len(returned),
        "same_text": sum(t == v["text"] for t, v in returned.items()),
        "same_frame": sum(frame(t) == frame(v["text"]) for t, v in returned.items()),
    }


if __name__ == "__main__":
    dump(FULL, "results", evaluate())
