"""Cross every possible pair with every predicate. New vocabulary and contexts."""

from pathlib import Path
import sys, json, itertools
import numpy as np
from group_bank import prompts, archive, data, TRAIN, TEST
from group_attention import Reader, decode, read
from group_audit import cluster
from review_bank import record

NAMES = ["Rhea", "Gavin", "Imani", "Felix", "Leona", "Bruno"]
VERBS = ["greeted", "followed", "praised", "questioned", "helped", "visited"]
CASES = [(a, v, b) for a, b in itertools.combinations(NAMES, 2) for v in VERBS]
EVENTS = [
    (x, VERBS[(i + 3 * j) % 6], NAMES[(i + 1 + j) % 6])
    for j in range(2)
    for i, x in enumerate(NAMES)
]
FRAMES = [
    "Just after sunset, {} outside the library.",
    "The witnesses agreed that {} during the festival.",
]


def sources():
    assert set(NAMES + VERBS).isdisjoint(set(sum(map(list, TRAIN + TEST), [])))
    out = dict(probe=prompts(EVENTS, FRAMES))
    for k, frame in [("grid", "{}."), ("sent", "The record states that {}.")]:
        rows = prompts(CASES, [frame])
        out[k + "a"] = rows[:180]
        out[k + "b"] = rows[180:]
    assert len(set(sum(out.values(), []))) == 816
    return out


def run(w, d):
    ss = sources()
    buf = {k: archive(w, k, v) for k, v in ss.items()}
    x = buf["probe"]
    B = np.vstack([buf["grida"], buf["gridb"]]).reshape(-1, 4, 1024)
    bank = dict(
        zip(
            ss["senta"] + ss["sentb"],
            np.vstack([buf["senta"], buf["sentb"]]),
            strict=True,
        )
    )
    target = {s: i // 2 for i, s in enumerate(ss["grida"] + ss["gridb"])}
    truth = np.tile([target[s] for s in prompts(EVENTS, ["{}."])], 2)
    result = dict(
        banks={k: record(w / (k + ".json"), True) for k in ss},
        truth=truth.tolist(),
        methods={},
    )
    T = data(w)[0]
    success = {}
    for mode in ("mean", "nearest", "relative", "plain"):
        r = Reader(T, mode == "plain")
        log = r.logits(x, B, mode)
        ids, v, m = decode(log, mode)
        p = read(r, x, B, CASES, mode)
        assert all(a["verified"] is False and a["text"] in bank for a in p)
        returned = np.stack([bank[a["text"]] for a in p])
        after = decode(r.logits(returned, B, mode), mode)[0]
        missing = log[np.arange(len(B))[None, :] != (truth // 2)[:, None]].reshape(
            len(x), -1, 4
        )
        offered, _, _ = decode(missing, mode)
        ok = ids == truth
        success[mode] = ok.astype(int)
        result["methods"][mode] = dict(
            ids=ids.tolist(),
            voice=v.tolist(),
            after=after.tolist(),
            missingOffers=int((offered >= 0).sum()),
            correct=int(ok.sum()),
            entityPair=int((ids // 12 == truth // 12).sum()),
            predicate=int((ids // 2 % 6 == truth // 2 % 6).sum()),
            reverse=int(((ids ^ 1) == truth).sum()),
            bothOrders=int(ok.reshape(2, 12, 2, 2).all(2).sum()),
            byFrame=ok.reshape(2, -1).sum(1).tolist(),
            roundtrip=int((after == truth).sum()),
        )
    result["meanMinus"] = {
        k: {i: j for i, j in cluster(success["mean"] - u).items() if i != "pair95"}
        for k, u in success.items()
        if k != "mean"
    }
    (d / "transfer.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    w = Path(sys.argv[1])
    if len(sys.argv) == 2:
        for k, v in sources().items():
            (w / (k + ".json")).write_text(json.dumps(v))
    else:
        run(w, Path(sys.argv[2]))
