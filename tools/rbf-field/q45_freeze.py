"""Fit and select on development splits, then record predictions without test gold."""

import argparse, json, tempfile
from pathlib import Path
from functools import lru_cache
import numpy as np
from group_bank import training, archive
from group_attention import Memory, VIEWS
from group_math import trace, unit
from group_trace import chart, stability
from phase_reader import PhaseReader
from semantic_packet import pack, unpack, render
from grounded import fingerprint
from q45_data import save, digest, receipt, create
from q45_policy import (
    READERS,
    ORDERS,
    CUTS,
    PAIRS,
    read,
    describe,
    fit,
    estimate,
    pair,
    priority,
    acquire,
)

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/verification"
REPLIES = ("no", "yes", "unknown", "conflict")


def load(path):
    return json.loads(path.read_text())


def arrays(x):
    if isinstance(x, dict):
        return {k: arrays(v) for k, v in x.items()}
    return x.tolist() if isinstance(x, np.ndarray) else x


def answer(claims, triple):
    if not claims:
        return "unknown"
    try:
        render(claims)
    except ValueError:
        return "conflict"
    if len(claims) != 1:
        return "conflict"
    a = claims[0]
    return (
        "yes"
        if not a["negative"] and [a["actor"], a["verb"], a["patient"]] == list(triple)
        else "no"
    )


class Source:
    """Exact structured source fixture. The queue gets one verdict per request."""

    def __init__(self, rows, facts, events):
        self.rows = rows
        self.events = events
        self.records = [
            dict(vector_sha256=fingerprint(row), claims=claims, source=f"Q45-{i}")
            for i, (row, claims) in enumerate(zip(rows, facts, strict=True))
        ]
        self.sent = {}

    @lru_cache(maxsize=None)
    def ask(self, i, k):
        record = self.records[i]
        if record["vector_sha256"] != fingerprint(self.rows[i]):
            raise ValueError("binding")
        result = answer(record["claims"], self.events[k])
        if result == "yes":
            packet = pack(self.rows[i], record)
            x, ev, text = unpack(packet)
            if (
                text != receipt(self.events[k])
                or x.tobytes() != self.rows[i].tobytes()
                or ev != record
            ):
                raise ValueError("packet")
            self.sent[i] = [k, text, len(packet)]
        return result


def receiver(y, bank, visible):
    # This function has no source, sender score, expected ID or packet.
    keys = unit(bank[visible]).reshape(-1, 1024)
    top = (unit(y) @ keys.T).reshape(len(y), -1, 2).max(2)
    order = np.argsort(-top, axis=1)
    best = order[:, 0]
    gap = np.take_along_axis(top, order[:, :2], axis=1)
    ids = np.asarray(visible)[best // 2] * 2 + best % 2
    return np.where(gap[:, 0] - gap[:, 1] > 1e-10, ids, -1)


def panel(w, split, model):
    path = w / split
    bank = load(path.with_suffix(".bank"))
    visible = bank["visible"]

    def matrix(s):
        k = split + "-" + s
        texts = load(w / (k + ".json"))
        return texts, archive(w, k, texts)

    keys = matrix("keys")[1].reshape(60, 4, 1024)
    x = matrix("queries")[1]
    labels, y = matrix("returns")
    back = dict(zip(labels, receiver(y, keys, visible).tolist(), strict=True))
    scores, ch = read(model, x, keys)
    raw = np.fromfile(w / (split + "-queries.f32"), "<f4").reshape(-1, 1024)
    source = Source(raw, load(path.with_suffix(".source")), bank["events"])
    return dict(
        visible=visible,
        events=bank["events"],
        source=source,
        x=x,
        views=describe(scores, ch, visible),
        complete=describe(scores, ch, range(60)),
        back=back,
    )


def develop(p, gold):
    y = np.array([r["target"] for r in gold])
    available = np.mean([r["state"] not in ("unknown", "conflict") for r in gold])
    survival = np.mean(
        [p["back"][receipt(p["events"][k])] == k for k in y if k // 2 in p["visible"]]
    )
    return dict(
        available=float(available),
        survival=float(survival),
        fits={k: fit(z, y, p["visible"]) for k, z in p["views"].items()},
    )


def ladder(p, policy):
    source = p["source"]
    plans = {}
    logs = {}
    prob = {}
    full = {}
    for k, z in p["views"].items():
        f = p["complete"][k]
        full[k] = np.column_stack([f["first"], f["second"]]).tolist()
        for cut in CUTS:
            presence, q = estimate(z, policy["fits"][k], cut)
            if cut == "both":
                prob[k] = np.column_stack([presence, q]).round(7).tolist()
            for method in PAIRS if cut == "both" else ["learn"]:
                candidates, q2 = pair(z, q, method)
                name = ".".join((k, method, cut))
                plans[name] = candidates.tolist()
                for order in ORDERS if cut == "both" else ["yield"]:
                    v = priority(
                        z, q, q2, order, policy["available"], policy["survival"]
                    )
                    steps = acquire(candidates, v, source.ask, 2 * len(candidates))
                    # Row and answer in one integer. Candidate follows from visit count.
                    logs[name + "." + order] = [
                        4 * i + REPLIES.index(reply) for i, _, reply in steps
                    ]
    return dict(
        plans=plans,
        logs=logs,
        prob=prob,
        complete=full,
        back=p["back"],
        sent=source.sent,
    )


def select(frozen, gold):
    scores = {}
    for name, log in frozen["logs"].items():
        correct = 0
        for a in log[:240]:
            if a % 4 == 1:
                i = a // 4
                k, text, _ = frozen["sent"][i]
                correct += k == gold[i]["target"] == frozen["back"][text]
        scores[name] = correct

    def best(pool):
        return min(pool, key=lambda n: (-scores[n], n))

    simple = best(n for n in scores if ".learn." not in n and not n.endswith(".yield"))
    learned = best(n for n in scores if n.endswith(".both.yield"))
    return dict(simple=simple, learned=learned, calibration=scores)


def run(w, out, stage):
    out.mkdir(exist_ok=True, parents=True)
    # Check all prompt orders and source manifests, never open test.gold here.
    with tempfile.TemporaryDirectory() as temp:
        create(Path(temp))
        for path in Path(temp).iterdir():
            if path.name != "test.gold" and digest(path) != digest(w / path.name):
                raise ValueError(path.name)
    t = training(w.parent / "group")
    model = PhaseReader(t, True)
    if stage == "fit":
        a = panel(w, "fit", model)
        policy = develop(a, load(w / "fit.gold"))
        b = panel(w, "cal", model)
        cal = ladder(b, policy)
        lock = select(cal, load(w / "cal.gold"))
        save(out / "lock.json", dict(**lock, policy=arrays(policy)))
        save(w / "calibration.json", cal)
        print(lock["simple"], lock["learned"])
        return
    lock = load(out / "lock.json")

    def restore(x):
        return (
            {k: restore(v) for k, v in x.items()}
            if isinstance(x, dict)
            else np.array(x) if isinstance(x, list) else x
        )

    p = panel(w, "test", model)
    frozen = ladder(p, restore(lock["policy"]))
    save(out / "queue.json", frozen.pop("logs"))
    save(out / "offers.json", frozen)
    # Retrospective chart analysis on complete quartets never enters the policy.
    mem = Memory(t)
    x = p["x"]
    views = mem.views(x)
    stages = {k: trace(v) for k, v in zip(VIEWS, views)}
    stages["occupancy"] = trace(views[2] ** 2)
    st = dict(
        chart=chart(mem.ref, x, stages),
        stability=stability(mem, views[1]),
        stages=stages,
        massError=float(np.max(np.abs((views[2] ** 2).sum(1) - 1))),
    )
    save(out / "trace.json", st)
    print("Recorded", len(frozen["plans"]), "pair designs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["fit", "freeze"])
    parser.add_argument("work", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT)
    a = parser.parse_args()
    run(a.work, a.out, a.stage)
