"""Q59 public replay of fixed decisions. Only this evaluation stage sees new targets."""

import itertools
import json
from collections import Counter

import numpy as np
from nexus_replay import require
from q53_data import load, sha
from q55_freeze import digest
from q55_logic import solve
from q55b_generate import parse
from q59_fusion import ROOT
from q59_joint import design, reference
from q59_panel import check


def dump(folder, name, obj):
    (folder / (name + ".json")).write_text(
        json.dumps(obj, indent=2, allow_nan=False, sort_keys=True) + "\n"
    )


def change(x, y, samples):
    delta = x.astype(int) - y.astype(int)
    dist = delta.reshape(32, 8).mean(1)[samples].mean(1)
    return {
        "repairs": int((delta > 0).sum()),
        "harms": int((delta < 0).sum()),
        "change_pp": float(delta.mean() * 100),
        "interval_pp": (100 * np.quantile(dist, [0.025, 0.975])).tolist(),
    }


def endpoints(hit):
    c = hit.reshape(32, 2, 4)
    return {
        "hits": int(hit.sum()),
        "by_cell": c.sum((0, 1)).tolist(),
        "both": int(c.all(1).sum()),
        "complete_blocks": int(c.all((1, 2)).sum()),
    }


def recorded(root):
    for file, seal, key in (
        ("panel", "audit", "sha256"),
        ("lists", "rank", "lists"),
        ("rank", "capture", "rank"),
        ("capture", "head", "capture"),
        ("head", "cycle-lock", "head"),
        ("capture", "cycle-lock", "capture"),
        ("rank", "cycle-lock", "rank"),
        ("routes", "cycle-lock", "routes"),
        ("probe-lock", "cycle-lock", "probe-lock"),
        ("selected", "cycle-lock", "selected"),
        ("cycle-lock", "delivery-lock", "cycle"),
        ("received", "delivery-lock", "received"),
    ):
        require(
            sha(root / (file + ".json")) == load(root / (seal + ".json"))[key],
            "changed " + file,
        )
    rows = load(root / "panel.json")
    check(rows)
    choices = load(root / "selected.json")
    returned = load(root / "received.json")
    routes = load(root / "routes.json")
    ids = [digest(r["text"]) for r in rows]
    require(
        len(ids) == len(choices) == 256 and set(ids) == set(choices) == set(routes),
        "coverage",
    )
    require(
        {s for picks in choices.values() for s in picks.values()} == set(returned),
        "missing return",
    )
    require(
        len(returned) == load(root / "cycle-lock.json")["unique"],
        "changed return inventory",
    )
    arms = sorted(choices[ids[0]])
    require(all(sorted(choices[k]) == arms for k in ids), "different readers")
    return rows, [choices[k] for k in ids], returned, arms


def evaluate(root):
    rows, choices, returned, arms = recorded(root)
    truth = [r["gold"] for r in rows]
    out = {}
    hits = {}

    def actors(f):
        return f["actor"], f["recipient"]

    for arm in arms:
        texts = [c[arm] for c in choices]
        chosen = list(map(parse, texts))
        back = [parse(returned[t]["text"]) for t in texts]
        require(all(chosen) and all(back), "invalid caption")
        role = np.array(
            [actors(a) == actors(b) for a, b in zip(chosen, truth, strict=True)]
        )
        fact = np.array([a == b for a, b in zip(chosen, truth, strict=True)])
        hits[arm] = {"role": role, "fact": fact}
        delivery = Counter()
        for i, t in enumerate(texts):
            delivery.update(
                same_string=t == returned[t]["text"],
                same_frame=chosen[i] == back[i],
                returned_correct=truth[i] == back[i],
                persisted_wrong=chosen[i] == back[i] != truth[i],
            )
            for bit, label, key in (
                (2, "supported", "voice_support"),
                (4, "unknown", "reverse_unknown"),
            ):
                if not i & bit:
                    ok = solve([chosen[i]], chosen[i ^ bit])["prediction"] == label
                    delivery[key] += int(ok)
                    delivery[key + "_both_correct"] += int(
                        ok and fact[i] and fact[i ^ bit]
                    )
        out[arm] = {
            "role": endpoints(role),
            "fact": endpoints(fact),
            "return": dict(delivery),
        }
    draws = np.random.default_rng(59001).integers(32, size=(20000, 32))
    contrasts = {}
    for a, bs in (
        ("pair_two", ("pair_native",)),
        ("pair_four", ("pair_native",)),
        ("fusion", ("q56", "projected", "native_fusion", "gain_fusion", "relative")),
        ("q56_fusion", ("q56", "q56_native_fusion", "q56_gain_fusion")),
        ("linear", ("q56", "projected", "relative")),
        ("interaction", ("q56", "projected", "linear", "relative")),
        ("interaction_lens", ("interaction", "q56")),
        ("omit_dyad", ("interaction", "q56")),
    ):
        for b in bs:
            contrasts[a + "__" + b] = {
                key: change(hits[a][key], hits[b][key], draws)
                for key in ("role", "fact")
            }
    return {
        "arms": out,
        "comparisons": contrasts,
        "unique": len(returned),
        "unique_exact": sum(t == r["text"] for t, r in returned.items()),
        "unique_frame": sum(parse(t) == parse(r["text"]) for t, r in returned.items()),
    }


def bridge(root):
    """Post-lock sensitivity, never train or select with catalogue identities.

    Transplant only direction errors. Each positive cube supplies four cyclic
    allocations of the four wordings to three slots, using a common event.
    Use a given slot's actual direction to locate its corresponding test row.
    """
    rows, choices, _, _ = recorded(root)
    # Reduce the 11,664 cases to frequencies indexed by true bits and error mask.
    hist = Counter(
        (
            tuple(x % 2 for x in row[:3]),
            tuple(x // 2 for x in row[:3]),
            0 in row[3:],
            3 in row[3:],
        )
        for row in design()
    )
    table = {}
    for bits, mask in itertools.product(itertools.product((0, 1), repeat=3), repeat=2):
        count = Counter()
        for (roles, sites, n, s), freq in hist.items():
            if bits != roles:
                continue
            facts = tuple(2 * p + b for p, b in zip(sites, bits, strict=True))
            changed = tuple(x ^ z for x, z in zip(facts, mask, strict=True))
            old = reference(facts, n, s)
            new = reference(changed, n, s)
            possible = old[0] in ("supported", "unknown")
            count.update(
                cases=freq,
                possible=freq * possible,
                verdict=freq * (old[0] != new[0]),
                joint=freq * (old[2] != new[2]),
                false_exclusion=freq
                * (possible and new[0] in ("inconsistent", "contradicted")),
            )
        table[bits, mask] = count
    out = {}
    for arm in (
        "q56",
        "projected",
        "relative",
        "fusion",
        "linear",
        "interaction",
        "interaction_lens",
    ):
        total = Counter()
        for j in range(0, len(rows), 8):
            if rows[j]["gold"]["negative"]:
                continue
            flips = []
            for i in range(j, j + 8):
                gold = rows[i]["gold"]
                picked = parse(choices[i][arm])
                require(
                    {picked["actor"], picked["recipient"]}
                    == {gold["actor"], gold["recipient"]},
                    "missing roles",
                )
                flips.append(int(gold["actor"] != picked["actor"]))
            for bits in itertools.product((0, 1), repeat=3):
                for offset in range(4):
                    mask = tuple(
                        flips[4 * b + (offset + i) % 4] for i, b in enumerate(bits)
                    )
                    total.update(table[bits, mask])
        out[arm] = dict(total)
    return out


if __name__ == "__main__":
    dump(ROOT, "results", evaluate(ROOT))
    dump(ROOT, "bridge", bridge(ROOT))
