"""Post hoc receiver diagnostic. Test one extra proposal without paying for its key."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55b_generate import parse
from q66d_residual import (
    REFS,
    ROOT,
    ROWS,
    TOL,
    TRIAL,
    VERBS,
    add,
    bank,
    initial,
    pick,
    rank,
    save_private,
    setup,
)
from q66d_residual_score import SENDER_FILE, receipts, replay, target


def selections(base, root):
    if sha(root / SENDER_FILE) != load(root / "residual.json")["trace_sha256"]:
        raise ValueError("wrong trace")
    with np.load(base / "extension/residual-trace.npz", allow_pickle=False) as z:
        t = dict(z)
    if receipts(t) != load(root / SENDER_FILE):
        raise ValueError("sender mismatch")
    return [replay(t, i, pair) for i, pair in enumerate(initial())]


def receiver(query, back, key, state):
    """The returned caption supplies the verb origin. No sender frame is an input."""
    vec = unit(query)[0] - unit(key)[0]
    if np.linalg.norm(vec) < TOL:
        return None
    return rank(state, "residual", vec, VERBS.index(parse(back)["verb"]))


def generate(base, root, rows):
    for name, digest in load(root / "residual-inputs.json")[
        "vectors_and_order"
    ].items():
        if sha(base / name) != digest:
            raise ValueError("cache drift")
    b = bank(base)
    for tag in ("refs", "edits"):
        add(b, base / "extension", tag)
    state = setup([b[t] for t in REFS])
    # No candidate is selected by cache membership. Missing returns keep Q55b.
    shape = (len(ROWS), len(rows[0]))
    angles = np.zeros((*shape, len(VERBS)))
    status = np.zeros(shape, dtype=int)
    for i, row in enumerate(rows):
        for h, (choice, _) in enumerate(row.values()):
            _, source, back = choice
            if back and back not in b:
                status[i, h] = -1
            elif back:
                scores = receiver(b[source], back, b[back], state)
                if scores is None:
                    status[i, h] = 1
                else:
                    status[i, h] = 2
                    angles[i, h] = scores
    return {"arms": np.array(list(rows[0])), "status": status, "angles": angles}


def private_score(rows, data, root):
    arms = data["arms"].tolist()
    status = data["status"]
    angles = data["angles"]
    if (
        arms != list(rows[0])
        or status.shape != (len(rows), len(arms))
        or angles.shape != (*status.shape, len(VERBS))
        or not np.isfinite(angles).all()
        or np.max(abs(angles)) > 1
    ):
        raise ValueError("invalid receiver trace")
    labels = load(TRIAL / "reports-gold.json") + load(TRIAL / "open-gold.json")
    totals = defaultdict(lambda: defaultdict(Counter))
    for i, row in enumerate(rows):
        label = labels[ROWS[i]]
        gold = target(label)
        for h, arm in enumerate(arms):
            (sender, _, back), _ = row[arm]
            f = parse(back)
            s = status[i, h]
            a = angles[i, h]
            if s not in (-1, 0, 1, 2) or bool(f) != (s != 0) or (s != 2 and a.any()):
                raise ValueError("bad status")
            option = f
            if s == 2:
                old = VERBS.index(f["verb"])
                if a[old] != 0:
                    raise ValueError("bad verb origin")
                option = {**f, "verb": VERBS[pick(a, {old}, 1)[0]]}
            c = Counter(
                n=1,
                missing_key=int(s == -1),
                stopped=int(s == 1),
                proposals=int(s == 2),
                original=int(f == gold),
                forced=int(option == gold),
                offered=int(f == gold or option == gold),
                offered_sender=int(bool(sender and sender in (f, option))),
                saved_right=int(sender == gold and gold in (f, option)),
                preserved_wrong=int(
                    bool(sender and sender != gold and sender in (f, option))
                ),
                correct_verb_offered=int(
                    bool(f and gold["verb"] in (f["verb"], option["verb"]))
                ),
            )
            for key in ("all", label["kind"]):
                totals[key][arm].update(c)
    return {"sender_sha256": sha(root / SENDER_FILE), "totals": totals}


def check_aggregates(root=ROOT):
    """Public arithmetic checks only. Per-report judgments remain private."""
    result = load(root / "residual-receiver.json")
    sender = load(root / "residual.json")
    if (
        result["sender_sha256"] != sha(root / SENDER_FILE)
        or sender["trace_sha256"] != result["sender_sha256"]
    ):
        raise ValueError("sender fingerprint")
    totals = result["totals"]
    for arm, c in totals["all"].items():
        if sum(
            (Counter(block[arm]) for group, block in totals.items() if group != "all"),
            Counter(),
        ) != Counter(c):
            raise ValueError("group totals")
        baseline = sender["totals"]["all"][arm]
        if (
            c["original"] != baseline["returned"]
            or c["n"] != baseline["n"]
            or c["missing_key"]
            + c["stopped"]
            + c["proposals"]
            + baseline["returned_missing"]
            != c["n"]
        ):
            raise ValueError("inconsistent delivery totals")
    for block in totals.values():
        for c in block.values():
            if (
                not 0 <= c["forced"] <= c["offered"] <= c["n"]
                or not 0 <= c["original"] <= c["offered"]
                or c["saved_right"] + c["preserved_wrong"] != c["offered_sender"]
            ):
                raise ValueError("receiver count mismatch")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path)
    p.add_argument("--write", type=Path)
    args = p.parse_args()
    root = args.write or ROOT
    if args.base:
        rows = selections(args.base, root)
        data = generate(args.base, root, rows)
        path = args.base / "extension/residual-receiver.npz"
        result = private_score(rows, data, root)
        if args.write:
            save_private(path, data)
            save(root / "residual-receiver.json", result)
        else:
            if result != load(root / "residual-receiver.json"):
                raise ValueError("private receiver mismatch")
            if path.is_file():
                with np.load(path, allow_pickle=False) as z:
                    for k, v in data.items():
                        if k == "angles":
                            np.testing.assert_allclose(v, z[k], rtol=0, atol=TOL)
                        else:
                            np.testing.assert_array_equal(v, z[k])
    elif args.write:
        p.error("--write requires --base")
    else:
        print("Receiver checks cover aggregate arithmetic only.")
    result = check_aggregates(root)
    for g in ("all", "verbs"):
        print(g, result["totals"][g]["residual1"])
