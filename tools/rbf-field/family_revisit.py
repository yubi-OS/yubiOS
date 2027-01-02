"""OMN-268. Offline Q17–19 family transfer, paid evidence and readback audit."""

import argparse
import json
from pathlib import Path

import acquisition as paid
import numpy as np
import q18_recheck as q18
import route
import selection as old
from scipy.stats import rankdata

ROOT = old.DATA / "revisit/family"
GROUPS = {
    "A": ["Action", "Event", "Organization"],
    "B": ["CreativeWork", "Intangible", "Place"],
}
FAMILIES = np.array(sorted(GROUPS["A"] + GROUPS["B"]))
CAPTIONS = [
    "This entry describes " + suffix + "."
    for suffix in (
        "an action",
        "a creative work",
        "an event",
        "an intangible concept",
        "an organization",
        "a place",
    )
]
FRAME_HASH = "45fa965398ab2c74024614e9c9a99957c8430ee785d4fc69ebae139910bc0fa8"
ARMS = ("native", "powered", "nearest", "plurality")


def fit_both(bank, labels, terms, archive):
    if len(set(terms)) != len(terms) or not np.array_equal(np.unique(labels), FAMILIES):
        raise ValueError("reference term or family collision")
    models = {}
    for key, train in GROUPS.items():
        use = np.flatnonzero(np.isin(labels, train))
        gaps = {}
        model = q18.train(bank[use], labels[use], [terms[i] for i in use], gaps)
        if model["families"] != train or len(use) != {"A": 124, "B": 280}[key]:
            raise ValueError("training partition changed")
        model["bank_indices"] = use.tolist()
        models[key] = model
        archive.update({f"{key}_{k}": v for k, v in gaps.items()})
    return models


def read(bank, labels, vectors, out, name):
    feats, menu, gaps = q18.evidence(bank, labels, FAMILIES, vectors)
    out.update({f"{name}_{k}": v for k, v in gaps.items()})
    return feats, menu


def score_menu(menu, logits):
    # One score per offered slot, including repeated families.
    slots = np.take_along_axis(logits, np.searchsorted(FAMILIES, menu), axis=1)
    return slots, menu[np.arange(len(menu)), slots.argmax(1)]


def choose(feats, menu, model, out, name):
    logits = ((feats - model["mean"]) / model["scale"]) @ model["weights"]
    out[name] = logits
    options = dict(zip(ARMS, menu.T, strict=True))
    options["pair"] = score_menu(menu[:, :2], logits)[1]
    slots, options["four"] = score_menu(menu, logits)
    return options, slots


def retain(menu, scores, fused, fused_scores):
    combined = np.column_stack([menu, fused])
    scores = np.column_stack([scores, fused_scores])
    slot = scores.argmax(1)
    return combined[np.arange(len(menu)), slot], slot


def shuffle_positions(hashes, n=8):
    """Exchange complete responses. Reject fixed points and repeated texts."""
    rng = np.random.default_rng(26819)
    seen = []
    hashes = np.asarray(hashes)
    for _ in range(10000):
        perm = rng.permutation(len(hashes))
        if np.all(hashes[perm] != hashes) and tuple(perm) not in seen:
            seen.append(tuple(perm))
            if len(seen) == n:
                return np.array(seen)
    raise ValueError("no sufficient distinct text derangements")


def purchases(rows, x, bank, labels):
    # Rebuild only the untrained Q19 queues. Do not load the old support model.
    manifest = old.load(paid.HERE / "manifest.json")
    if (
        manifest["queries_sha256"] != old.digest(paid.QUERIES.read_bytes())
        or manifest["examples_sha256"] != paid.EXAMPLES
    ):
        raise ValueError("source changed")
    eligible, index, hashes = [], {}, {}
    for i, (q, m) in enumerate(zip(rows, manifest["rows"], strict=True)):
        if q["id"] != m["id"] or q["blocks"][0] != m["block"]:
            raise ValueError("response misalignment")
        if "index" in m:
            if m["index"] != len(eligible):
                raise ValueError("response order changed")
            eligible.append(i)
            hashes[i] = m["sha256"]
            index[i] = m["index"]
    if len(eligible) != 159:
        raise ValueError("availability changed")
    ids = np.asarray(eligible)
    _, values, residual = paid.residuals(bank, labels, x)

    def ranks(a):
        return rankdata(a[ids]) / len(ids)

    priority = {
        "combined": (
            ranks((1 - values[:, :, 1]).mean(1)) + ranks(residual.mean((1, 2)))
        )
        / 2,
        "gap": ranks(-values[:, 0, 0]),
    }
    saved = old.load(paid.HERE / "queues.json")
    choices = {}
    for key, scores in priority.items():
        order = ids[np.argsort(-scores, kind="stable")]
        if [rows[i]["id"] for i in order] != saved[key]:
            raise ValueError("Q19 queue drift")
        choices[key] = (order[:44], order[:44])
    query = choices["combined"][0]
    for i, perm in enumerate(shuffle_positions([hashes[j] for j in query])):
        choices[f"shuffle{i}"] = (query, query[perm])
    e = paid.evidence_vectors()
    evidence = {}
    requests = {}
    for key, (q, response) in choices.items():
        pos = [index[j] for j in response]
        evidence[key] = paid.fuse(x[q], e[pos])
        requests[key] = {
            "query": q.tolist(),
            "response": response.tolist(),
            "context": pos,
        }
    return requests, evidence


def channels(bank, labels, out):
    raw = (ROOT / "frames.f32").read_bytes()
    if old.digest(raw) != FRAME_HASH:
        raise ValueError("changed caption channel")
    captions = old.checked_vectors(np.frombuffer(raw, dtype="<f4").reshape(-1, 1024), 6)
    _, mapping = read(bank, labels, captions, out, "frames")
    receipt = {
        "texts": CAPTIONS,
        "model": old.MODEL,
        "pooling": "cls",
        "encoding": "float32-le",
        "service": "Cloudflare Workers AI",
        "shape": [6, 1024],
        "sha256": FRAME_HASH,
        "sent": FAMILIES.tolist(),
        "returned": mapping[:, 0].tolist(),
    }
    return receipt, mapping[:, 0]


def changes(base, selected, truth):
    before, after = base == truth, selected == truth
    repair = int((~before & after).sum())
    harm = int((before & ~after).sum())
    assert repair - harm == int(after.sum()) - int(before.sum())
    return {"repair": repair, "harm": harm, "net": repair - harm}


def account(truth, offered, selected, returned):
    if not np.all((selected[:, None] == offered).any(axis=1)):
        raise ValueError("decision outside the available menu")
    reachable = (truth[:, None] == offered).any(axis=1)
    right = truth == selected
    faithful = returned == selected
    delivered = returned == truth
    corrupted = right & ~faithful
    accidental = delivered & ~right
    assert np.array_equal(delivered, (right & faithful) | accidental)
    assert (
        len(truth)
        == (~reachable).sum()
        + (reachable & ~right).sum()
        + corrupted.sum()
        + (right & faithful).sum()
    )
    return {
        "n": len(truth),
        "reachable": int(reachable.sum()),
        "selected": int(right.sum()),
        "faithful": int(faithful.sum()),
        "delivered": int(delivered.sum()),
        "preserved": int((right & faithful).sum()),
        "corrupted": int(corrupted.sum()),
        "accidental": int(accidental.sum()),
        "accidental_outside_menu": int((accidental & ~reachable).sum()),
        "faithful_error": int((~right & faithful).sum()),
    }


def historical_demo(bank, labels, archive):
    rows = old.load(route.DEMO / "examples.json")
    truth = np.asarray([r.get("label", "") for r in rows])
    labeled = truth != ""
    assert labeled.sum() == 12 and len(truth) == 15
    source = route.archived("source", [r["text"] for r in rows])
    feats, menu = read(bank, labels, source, archive, "demo")
    summary = {}
    choices = {"ids": [r["id"] for r in rows], "truth": truth.tolist()}
    historical = old.load(route.DEMO / "results.json")["demo"]["summary"]
    for col, key in enumerate(q18.CHARTS):
        vectors = route.archived(key, old.load(route.DEMO / f"{key}-text.json"))
        returned = read(bank, labels, vectors, archive, "demo_" + key)[1][:, col]
        selected = menu[:, col]
        choices[key] = {"selected": selected.tolist(), "returned": returned.tolist()}
        arm = account(
            truth[labeled], menu[labeled, :2], selected[labeled], returned[labeled]
        )
        arm["unlabeled_faithful"] = int(
            (selected[~labeled] == returned[~labeled]).sum()
        )
        assert arm["selected"] == historical["original"][key]["family_correct"]
        assert arm["delivered"] == historical[key][key]["family_correct"]
        assert arm["faithful"] == historical[key][key]["same_family"]
        summary[key] = arm
    return choices, summary, rows, source, (feats, menu)


def deliver(selected, mapping):
    return mapping[np.searchsorted(FAMILIES, selected)]


def compare_panel(truth, menu, choices, mapping):
    result = {}
    for arm, pick in choices.items():
        offered = (
            pick[:, None] if arm in ARMS else menu[:, :2] if arm == "pair" else menu
        )
        frame = account(truth, offered, pick, deliver(pick, mapping))
        frame["vs_native"] = changes(choices["native"], pick, truth)
        result[arm] = frame
    new = (menu == truth[:, None]).any(1) & ~(menu[:, :2] == truth[:, None]).any(1)
    result["four"]["vs_pair"] = changes(choices["pair"], choices["four"], truth)
    result["four"]["return_vs_pair"] = changes(
        deliver(choices["pair"], mapping), deliver(choices["four"], mapping), truth
    )
    result["four"]["new_reachable"] = int(new.sum())
    result["four"]["new_selected"] = int((new & (truth == choices["four"])).sum())
    return result


def after_buy(menu, old_choices, slots, q, fused, options, scores):
    if len(np.unique(q)) != len(q):
        raise ValueError("only one purchase per row")
    current = menu.copy()
    current[q] = fused
    reachable = np.column_stack([menu, current])
    picked, indices = retain(menu[q], slots[q], fused, scores)
    after = {}
    for name in ("native", "four", "retain"):
        before = old_choices["native" if name == "native" else "four"]
        sel = before.copy()
        sel[q] = picked if name == "retain" else options[name]
        offered = {"native": current[:, 0:1], "four": current, "retain": reachable}[
            name
        ]
        after[name] = (before, offered, sel)
    return after, indices


def compare_paid(truth, menu, after, mapping, paid_mask):
    report = {}
    k = int(paid_mask.sum())
    for name, (before, offered, pick) in after.items():
        frame = account(truth, offered, pick, deliver(pick, mapping))
        baseline = menu[:, :1] if name == "native" else menu
        start = (baseline == truth[:, None]).any(1)
        end = (offered == truth[:, None]).any(1)
        frame["new_reachable"] = int((~start & end).sum())
        frame["lost_reachable"] = int((start & ~end).sum())
        frame["new_selected"] = int((~start & (pick == truth)).sum())
        frame["paid"] = k
        frame["vs_unmodified"] = changes(before, pick, truth)
        frame["return_vs_unmodified"] = changes(
            deliver(before, mapping), deliver(pick, mapping), truth
        )
        before_preserved = (truth == before) & (before == deliver(before, mapping))
        frame["preserved_per_request"] = (
            (frame["preserved"] - int(before_preserved.sum())) / k if k else None
        )
        for target in ("vs_unmodified", "return_vs_unmodified"):
            effect = frame[target]
            effect["per_request"] = effect["net"] / k if k else None
        assert np.all(pick[~paid_mask] == before[~paid_mask])
        report[name] = frame
    report["retain"]["vs_fused"] = changes(after["four"][2], after["retain"][2], truth)
    return report


def predict_all(models, features, raw_fused, requests, logits):
    # No query truth or family assignment is needed to make any choice.
    all_choices = {}
    all_paid = {}
    for key, model in models.items():
        all_choices[key] = {}
        for panel, (feats, menu) in features.items():
            picks, slots = choose(feats, menu, model, logits, key + "_" + panel)
            all_choices[key][panel] = picks
            if panel != "properties":
                continue
            all_paid[key] = {}
            for name, (values, fused) in raw_fused.items():
                options, scores = choose(values, fused, model, logits, key + "_" + name)
                q = np.asarray(requests[name]["query"])
                after, indices = after_buy(
                    menu, picks, slots, q, fused, options, scores
                )
                all_paid[key][name] = (after, indices)
    return all_choices, all_paid


def splits(truth, model):
    held = ~np.isin(truth, model["families"])
    yield "full", np.ones(len(truth), dtype=bool)
    yield "held", held
    for family in FAMILIES:
        if family not in model["families"]:
            yield family, truth == family


def evaluate(
    models, panels, features, raw_fused, requests, mapping, selected, purchased
):
    summary = {}
    record = {
        "requests": requests,
        "fused_menu": {k: m.tolist() for k, (_, m) in raw_fused.items()},
    }
    for panel, (rows, _) in panels.items():
        truth = np.asarray([r.get("label", "") for r in rows])
        menu = features[panel][1]
        labeled = truth != ""
        data = {
            "ids": [r["id"] for r in rows],
            "truth": truth.tolist(),
            "menu": menu.tolist(),
        }
        record[panel] = data
        summary[panel] = {}
        for key, model in models.items():
            picks = selected[key][panel]
            data[key] = {arm: sel.tolist() for arm, sel in picks.items()}
            summary[panel][key] = {}
            for stratum, mask in splits(truth, model):
                keep = mask & labeled
                block = compare_panel(
                    truth[keep],
                    menu[keep],
                    {k: v[keep] for k, v in picks.items()},
                    mapping,
                )
                summary[panel][key][stratum] = block
            if panel == "demo":
                summary[panel][key]["unlabeled_faithful"] = {
                    k: int((p[~labeled] == deliver(p[~labeled], mapping)).sum())
                    for k, p in picks.items()
                }

    truth = np.asarray(record["properties"]["truth"])
    menu = features["properties"][1]
    for key, model in models.items():
        record[key] = {}
        summary["paid_" + key] = {}
        buys = purchased[key]
        for name, (after, indices) in buys.items():
            record[key][name] = dict(
                retention_slot=indices.tolist(),
                **{k: v[2].tolist() for k, v in after.items()},
            )
            bought = np.zeros(len(menu), dtype=bool)
            bought[requests[name]["query"]] = True
            block = {}
            for stratum, mask in splits(truth, model):
                filtered = {k: tuple(v[mask] for v in row) for k, row in after.items()}
                block[stratum] = compare_paid(
                    truth[mask], menu[mask], filtered, mapping, bought[mask]
                )
            summary["paid_" + key][name] = block
        summary["paid_" + key]["combined_vs_gap"] = {
            arm: changes(buys["gap"][0][arm][2], buys["combined"][0][arm][2], truth)
            for arm in ("native", "four", "retain")
        }
    return record, summary


def run():
    if not __debug__:
        raise RuntimeError("replay requires Python assertions")
    bank, labels, terms, field = old.datasets()
    store = {
        name: {}
        for name in (
            "fit",
            "field",
            "properties",
            "channels",
            "paired",
            "shuffle",
            "logits",
        )
    }
    models = fit_both(bank, labels, terms, store["fit"])
    receipt, mapping = channels(bank, labels, store["channels"])
    demo, returns, examples, source, demo_inputs = historical_demo(
        bank, labels, store["channels"]
    )
    panels = {"field": field, "properties": old.challenge(), "demo": (examples, source)}
    panel_inputs = {
        k: demo_inputs if k == "demo" else read(bank, labels, x, store[k], k)
        for k, (_, x) in panels.items()
    }
    requests, evidence = purchases(*panels["properties"], bank, labels)
    raw_fused = {
        k: read(
            bank,
            labels,
            x,
            store["shuffle" if k.startswith("shuffle") else "paired"],
            k,
        )
        for k, x in evidence.items()
    }
    picks, buys = predict_all(
        models, panel_inputs, raw_fused, requests, store["logits"]
    )
    record, summary = evaluate(
        models, panels, panel_inputs, raw_fused, requests, mapping, picks, buys
    )
    summary["generated"] = returns
    record["generated"] = demo
    record["channel"] = receipt
    record["reference_ids"] = terms
    record["reference_labels"] = labels.tolist()
    record["reference_sha256"] = old.digest(bank.tobytes())
    record["panel_sha256"] = {
        k: old.digest(x.tobytes()) for k, (_, x) in panels.items()
    }
    assert summary["paid_A"]["combined"]["full"]["native"]["vs_unmodified"]["net"] == 7
    return {"models": models, "choices": record, "summary": summary}, store


def save(out, files, store):
    out.mkdir(parents=True, exist_ok=False)
    for stem, doc in files.items():
        (out / f"{stem}.json").write_text(
            json.dumps(doc, separators=(",", ":"), allow_nan=False) + "\n",
            encoding="utf8",
        )
    for stem, arrays in store.items():
        np.savez_compressed(out / f"{stem}.npz", **arrays)


def verify(root, files, store):
    for stem, doc in files.items():
        saved = old.load(root / f"{stem}.json")
        if stem == "models":
            for group in GROUPS:
                for param in ("mean", "scale", "weights"):
                    np.testing.assert_allclose(
                        doc[group][param], saved[group][param], atol=1e-7, rtol=0
                    )
                    saved[group][param] = doc[group][param]
        if doc != saved:
            raise ValueError(f"replay mismatch: {stem}")
    for stem, arrays in store.items():
        with np.load(root / f"{stem}.npz", allow_pickle=False) as saved:
            if sorted(saved.files) != sorted(arrays):
                raise ValueError(f"array keys changed: {stem}")
            for k, v in arrays.items():
                if saved[k].shape != v.shape or not np.isfinite(saved[k]).all():
                    raise ValueError(f"invalid array: {stem}/{k}")
                np.testing.assert_allclose(
                    v, saved[k], atol=1e-6 if stem == "logits" else 1e-12, rtol=0
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="write new directory instead of checking archive"
    )
    args = parser.parse_args()
    result, arrays = run()
    if args.output:
        save(args.output, result, arrays)
    else:
        verify(ROOT, result, arrays)
    print(
        "Replayed Q17–19, two held-family fits, both queues, eight shuffles and two distinct readback tests."
    )
