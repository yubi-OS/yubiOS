"""Frozen Q66b pair controls on the earlier Q65e competing proposal panel."""

import argparse
import json
from collections import Counter
from functools import cache
from pathlib import Path

import numpy as np
import torch
from q53_data import load, sha
from q55_data import SIZE
from q55_freeze import digest
from q55b_generate import Generator, parse
from q61_run import Frozen
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_events import readback
from q64_run import menu, passive
from q64b_panel import accepted
from q65_delivery import orient
from q65_run import DEFAULT, Q65E
from q65d_guard_audit import inputs
from q65e_reader import Reader
from q66c_measure import FIELDS, TRIAL
from q66c_predicate import choose, train
from q66c_run import choose as select

OUTPUT = TRIAL.parent / "proposal-check.npz"


def feedback(kit, weights, menus, picks, caps, bank):
    """Recover the sealed feedback stream order, including source-only extras."""
    choices = load(kit / "choices.json")
    selected = {
        caps[menus[k][p[Q65E.arms.index(name)]]]
        for k, p in picks.items()
        if p
        for name in Q65E.returns
    }
    gen = AllVerbs(Generator(weights))
    back = {s: menu(gen, bank[s]) for s in sorted(selected)}
    extra = {t for m in back.values() for t in m}
    extra.update(t for s in selected for t in passive(parse(s)))
    cuts = load(kit / "cuts.json")
    for r in load(kit / "panel.json"):
        text = r["text"]
        for mention in accepted(cuts[digest(text)]["trace"]):
            sub = digest(carrier(text, *mention["span"]))
            if any(parse(caps[i]) == mention["frame"] for i in menus[sub]):
                extra.update(passive(mention["frame"]))
    needed = sorted(extra - bank.keys(), key=digest)
    if (
        len(needed) != choices["extra"]
        or digest("\n".join(needed)) != choices["extra_digest"]
    ):
        raise ValueError("return input drift")
    hashes = {
        line.split()[1]: line.split()[0]
        for line in (kit / "SHA256SUMS").read_text().splitlines()
    }
    for i in range(0, len(needed), SIZE):
        path = kit / "vectors" / f"extra{i}.f32"
        if sha(path) != hashes[f"vectors/extra{i}.f32"]:
            raise ValueError("feedback batch drift")
        v = np.fromfile(path, dtype="<f4").reshape(-1, 1024)
        bank.update(zip(needed[i : i + SIZE], v, strict=True))
    return back


def audit(kit, weights):
    torch.set_num_threads(1)
    training, models = train()
    rows, source, menus, caps, keys, picks = inputs(kit, Q65E)
    bank = dict(zip(caps, keys, strict=True))
    back = feedback(kit, weights, menus, picks, caps, bank)
    frozen = Frozen(bank)
    reader = Reader(weights, DEFAULT.root / "q65.npz")
    frames = cache(lambda j: parse(caps[j]))
    arms = ("teacher", "prefix", *models)
    selected = []
    panel = []
    offsets = []
    indices = []
    differences = 0
    for i, r in enumerate(rows):
        if r["type"] not in ("request", "agenda"):
            continue
        panel.append(r)
        k = digest(r["text"])
        m = menus[k]
        if not m:
            if picks[k]:
                raise ValueError("selection on missing menu")
            selected.append(dict.fromkeys(arms))
            continue
        n, w = [picks[k][Q65E.arms.index(a)] for a in ("nine", "q65e")]
        x = source[r["text"]]
        texts = [caps[j] for j in m]
        if select(x, texts[:9], reader, bank)[0] != n:
            raise ValueError("nine drift")
        teacher, cos = select(x, texts, reader, bank)
        if teacher != w:
            raise ValueError("teacher drift")
        d = cos - cos[w]
        chosen = choose(models, frames, m, n, w, d)
        if any(c not in (m[n], m[w]) for c in chosen.values()):
            raise ValueError("unexpected candidate")
        differences += frames(m[n])["verb"] != frames(m[w])["verb"]
        selected.append(chosen)
        offsets.append(d)
        indices.append([i, n, w])
    returns = {}
    feedback_rows = []
    feedback_offsets = []
    passive_gaps = []
    for key in sorted(
        {j for picks_by_arm in selected for j in picks_by_arm.values() if j is not None}
    ):
        s = caps[key]
        p = readback(frames(key), frozen)
        if not back[s]:
            raise ValueError("missing return")
        j, d = select(bank[s], back[s], reader, bank)
        returns[key] = (frames(key), orient(frames(key), p["actor"]), parse(back[s][j]))
        feedback_rows.append([key, j])
        passive_gaps.append(p["margin"])
        feedback_offsets.append(d - d[j])
    expected = load(Q65E.root / "delivery.json")["vector"]
    results = {}
    for arm in arms:
        groups = {}
        for row, pick in zip(panel, selected, strict=True):
            key = pick[arm]
            direct, received, final = returns.get(key, (None, None, None))
            old = returns.get(pick["teacher"], (None, None, None))[2]
            gold = row["facts"][0]
            family = row["type"]
            groups_here = [family + "_" + row["view"]]
            if row["view"] == "clean":
                groups_here.append("clean")
            else:
                groups_here.extend(
                    [
                        family,
                        "competitive",
                        "denied" if gold["negative"] else "positive",
                        "swapped" if row["flip"] else "original_roles",
                        "first" if row["before"] else "last",
                    ]
                )
            for group in groups_here:
                c = groups.setdefault(group, Counter())
                c.update(
                    n=1,
                    emitted=int(key is not None),
                    changed=int(key != pick["teacher"]),
                    exact=int(direct == gold),
                    g5_exact=int(received == gold),
                    second_exact=int(final == gold),
                    repaired=int(final == gold and old != gold),
                    harmed=int(final != gold and old == gold),
                )
                for field in FIELDS:
                    correct = final is not None and final[field] == gold[field]
                    prior = old is not None and old[field] == gold[field]
                    c[field] += int(correct)
                    c[field + "_harmed"] += int(prior and not correct)
                    c[field + "_repaired"] += int(not prior and correct)
        if arm in ("teacher", "prefix"):
            for name in ("request", "agenda", "request_clean", "agenda_clean"):
                ref = expected[name]["q65e" if arm == "teacher" else "nine"]
                if any(
                    groups[name][k] != ref[k]
                    for k in ("n", "emitted", "exact", "g5_exact", "second_exact")
                ):
                    raise ValueError("Q65e baseline drift")
        if groups["competitive"]["n"] != 1024 or groups["clean"]["n"] != 512:
            raise ValueError("panel drift")
        results[arm] = groups
    for groups in results.values():
        for name, c in groups.items():
            teacher = results["teacher"][name]
            if c["second_exact"] - teacher["second_exact"] != c["repaired"] - c[
                "harmed"
            ] or any(
                c[f] - teacher[f] != c[f + "_repaired"] - c[f + "_harmed"]
                for f in FIELDS
            ):
                raise ValueError("inconsistent repair accounting")
    summary = {"training": training, "different_verbs": differences, "arms": results}
    return {
        "summary": np.array(json.dumps(summary, sort_keys=True)),
        "positions": np.asarray(indices),
        "direct": np.asarray(offsets),
        "returns": np.asarray(feedback_rows),
        "feedback": np.asarray(feedback_offsets),
        "passive": np.asarray(passive_gaps),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = audit(args.kit, args.weights)
    if args.write:
        np.savez_compressed(OUTPUT, **result)
    else:
        with np.load(OUTPUT, allow_pickle=False) as saved:
            for k, x in result.items():
                if k in ("feedback", "direct", "passive"):
                    np.testing.assert_allclose(x, saved[k], rtol=0, atol=1e-12)
                else:
                    np.testing.assert_array_equal(x, saved[k])
    s = json.loads(result["summary"].item())
    for arm, r in s["arms"].items():
        print(arm, r["competitive"])
