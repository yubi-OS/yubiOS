"""Sequential freezes. Run predict, paid, then back. No outcome table in these stages."""

from pathlib import Path
from functools import lru_cache
import re, sys
import numpy as np
from q47_data import OPEN, N, TOTAL
from q47_model import D, REF, HEADS, features, scores, choose
from q46_model import bank, matrix, historical, OUT, load, restore, forecast
from q46_freeze import simple
from q45_policy import read, acquire
from q45_data import save, digest, receipt
from q45_freeze import Source
from passive_freeze import checked_scores


def roots(i):
    return Path("fresh", str(i)), Path("hold47", str(i))


def verify(manifest):
    for f, h in manifest.items():
        if digest(Path(f)) != h:
            raise ValueError(f)


def hashes(files):
    return {str(p): digest(p) for p in sorted(files)}


def policy(model, k, lock, i):
    f = features(model, k)
    for a, b in zip(f.values(), features(model, k[:, [2, 3, 0, 1]]).values()):
        np.testing.assert_allclose(a, b, atol=1e-10, rtol=1e-9)
    g, p, c = scores(restore(lock["weights"]), f)
    old = restore(load(OUT / "lock.json")["policy"])
    q46 = 1 - forecast(model, k, old)[0][:, :, 3].argmax(1)
    rules = {key: choose(a) for key, a in c.items()}
    rules.update(
        full=choose(p[:, :, 0]),
        rho=choose(p[:, :, 7:].min(2)),
        selected=choose(g, lock["threshold"]),
    )
    rules["shuffle"] = np.random.default_rng(474700 + i).permutation(rules["selected"])
    return dict(
        rules=rules,
        q46=q46,
        probs=p.round(7),
        gain=g.round(9),
        ablation={m: c[m].round(7) for m in ("geometry", "margin")},
    )


def predict(i, lock):
    w, _ = roots(i)
    model = historical(REF)
    k, ids = bank(w)
    result = policy(model, k, lock, i)
    # Query-only order is independent of every grammar decision.
    s = read(model, matrix(w, "queries"), k)[0]["native"]
    first = ids[s.argmax(1)]
    gap = np.diff(np.sort(s, axis=1)[:, -2:], axis=1).ravel()
    assert len(np.unique(gap)) == 96
    return dict(
        **result,
        ids=ids,
        first=first,
        fixed=np.argsort(-gap),
        uniform=np.random.default_rng(471700 + i).permutation(96),
        inclusion=0.5
    )


def render(i, t, g):
    w, _ = roots(i)
    texts = load(w / ("returns.json" if g < 2 else "alternate.json"))
    text = texts[2 * t + 1 - g % 2]
    return text


def parse(text, prefix, passive):
    if not text.startswith(prefix) or len(text.encode()) > 128:
        raise ValueError("opening or length")
    pattern = (
        r"([A-Z][a-z]+) was ([a-z]+) by ([A-Z][a-z]+)\."
        if passive
        else r"([A-Z][a-z]+) ([a-z]+) ([A-Z][a-z]+)\."
    )
    m = re.fullmatch(pattern, text[len(prefix) :])
    if not m:
        raise ValueError("roles")
    return list(m.groups()[::-1] if passive else m.groups())


def pay(i, plan):
    w, _ = roots(i)
    raw = np.fromfile(w / "queries.f32", "<f4").reshape(96, 1024)
    events = load(w / "bank.json")["events"]
    source = load(w / "source.json")
    first = np.array(plan["first"])
    ids = plan["ids"]
    data = {}
    for mode in ("fixed", "uniform"):
        src = Source(raw, source, events)
        rank = 1 - np.argsort(plan[mode]) / 96
        log = acquire(np.c_[first, first ^ 1], np.c_[rank + 2, rank], src.ask, 48)
        assert [j for j, t, r in log] == plan[mode][:48] and len(
            set(j for j, t, r in log)
        ) == 48
        sent = {}
        for j, (t, active, n) in src.sent.items():
            assert t == first[j] and active == receipt(events[t]) and n <= 8192
            rule = plan["rules"]["selected"][ids.index(t) // 2]
            text = render(i, t, rule)
            assert parse(text, OPEN[i >= N][rule // 2], rule % 2 == 0) == events[t]
            assert len(source[j]) == 1 and not source[j][0]["negative"]
            sent[j] = [t, rule, n, text]
        assert set(sent) == {j for j, t, r in log if r == "yes"}
        data[mode] = dict(log=log, sent=sent)
    return data


def axis(k):
    return k[:, :2].mean(1) - k[:, 2:].mean(1)


@lru_cache
def diagonal():
    # Diagonal bilinear ridge. Matched event differences from Q46 fit blocks only.
    z = []
    for i in range(6):
        w = Path("work", str(i))
        k, ids = bank(w)
        x = matrix(w, "returns").reshape(-1, 2, 1024)[ids].reshape(-1, 4, 1024)
        z.extend(
            (
                1000
                * (x - k.mean(1, keepdims=True))
                * axis(k)[:, None, :]
                * np.array([1, 1, -1, -1])[None, :, None]
            ).reshape(-1, 1024)
        )
    z = np.stack(z)
    return z.T @ np.linalg.solve(z @ z.T + np.eye(len(z)), np.ones(len(z)))


def receive(model, x, k):
    # Row-independent. No target, text, source, query, routing or expected direction.
    s = checked_scores(model, x, k)
    top = {r: v.argmax(1) for r, v in s.items()}
    e = s["mean"].reshape(len(x), -1, 2).max(2).argmax(1)
    dot = ((x - k.mean(1)[e]) * axis(k)[e]) @ diagonal()
    top["probe"] = 2 * e + (dot < 0)
    return top


def readback(i):
    w, h = roots(i)
    model = historical(REF)
    k, ids = bank(w)
    data = {}
    for name in ["returns", "alternate"] + (["extra"] if i >= N else []):
        assert digest(w / (name + ".json")) == digest(h / (name + ".json"))
        x = matrix(h, name)
        assert (h / (name + ".f32")).stat().st_size == len(x) * 4096
        a = receive(model, x, k)
        flip = receive(model, x[::-1], k[::-1][:, [2, 3, 0, 1]])
        for key, v in a.items():
            np.testing.assert_array_equal(v, 19 - flip[key][::-1])
        data[name] = {key: ids[v] for key, v in a.items()}
    return data


def run(stage):
    lock = load(D / "lock.json")
    verify(lock["inputs"])
    if stage == "predict":
        files = [
            p
            for i in range(TOTAL)
            for p in roots(i)[0].iterdir()
            if p.suffix in (".json", ".f32")
        ]
        save(D / "inputs.json", hashes(files))
        result = [predict(i, lock) for i in range(TOTAL)]
    else:
        verify(load(D / "inputs.json"))
        plans = load(D / "predict.json")
        if stage == "paid":
            result = [pay(i, p) for i, p in enumerate(plans)]
        elif stage == "back":
            files = [p for i in range(TOTAL) for p in roots(i)[1].glob("*.f32")]
            save(D / "returns.json", hashes(files))
            result = [readback(i) for i in range(TOTAL)]
        else:
            raise ValueError(stage)
    save(D / (stage + ".json"), [simple(r) for r in result])


if __name__ == "__main__":
    run(sys.argv[1])
