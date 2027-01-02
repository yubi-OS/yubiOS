"""Export the sufficient geometry and join the sealed decisions for scoring.

Input order is the sorted source digest, independent of gold and grammar.
Original option indices are 0..8. Five new mirrors follow the original nine.
"""

import sys
from pathlib import Path

import numpy as np
from nexus_blind import mirror, prep
from q53_data import load, save, sha
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q56v_acquire import verify


def check_lock(root):
    lock = load(root / "rank.json")
    if lock["picks"] != sha(root / "picks.json") or lock["lists"] != sha(
        root / "lists.json"
    ):
        raise ValueError("unsealed readout")
    return lock


def capture(root, weights):
    lock = check_lock(root)
    src, groups, bank, meta = prep(root)
    if any(lock[k] != v for k, v in meta.items()):
        raise ValueError("cache drift")
    pole = unit(verify(weights).mean)[0]
    picks = load(root / "picks.json")
    observations = []
    grams = []
    for t, x in src.items():
        k = digest(t)
        g = groups[k]
        p = picks[k]
        if g["route"] != "event":
            observations.append({"key": k, "route": g["route"]})
            continue
        opts = g["options"]
        extra = mirror(g)[1:]
        names = [o["text"] for o in opts] + extra
        points = unit(np.stack([x] + [bank[s] for s in names]))
        basis = np.vstack((points, pole))
        G = basis @ basis.T
        if G.shape != (16, 16) or not np.allclose(
            G[0, 1:10], p["cos"], atol=1e-12, rtol=0
        ):
            raise ValueError("gram mismatch")
        # Preserve the score contribution of the signed head, including
        # a zero contribution if the original match was protected.
        offset = np.asarray(p["score"]) - np.asarray(p["cos"])
        if not np.allclose(
            offset, np.where(np.arange(9) == 5, -offset[0], offset[0]), atol=1e-12
        ):
            raise ValueError("score decomposition")
        entry = {
            "key": k,
            "route": "event",
            "gram": len(grams),
            "offset": float(offset[0]),
            "choices": {
                a: p[a] for a in ("first", "cosine", "hard", "q56", "no_voice", "back")
            },
            "gap": p["gap"],
            "frames": [opts[j]["frame"] for j in (0, 5, 6, 7)],
        }
        observations.append(entry)
        grams.append(G[np.triu_indices(16)])
    save(root / "observations.json", observations)
    np.savez_compressed(root / "geometry.npz", upper=np.asarray(grams))
    save(
        root / "capture.json",
        {
            "rows": len(src),
            "events": len(grams),
            "pole": "Q56 reference mean",
            "rank": sha(root / "rank.json"),
            "observations": sha(root / "observations.json"),
            "matrix": sha(root / "geometry.npz"),
        },
    )


def join(root):
    check_lock(root)
    obs = load(root / "observations.json")
    if sha(root / "observations.json") != load(root / "capture.json")["observations"]:
        raise ValueError("changed observations")
    index = {digest(r["text"]): r for r in load(root / "panel.json")}
    if len(index) != len(obs) or set(index) != {o["key"] for o in obs}:
        raise ValueError("incomplete join")
    rows = []
    for o in obs:
        rec = index[o["key"]]
        r = {k: rec[k] for k in ("id", "panel", "group", "order", "voice")}
        row = rec["gold"]
        r.update(truth=int(row["actor"] < row["recipient"]), valid=False)
        if o["route"] == "event":
            f = o["frames"][0]
            r["valid"] = sorted([f["actor"], f["recipient"]]) == sorted(
                [row["actor"], row["recipient"]]
            )
            r["available"] = row in o["frames"]
            r["correct_frames"] = [
                j for j in range(9) if o["frames"][{5: 1, 6: 2, 7: 3}.get(j, 0)] == row
            ]
            if r["valid"]:
                bit = int(f["actor"] < f["recipient"])
                for a, j in o["choices"].items():
                    r["novoice" if a == "no_voice" else a] = bit ^ int(j == 5)
                r.update(gap=o["gap"])
        rows.append(r)
    picks = load(root / "picks.json")
    for r, o in zip(rows, obs, strict=True):
        if r["valid"]:
            scores = picks[o["key"]]["cos"]
            r["pair"] = r["first"] ^ int(scores[5] > scores[0])
    save(root / "rows.json", rows)


def delivered(root):
    from collections import Counter

    check_lock(root)
    receipt = load(root / "return-lock.json")
    if receipt["rank"] != sha(root / "rank.json") or receipt["received"] != sha(
        root / "received.json"
    ):
        raise ValueError("return lock")
    received = load(root / "received.json")
    panel = {digest(r["text"]): r for r in load(root / "panel.json")}
    groups = load(root / "proposals.json")
    picks = load(root / "picks.json")
    save(
        root / "selected.json",
        {k: g["options"][picks[k]["q56"]]["text"] for k, g in groups.items()},
    )
    results = {name: Counter() for name in ("primary", "factor")}
    for k, r in panel.items():
        base = groups[k]["options"][picks[k]["q56"]]
        out = received[k]
        frame = parse(out)
        before = base["frame"] == r["gold"]
        after = frame == r["gold"]
        results[r["panel"]].update(
            n=1,
            initial_facts=before,
            returned_facts=after,
            same_caption=out == base["text"],
            same_frame=frame == base["frame"],
            fixed_list_same=picks[k]["q56"] == picks[k]["back"],
            repeated_error=(not after and frame == base["frame"]),
            repaired=after and not before,
            harmed=before and not after,
        )
    save(root / "delivery.json", results)


if __name__ == "__main__":
    mode, path, *args = sys.argv[1:]
    {"capture": capture, "join": join, "delivered": delivered}[mode](
        Path(path), *map(Path, args)
    )
