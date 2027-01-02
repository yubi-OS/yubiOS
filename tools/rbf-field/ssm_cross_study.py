"""Held-out scoring for the seven G1–G4 transfer investigations."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import ssm_catalogue
import ssm_cross_fit as fit
import ssm_cross_independent as independent
import ssm_cross_language as language
import ssm_cross_vectors as vectors
import ssm_graph_recurrence
from q53_data import load, sha
from ssm_constants import compare
from ssm_cross_evidence import (
    describe,
    emitted,
    graph_scores,
    incidence,
    learned,
    posterior,
    reference,
    topology,
)
from ssm_cross_panel import ROOT, SEED, panel
from ssm_cross_route import SOURCES


def coordinates(packet, key):
    x = np.asarray(packet[key])
    return x[..., 0] + 1j * x[..., 1]


def trajectory(z, truth):
    stats = {}
    for j, name in enumerate(SOURCES):
        y = z[:, j]
        x = z[:, max(0, j - 1)]
        valid = (abs(x) > 0) & (abs(y) > 0)
        delta = np.angle(y[valid] * x[valid].conj())
        before = (x.real < 0) == truth
        after = (y.real < 0) == truth
        stats[name] = {
            "correct": int(after.sum()),
            "lost": int((before & ~after).sum()),
            "recovered": int((~before & after).sum()),
            "preserved_norm_reversals": int(
                sum((before != after) & valid & (abs(y) >= abs(x)))
            ),
            "ties_lost": int(sum((before != after) & (x.real == 0))),
            "absent_phase": int(sum(abs(y) == 0)),
            "mean_magnitude": float(abs(y).mean()),
            "ties": int((y.real == 0).sum()),
            "defined_steps": int(valid.sum()),
            "mean_abs_turn": float(abs(delta).mean()) if delta.size else None,
            "mean_cos_turn": float(np.cos(delta).mean()) if delta.size else None,
        }
    return stats


def screen(rows, scores, truth):
    """Resample paired whole predicate blocks, preserving repeated reports and styles."""
    out = {}
    for arm, value in scores.items():
        hit = (value < 0) == truth
        out[arm] = {"correct": int(hit.sum()), "ties": int(sum(value == 0))}
    if rows[0]["split"] == "prose":
        return out
    if any(
        a["block"] != b["block"]
        or a["scene"] != b["scene"]
        or a["style"] != b["style"]
        or (a["swap"], b["swap"]) != (0, 1)
        for a, b in zip(rows[::2], rows[1::2], strict=True)
    ):
        raise ValueError("unmatched reversal")
    if not np.all(truth.reshape(-1, 2, 5).sum(1) == 1):
        raise ValueError("swapped truth")
    predicates = [g[0]["verb"] for g in fit.groups(rows)]
    ix = np.random.default_rng(SEED).integers(
        len(predicates), size=(20000, len(predicates))
    )

    def wins(v):
        return ((v < 0) == truth).reshape(len(predicates), -1, 2, 5).all(2).sum((1, 2))

    adaptive = wins(scores["field_adaptive"])
    for arm, value in scores.items():
        pairs = wins(value)
        advantage = (adaptive - pairs)[ix].sum(1)
        out[arm].update(
            pairs=int(sum(pairs)),
            by_predicate=dict(zip(predicates, pairs.tolist(), strict=True)),
            adaptive_gain_95=np.quantile(advantage, [0.025, 0.975]).tolist(),
        )
    return out


def exclusion(row, packet, model, src, truth, cost, ref):
    """Apply identical margins and receiver banks to every evidence regime."""
    g = src.g
    eta = np.asarray(packet["scores"]["field_adaptive"])
    yback = coordinates(packet, "return").real < 0
    ix = np.arange(len(eta))
    reread = {}
    result = {}
    for arm, loss in [("groups", src.group), ("learned", src.loss), ("oracle", cost)]:
        for p in (0, 1, 2, 4, 8, "hard"):
            delta, w = posterior(g, eta, loss, p)
            choice = (delta < 0).astype(int)
            emitted_key = tuple(choice)
            if emitted_key not in reread:
                back = learned(emitted(row, choice), model)
                reread[emitted_key] = topology(ref, back.matrix), back.actor
            readback, roles = reread[emitted_key]
            weighted = incidence(g, w)
            rank = int(
                np.count_nonzero(np.linalg.svd(weighted, compute_uv=False) > 1e-10)
            )
            possible = incidence(g, loss == 0) > 0 if p == "hard" else np.ones_like(ref)
            structural = topology(ref, possible)
            returned = yback[ix, choice]
            correct = choice == truth
            result[f"{arm}_{p}"] = dict(
                **structural,
                journals=1,
                mentions=len(choice),
                **{f"rank_{rank}": 1},
                mass_bad=float(w[cost > 0].sum()),
                correct=int(correct.sum()),
                ties=int(sum(delta == 0)),
                all_roles=int(correct.all()),
                vector_back=int(sum(returned == truth)),
                flips=int(sum(returned != choice)),
                repairs=int(sum((returned == truth) & ~correct)),
                source_back=int(sum(roles == truth)),
                back_exact=readback["exact"],
                back_extra=readback["extra"],
                back_lost=readback["lost"],
            )
            if arm == "learned" and p == "hard":
                if not np.array_equal(choice, src.actor):
                    raise ValueError("source mask mismatch")
                trace = delta
    return result, trace


def score(rows, packets, model):
    feedback = Counter()
    scores = defaultdict(list)
    sweep = defaultdict(Counter)
    cells = defaultdict(Counter)
    graphs = Counter()
    checks = Counter()
    paths = []
    gold = []
    for r, packet in zip(rows, packets, strict=True):
        src = learned(r, model)
        truth = np.array([t[0] for t in r["facts"]])
        gold.extend(truth)
        cost, ref, denied = reference(r["facts"])
        graphs.update(graph_scores(src, ref, denied))
        result, decision = exclusion(r, packet, model, src, truth, cost, ref)
        for k, item in result.items():
            sweep[k].update(item)
        ix = np.arange(len(truth))
        actor = np.asarray(src.actor)
        z = coordinates(packet, "z")
        read = coordinates(packet, "return")
        # Additional diagnostic, same quantity and site parser, replace sender only.
        # Both canonical receipts are read independently, with no metadata.
        chosen = (read[ix, actor].real < 0).astype(int)
        facts = [
            [int(y), *fit.read_fields(r, t)]
            for y, t in zip(chosen, r["lines"], strict=True)
        ]
        _, rerendered, _ = reference(facts)
        feedback.update(topology(ref, rerendered))
        feedback.update(
            same_sender=int(np.sum((read[:, 0].real < 0) == (read[:, 1].real < 0))),
            both_correct=int(np.sum((read[:, 0].real >= 0) & (read[:, 1].real < 0))),
            both_reversed=int(np.sum((read[:, 0].real < 0) & (read[:, 1].real >= 0))),
        )
        paths.append(
            np.column_stack(
                [z, decision, coordinates(packet, "lex")[ix, actor], read[ix, actor]]
            )
        )
        for name, margin in dict(
            **packet["scores"], source=src.margin, receiver=read[ix, actor].real
        ).items():
            scores[name].extend(margin)
        for k, v in packet["check"].items():
            checks[k] = max(checks[k], v)
        hard = result["learned_hard"]
        for group in [
            f"graph_{r['scene']}",
            f"grammar_{r['style']}",
            f"{r['scene']}_{r['style']}",
        ]:
            cells[group].update(
                {
                    k: hard[k]
                    for k in [
                        "journals",
                        "mentions",
                        "exact",
                        "spectrum",
                        "collision",
                        "partitions",
                        "phi",
                        "rank1",
                        "contains_phi",
                        "links",
                        "lost",
                        "extra",
                        "correct",
                        "vector_back",
                    ]
                }
            )
            for arm in ("field_adaptive", "field_linear", "native_gibbs", "erased"):
                cells[group][arm] += int(
                    sum((np.asarray(packet["scores"][arm]) < 0) == truth)
                )
    truth = np.array(gold)
    arrays = {k: np.array(v) for k, v in scores.items()}
    paths = np.vstack(paths)
    if not np.array_equal(arrays["field_adaptive"], paths[:, 12].real):
        raise ValueError("trace mismatch")
    if not np.array_equal(arrays["field_adaptive"], -arrays["swap"]):
        raise ValueError("failed actor exchange")
    if not np.allclose(
        arrays["field_adaptive"], arrays["field_explicit"], rtol=1e-8, atol=1e-10
    ):
        raise ValueError("failed rotation expansion")
    return {
        "feedback": feedback,
        "screen": screen(rows, arrays, truth),
        "max_check": checks,
        "graphs": graphs,
        "stages": trajectory(paths, truth),
        "exclusion": sweep,
        "cells": cells,
    }


def audit(data, ind):
    for name, result in data.items():
        measures = ind[name]
        hard = result["exclusion"]["learned_hard"]
        for k, v in {
            "correct": "input_roles",
            "all_roles": "input_all_roles",
            "exact": "input_exact_labeled",
            "partitions": "input_exact_groups",
            "extra": "input_false_edges",
            "lost": "input_missing_edges",
            "source_back": "read_roles",
            "back_exact": "read_exact_labeled",
        }.items():
            if hard[k] != measures[v]:
                raise ValueError(f"independent {name} {k}")
        if result["graphs"]["pair_exact"] != measures["input_pairwise_exact_groups"]:
            raise ValueError("clique disagreement")
        if result["exclusion"]["oracle_hard"]["exact"] != measures["rows"]:
            raise ValueError("reference disagreement")


def public(rows, model):
    """Replay without numerical inputs. Limit comparisons to source-derived results."""
    archive = load(ROOT / "results.json")
    check = independent.run()
    compare(archive["independent"], check, "independent")
    audit(archive["held_out"], check)
    for s, values in archive["held_out"].items():
        graphs = Counter()
        total = Counter()
        for r in rows:
            if r["split"] != s:
                continue
            src = learned(r, model)
            _, ref, denied = reference(r["facts"])
            graphs.update(graph_scores(src, ref, denied))
            total.update(topology(ref, src.matrix))
            back = learned(emitted(r, src.actor), model)
            total.update(back_exact=int(np.array_equal(back.matrix, ref)))
        compare(values["graphs"], graphs, s)
        for k, n in total.items():
            compare(values["exclusion"]["learned_hard"][k], n, s + "." + k)
    return check


def study(raw=None):
    model = load(ROOT / "fit.json")
    capture = load(ROOT / "capture.json")
    if sha(ROOT / "fit.json") != capture["hash"] or fit.fixture() != capture["rows"]:
        raise ValueError("changed training or panel")
    rows = list(panel())
    train = [r for r in rows if r["split"] == "train"]
    compare(model["source"], language.train(train), "training")
    if raw is None:
        return public(rows, model["source"])
    _, (bank, batches) = fit.load_bank(raw)
    compare(capture["batches"], batches, "capture")
    compare(model, fit.fit(train, bank), "refit")
    packets = vectors.packets(rows, bank, model)
    data = {
        s: score([r for r in rows if r["split"] == s], p, model["source"])
        for s, p in packets.items()
    }
    check = independent.run()
    audit(data, check)
    criteria = {}
    for arm in ("field_linear", "native_gibbs", "field_real_gate"):
        criteria[arm] = all(
            r["screen"]["field_adaptive"]["correct"] >= r["screen"][arm]["correct"]
            and (s == "prose" or r["screen"][arm]["adaptive_gain_95"][0] > 0)
            for s, r in data.items()
        )
    return {
        "held_out": data,
        "independent": check,
        "screen": criteria,
        "passed": criteria["field_linear"] and criteria["native_gibbs"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="ssm.py transfer", description=__doc__, allow_abbrev=False
    )
    options = parser.add_mutually_exclusive_group()
    options.add_argument(
        "--raw", type=Path, help="Check frozen CLS inputs and refit before replay"
    )
    options.add_argument(
        "--case", type=Path, help="Read one registered source journal without a vector"
    )
    args = parser.parse_args(argv)
    if args.case:
        print(
            json.dumps(
                describe(load(args.case), load(ROOT / "fit.json")["source"]), indent=2
            )
        )
        return
    for name, fn in [
        ("catalogue", ssm_catalogue.run),
        ("graphs", ssm_graph_recurrence.run),
    ]:
        compare(
            load(ROOT / f"{name}.json"),
            json.loads(json.dumps(fn(), allow_nan=False)),
            name,
        )
        print(name, "passed")
    result = study(args.raw)
    if args.raw:
        compare(
            load(ROOT / "results.json"),
            json.loads(json.dumps(result, allow_nan=False)),
            "results",
        )
    else:
        print(
            "Source and independent enumeration passed. Use --raw for numerical stages."
        )
    print(
        "Transfer numerical replay passed"
        if args.raw
        else "Transfer public replay passed"
    )
