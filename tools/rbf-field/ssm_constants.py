"""Offline G1–G4 experiments and replay. Never issue source certificates from similarity."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import ssm_codec
import ssm_golden_panel as panel
import ssm_phase_reader as reader
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import embeddings
from q55_freeze import digest

ROOT = panel.ROOT
PAIRS = [
    ("gold", "V"),
    ("gold", "D"),
    ("gold", "raw"),
    ("D_gold", "D"),
    ("V_gold", "V"),
    ("combined_gold", "combined"),
    ("quadratic", "raw"),
    ("phase", "V"),
]


def fixture():
    with TemporaryDirectory() as root:
        if panel.prepare(root) != load(ROOT / "design.json") or load(
            Path(root) / "panel.json"
        ) != load(ROOT / "panel.json"):
            raise ValueError("panel drift")


def fresh(path):
    fixture()
    blocks = list(panel.design())
    texts = sorted(
        (
            t
            for b in blocks
            for e in b["events"]
            for sentences in e.values()
            for t in sentences
        ),
        key=digest,
    )
    bank, manifest = embeddings(path, "gold", texts)
    for text, v in bank.items():
        s, x = ssm_codec.unpack(ssm_codec.pack(text, v))
        if s != text or x.tobytes() != v.tobytes():
            raise ValueError("source packet mismatch")
    result = {}
    for name, width in [("reference", 20), ("cleft", 8), ("entrant", 8), ("return", 2)]:
        rows = [bank[t] for b in blocks for e in b["events"] for t in e[name]]
        shape = {"reference": (20,), "return": (2,)}.get(name, (2, width // 2))
        result[name] = unit(rows).reshape(len(blocks), 3, *shape, 1024)
    return result, {"packets": len(bank), "batches": manifest}


def trace(data, fit):
    ref = data["reference"]
    # One fixed passive spelling per possible output. Receiver never sees the input probe.
    messages = reader.predict(ref, data["return"], fit)[0]
    traces = {}
    for key, q in data.items():
        if key in ("reference", "return"):
            continue
        preds, tests, res = reader.predict(ref, q, fit)
        traces[key] = {
            "shape": list(q.shape[:-1]),
            "residual": res,
            "checks": tests,
            "choice": {k: v.tolist() for k, v in preds.items()},
            "readback": {k: v.tolist() for k, v in messages.items()},
        }
    return traces


def paired(new, base, idx):
    z = new.astype(int) - base.astype(int)
    delta = z.reshape(len(new), -1).sum(1)
    interval = np.quantile(delta[idx].sum(1), [0.025, 0.975])
    return {
        "delta": int(z.sum()),
        "won": int((z > 0).sum()),
        "lost": int((z < 0).sum()),
        "interval": interval.tolist(),
    }


def summarize(t):
    n, e, d, v = t["shape"]
    if d != 2 or n < 1 or e < 1 or v < 1:
        raise ValueError("query layout")
    expected = np.broadcast_to(np.arange(2 * e).reshape(1, e, 2, 1), (n, e, 2, v))
    arms = {}
    pairs = {}
    for name, row in t["choice"].items():
        pred = np.array(row).reshape(expected.shape)
        received = np.array(t["readback"][name]).reshape(n, e * 2)
        for ids in (pred, received):
            if ids.dtype.kind not in "iu" or ids.min() < 0 or ids.max() >= 2 * e:
                raise ValueError("choice outside local bank")
        final = received[np.arange(n)[:, None, None, None], pred]
        hit = pred == expected
        same = pred == final
        both = hit.all(axis=2)
        pairs[name] = both
        arms[name] = dict(
            hits=int(hit.sum()),
            pairs=int(both.sum()),
            either=int(hit.any(2).sum()),
            reverses=int(((pred[:, :, 0] ^ 1) == pred[:, :, 1]).sum()),
            event=int((pred // 2 == expected // 2).sum()),
            returned=int((final == expected).sum()),
            both_returned=int((final == expected).all(2).sum()),
            stable=int(same.sum()),
            retained_errors=int((same & ~hit).sum()),
            block_pairs=both.sum((1, 2)).tolist(),
            by_slot=hit.sum((0, 1, 2)).tolist(),
            **t["checks"][name],
        )
    idx = np.random.default_rng(panel.SEED).integers(n, size=(20000, n))
    comparisons = {}
    for a, b in PAIRS:
        record = paired(pairs[a], pairs[b], idx)
        record["screen"] = bool(
            record["interval"][0] > 0
            and arms[a]["hits"] >= arms[b]["hits"]
            and not arms[a]["flip_fail"]
        )
        comparisons[a + "-" + b] = record
    return {
        "n": expected.size,
        "pair_n": expected.size // 2,
        "arms": arms,
        "contrasts": comparisons,
        "residual": t["residual"],
    }


def evaluate(traces):
    scores = {k: summarize(v) for k, v in traces.items()}
    screens = {
        k: all(s["contrasts"][k]["screen"] for s in scores.values())
        for k in scores["cleft"]["contrasts"]
    }
    return {"panels": scores, "both_screens": screens}


def compare(want, actual, name="result"):
    if (
        isinstance(want, dict)
        and isinstance(actual, dict)
        and want.keys() == actual.keys()
    ):
        for k in want:
            compare(want[k], actual[k], name + "." + k)
        return
    if isinstance(want, list) and isinstance(actual, list) and len(want) == len(actual):
        for i, (x, y) in enumerate(zip(want, actual, strict=True)):
            compare(x, y, f"{name}[{i}]")
        return
    if (
        isinstance(want, float)
        and isinstance(actual, (float, int))
        and np.isclose(want, actual, rtol=1e-9, atol=1e-10)
    ):
        return
    if want != actual:
        raise ValueError(f"{name} differs from the archived replay")


def orientation(data, fit):
    """Post-hoc cross-checks, one probe and the same keys indexed in two orders."""
    results = {}
    for panel_name in ("cleft", "entrant"):
        e, h = reader.retrieve(data["reference"], data[panel_name])
        normal = reader.scores(h, fit)
        swapped = reader.scores(h[:, reader.FLIP], fit)
        arms = {}
        for name in (
            "nearest",
            "gibbs",
            "V",
            "gold",
            "combined",
            "combined_gold",
            "quadratic",
        ):
            for alt in (False, True):
                margin = (normal[name] - swapped[name]) / 2 if alt else normal[name]
                choice = (2 * e + (margin < 0)).reshape(-1, 3, 2, 2, 2)
                hit = choice == np.arange(6).reshape(1, 3, 2, 1, 1)
                first = hit[:, :, 0]
                second = hit[:, :, 1]
                arms[name + ("_antisymmetric" if alt else "")] = {
                    "hits": int(hit.sum()),
                    "ties": int((margin == 0).sum()),
                    "fixed_position": int((first & second).sum()),
                    "fixed_roster": int((first & second[..., ::-1]).sum()),
                    "both_voices": int(hit.all(3).sum()),
                    "both_positions": int(hit.all(4).sum()),
                    "all_eight": int(hit.all((2, 3, 4)).sum()),
                }
        results[panel_name] = arms
    return results


def diagnose(path):
    """Allow one offline scenario at a time, with explicit scope and no verifier privilege."""
    from q59_joint import solve
    from ssm_incidence import pack, unpack, witnesses
    from ssm_recurrence import path as chain

    row = load(path)
    if not isinstance(row, dict):
        raise TypeError("expected a case object")
    if set(row) == {"path_scores", "beta"}:
        scores = row["path_scores"]
        if not isinstance(scores, list):
            raise ValueError("provide ordered adjacent rewards")
        return {
            "kind": "path",
            "verified": False,
            **chain(len(scores) + 1, scores, row["beta"]),
        }
    if set(row) == {"pilot_cards"}:
        answer, _, joint = solve(row["pilot_cards"])
        packet = pack(joint)
        if unpack(packet) != joint:
            raise ValueError("support changed")
        return {
            "kind": "Q59 pilot",
            "verified": False,
            "answer": answer,
            "labeled_masks": json.loads(packet),
            "minors": witnesses(joint),
        }
    if set(row) == {"block", "vector"}:
        i = row["block"]
        if type(i) is not int or not 0 <= i < len(panel.VERBS):
            raise ValueError("unknown predicate block")
        vec = path.parent / row["vector"]
        bank = path.parent / "reference.f32"
        if vec.stat().st_size != 4096:
            raise ValueError("supply one vector")
        if sha(bank) != load(ROOT / "references.json")[i]:
            raise ValueError("reference bank does not match the predicate")
        x = unit(np.fromfile(vec, "<f4"))
        ref = unit(np.fromfile(bank, "<f4").reshape(60, 1024)).reshape(1, 3, 20, 1024)
        e, h = reader.retrieve(ref, x[None])
        margins = reader.scores(h, load(ROOT / "fit.json"))
        events = list(panel.design())[i]["events"]
        return {
            "kind": "closed bank",
            "verified": False,
            "event": int(e[0]),
            "proposals": {
                k: {
                    "margin": float(m[0]),
                    "text": events[e[0]]["return"][int(m[0] < 0)],
                }
                for k, m in margins.items()
            },
        }
    raise ValueError("expected one path, six pilot cards or a vector and block")


def execute(q50=None, q63=None, gold=None, output=None):
    import ssm_incidence
    import ssm_information
    import ssm_phase_identities
    import ssm_recurrence

    def verify(name, value, field=None):
        # Canonicalize integer keys, arrays already exported as lists, and tuples.
        result = json.loads(json.dumps(value, allow_nan=False))
        if output is None:
            wanted = load(ROOT / (name + ".json"))
            compare(wanted if field is None else wanted[field], result, name)
        else:
            save(output / (name + ".json"), result)
        print(name, "passed" if output is None else "written")

    fixture()
    verify("incidence", ssm_incidence.run())
    verify("identities", ssm_phase_identities.run())
    info = ssm_information.run()
    recurrence = ssm_recurrence.run(q63)
    if q63:
        verify("information", {"public": info, "private": ssm_information.private(q63)})
        verify("recurrence", recurrence)
    else:
        verify("information", info, "public")
        previous = load(ROOT / "recurrence.json")
        del previous["embedding_prefixes"]
        compare(previous, json.loads(json.dumps(recurrence)), "recurrence")
        print("public recurrence passed")
    fit = load(ROOT / "fit.json")
    if q50 or gold:
        import ssm_phase_q50

        centered = load(ROOT / "centered.json")
    if q50:
        compare(fit, reader.fit(q50), "fit")
        historical = reader.retrospective(q50)
        compare(centered["model"], ssm_phase_q50.train(q50), "Q50 centered fit")
        compare(
            centered["archive"],
            ssm_phase_q50.run(historical, centered["model"]),
            "Q50 archive",
        )
        print("Centered Q50 historical replay passed")
        old = trace(historical, fit)
        verify("archive", {k: summarize(t) for k, t in old.items()})
    if gold:
        import ssm_phase_geometry
        import ssm_phase_joint

        data, receipt = fresh(gold)
        compare(
            centered["fresh"],
            ssm_phase_q50.run(data, centered["model"]),
            "Q50 new panels",
        )
        print("Centered Q50 fresh replay passed")
        verify("capture", receipt)
        traces = trace(data, fit)
        verify("predictions", traces)
        geometry = {
            k: ssm_phase_geometry.run(data["reference"], data[k]) for k in traces
        }
        verify("geometry", geometry)
        verify("orientation", orientation(data, fit))
        verify("joint", ssm_phase_joint.run(gold))
    else:
        traces = load(ROOT / "predictions.json")
    verify("directions", evaluate(traces))
    replay_secondary(traces)
    print("Roster and joint decision checks passed")


def replay_secondary(traces):
    """Re-pair public decisions. Check reported joint metrics from receiver indices."""
    from ssm_phase_joint import MASKS
    from ssm_phase_joint import evaluate as metrics

    observed = load(ROOT / "orientation.json")
    for key, t in traces.items():
        for name, arm in observed[key].items():
            if name.endswith("_antisymmetric"):
                continue
            x = np.array(t["choice"][name]).reshape(24, 3, 2, 2, 2)
            hit = x == np.arange(6).reshape(1, 3, 2, 1, 1)
            compare(
                arm["fixed_roster"],
                int((hit[:, :, 0] & hit[:, :, 1, :, ::-1]).sum()),
                name,
            )
            compare(arm["fixed_position"], int(hit.all(2).sum()), name)
    report = load(ROOT / "joint.json")
    compare(report["masks"], list(MASKS))
    for k in ("cosine", "centered"):
        a, b, r = np.asarray(report[k]["ids"])
        if (
            a.shape != (24, 7)
            or min(a.min(), b.min(), r.min()) < 0
            or max(a.max(), b.max(), r.max()) >= 7
        ):
            raise ValueError("joint choice outside bank")
        final = r[np.arange(len(a))[:, None], a]
        for name, v in zip(
            ("probe", "reordered", "receipt", "returned"), (a, b, r, final), strict=True
        ):
            compare(report[k][name], metrics(v), name)
        compare(report[k]["order_changes"], int((a != b).sum()), k)
        compare(
            report[k]["stable_wrong"],
            int(((a == final) & (a != np.arange(7))).sum()),
            k,
        )


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="ssm.py constants", description=__doc__, allow_abbrev=False
    )
    parser.add_argument(
        "--q50", type=Path, help="Q50 zip to refit readers and replay archived probes"
    )
    parser.add_argument(
        "--q63",
        type=Path,
        help="extracted Q63 inputs to recompute prefix and scoring controls",
    )
    parser.add_argument(
        "--fresh", type=Path, help="extracted G1–G4 inputs to recompute vector results"
    )
    parser.add_argument(
        "--case", type=Path, help="one offline case as described in constants/README.md"
    )
    args = parser.parse_args(argv)
    if args.case:
        if args.q50 or args.fresh or args.q63:
            parser.error("run a case separately from replay")
        try:
            print(json.dumps(diagnose(args.case), allow_nan=False))
        except (OSError, TypeError, ValueError, OverflowError) as exc:
            parser.error(str(exc))
        return 0
    execute(args.q50, args.q63, args.fresh)
    print(
        "G1-G4 public replay passed. Numerical inputs checked:",
        [k for k, v in vars(args).items() if v],
    )
    return 0
