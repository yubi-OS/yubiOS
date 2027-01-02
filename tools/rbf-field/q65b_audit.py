"""Audit Q65b hits without disclosing caption or vector inputs.

Each observation stores six exact-hit bits for zero feedback and, only where
available, six for cached feedback, in the order specified by ARMS. The
private replay rebuilds the bits directly from the sealed choices.
"""

from collections import Counter

from q53_data import load, save
from q55_freeze import digest
from q55b_generate import parse
from q64b_panel import accepted
from q65_panel import FAMILIES
from q65_recount import _paired
from q65_run import Q65B
from q65_score import groups
from q65b_feedback import ARMS, ROOT, archive, read


def hits(folder):
    captions, menu, available = archive(folder)
    have = set(available)
    picks = read("picks")
    frames = [parse(t) for t in captions]
    bits = {}
    for r in load(ROOT / "panel.json"):
        if len(r["facts"]) != 1:
            continue
        k = digest(r["text"])
        ids = menu[k]
        zero, cached, _ = picks[k]
        branches = [zero, cached] if have.issuperset(ids) else [zero]
        bits[r["id"]] = [
            [int(frames[ids[i]] == r["facts"][0]) for i in indices]
            if ids
            else [0] * len(ARMS)
            for indices in branches
        ]
    save(folder / "feedback-hits.json", bits)


def audit(folder):
    rows = load(folder / "panel.json")
    cuts = load(folder / "cuts.json")
    menu, available, picks = read("menu"), set(read("available")), read("picks")
    bits = load(folder / "feedback-hits.json")
    if bits.keys() != {r["id"] for r in rows if len(r["facts"]) == 1}:
        raise ValueError("changed hit inventory")
    for r in rows:
        if len(r["facts"]) != 1:
            continue
        k = digest(r["text"])
        obs = bits[r["id"]]
        ids = menu[k]
        if len(obs) != 1 + int(available.issuperset(ids)):
            raise ValueError("wrong cache eligibility")
        for cohort, hit in enumerate(obs):
            if len(hit) != len(ARMS) or not all(x in (0, 1) for x in hit):
                raise ValueError("invalid hits")
            choices = picks[k][cohort]
            if not ids:
                if any(hit) or choices:
                    raise ValueError("credited an abstention")
                continue
            by_choice = {}
            for j, y in zip(choices, hit, strict=True):
                if by_choice.setdefault(j, y) != y:
                    raise ValueError("one choice received contradictory scores")
    results = read("results")
    report = {}
    for name, rs in groups(rows, trial=Q65B):
        c = results["counts"][name]
        direct = [
            (
                [m["frame"] for m in accepted(cuts[digest(r["text"])]["trace"])],
                r["facts"],
            )
            for r in rs
        ]
        if (
            sum(a == b for a, b in direct) != c["source"]["direct"]
            or sum(bool(a) and not b for a, b in direct) != c["source"]["false_direct"]
        ):
            raise ValueError("source recount mismatch")
        if not all(len(r["facts"]) == 1 for r in rs):
            continue
        out = {}
        for tag, b, required in (
            ("all", 0, 1),
            ("cached", 1, 2),
            ("same_rows_zero", 0, 2),
        ):
            block = [
                (r, bits[r["id"]][b]) for r in rs if len(bits[r["id"]]) >= required
            ]
            stats = c[tag]
            if len(block) != stats.get("n", 0) or any(
                sum(v[j] for _, v in block) != stats.get(arm, 0)
                for j, arm in enumerate(ARMS)
            ):
                raise ValueError("exact recount mismatch")
            pairs = {}
            for base, arm in ((0, 2), (3, 5), (1, 2), (4, 5)):
                changes = [(r.get("block"), v[base], v[arm]) for r, v in block]
                margin = Counter(
                    n=len(changes),
                    repairs=sum(x < y for _, x, y in changes),
                    losses=sum(x > y for _, x, y in changes),
                )
                margin["gain"] = margin["repairs"] - margin["losses"]
                if name in FAMILIES and tag == "all":
                    stat = _paired(changes)
                    if stat["gain"] != margin["gain"]:
                        raise ValueError("gain drift")
                    margin["interval"] = stat["interval"]
                    margin["two_sided"] = stat["two_sided"]
                pairs[ARMS[arm] + "_vs_" + ARMS[base]] = dict(margin)
            out[tag] = pairs
        report[name] = out
    save(folder / "feedback-audit.json", report)
