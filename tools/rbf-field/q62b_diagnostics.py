"""Descriptive replays and matched interventions. Never used to choose a winner."""

from collections import Counter, defaultdict

import numpy as np
from q53_data import load
from q55_freeze import digest
from q55b_generate import Generator
from q57_cache import stream
from q61_run import Frozen
from q61_sources import carrier
from q62_context import fit
from q62_events import decode_scoped
from q62_fusion import Fusion
from q62_identity import relation, relation_model
from q62_placement import read as placement_menus
from q62_reference import ROOT
from q62_score import frame, read, roles, source


def retrospective(weights, folder):
    """Revisit development rows with the fixed follow-up. No significance claims."""
    src, _ = stream(folder, "source")
    bank, _ = stream(folder, "feedback")
    menus, _ = read(folder)
    gate = np.load(folder / "placement/q62-presence.npy", allow_pickle=False)
    reader = Fusion(weights, folder / "q62.npz", gate)
    choices = {}
    for t, x in src.items():
        k = digest(t)
        menu = menus[k]
        options = [{"text": c, "frame": frame(c)} for c in menu]
        g = {"route": "event", "options": options}
        v = np.stack([bank[c] for c in menu])
        choices[k] = reader.select(x, g, v)["index"]
    local = relation_model()
    generator = Generator(weights)
    context = fit()
    cache = Frozen(src | bank)
    cuts = load(ROOT / "cuts.json")
    for r in load(ROOT / "reports.json"):
        t = r["text"]
        result = decode_scoped(
            t, context, generator, cache, reader, identity_model=local
        )
        expected = cuts[digest(t)]["joint"]["mentions"]
        if result["verified"] or result["identity"] != relation(local, t, expected):
            raise ValueError("live identity")
        for m, a in zip(result["mentions"], expected, strict=True):
            k = digest(carrier(t, *a["span"]))
            if (
                m["span"] != a["span"]
                or m["scope"] != a["scope"]
                or m["verified"]
                or m["options"] != menus[k]
                or m["index"] != choices[k]
            ):
                raise ValueError("scoped-local mismatch")
    return choices


def revisit(choices):
    menus, picks = read(ROOT)
    if choices.keys() != menus.keys():
        raise ValueError("coverage")
    totals = defaultdict(Counter)
    for row in load(ROOT / "panel.json"):
        k = digest(row["text"])
        m = frame(menus[k][choices[k]])
        g = row["gold"]
        c = totals[
            row["panel"] + ("_clean" if row["noise"] == "clean" else "_competing")
        ]
        c["n"] += 1
        c["fact"] += m == g
        c["direction"] += roles(m) == roles(g)
        c["polarity"] += m["negative"] == g["negative"]
        c["verb"] += m["verb"] == g["verb"]
    joint = load(ROOT / "cuts.json")
    rows = load(ROOT / "reports.json")
    local = relation_model()
    for r in rows:
        t = r["text"]
        m = joint[digest(t)]["joint"]
        m["identity"] = relation(local, t, m["mentions"])
    by_reader = {}
    for name, ix in (
        ("q62", picks),
        ("fusion", {k: dict(v, q62_13=choices[k]) for k, v in picks.items()}),
    ):
        result = source(rows, joint, menus, ix)
        by_reader[name] = result["joint_q62"]
        by_reader["q56"] = result["joint_q56"]
    return {"vector": dict(totals), "local_identity": by_reader}


def contrasts():
    """Paired role reversals, clean and competing, plus the change from one adverb."""
    rows = {}
    results = {}
    for name in ("placement", "modifier"):
        path = ROOT / name
        menus = placement_menus(path)
        picks = load(path / "picks.json")
        panel = load(path / "panel.json")
        data = []
        groups = defaultdict(list)
        for r in panel:
            g = r["gold"]
            k = digest(r["text"])
            p = {
                m: frame(menus[k][picks[k][m]])
                for m in ("q56", "matched", "q62", "fusion")
            }
            groups[
                (
                    r["panel"],
                    r["noise"],
                    r["block"],
                    r["style"],
                    g["verb"],
                    g["count"],
                    g["item"],
                    g["negative"],
                )
            ].append((g, p))
            data.append((r, g in [frame(c) for c in menus[k]], p))
        rows[name] = data
        stats = defaultdict(Counter)
        for key, pair in groups.items():
            (a, left), (b, right) = pair
            if roles(a) != roles(b)[::-1]:
                raise ValueError("role matching")
            c = stats[key[0]]
            c["pairs"] += 1
            for mode in left:
                c[mode + "_roles"] += roles(left[mode]) == roles(a) and roles(
                    right[mode]
                ) == roles(b)
                c[mode + "_facts"] += left[mode] == a and right[mode] == b
        results[name] = dict(stats)
    changes = defaultdict(Counter)
    for (r, av, p), (s, bv, q) in zip(rows["placement"], rows["modifier"], strict=True):
        if dict(s, text=s["text"].replace("actually ", "")) != r:
            raise ValueError("not a word pair")
        c = changes[r["panel"]]
        c["availability_gain"] += bv and not av
        c["availability_loss"] += av and not bv
        for m, f in p.items():
            c[m + "_changed"] += f != q[m]
            c[m + "_repairs"] += q[m] == r["gold"] != f
            c[m + "_losses"] += f == r["gold"] != q[m]
    results["changes"] = dict(changes)
    return results
