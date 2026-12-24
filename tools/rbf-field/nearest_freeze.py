"""Isolated Q47 receiver validation. Never join readback to targets here."""

from pathlib import Path
import argparse
import numpy as np
from scipy.spatial.distance import cdist
from nearest_data import OUT, N, block, check
from passive_freeze import independently_score
from q45_data import save, digest, receipt
from q45_freeze import Source, load
from q45_policy import read
from q46_model import historical

READERS = ("nearest", "native", "phase")


def unit(x):
    a = np.asarray(x, dtype=np.float64)
    if (
        not np.isfinite(a).all()
        or a.shape[-1] != 1024
        or (np.linalg.norm(a, axis=-1) == 0).any()
    ):
        raise ValueError("invalid vector")
    return a / np.linalg.norm(a, axis=-1, keepdims=True)


def unique(d):
    if not np.isfinite(d).all():
        raise ValueError("invalid distances")
    two = np.partition(d, 1, axis=1)[:, :2]
    margin = two[:, 1] - two[:, 0]
    if (margin <= 1e-10).any():
        raise ValueError("ambiguous directed answer")
    return d.argmin(1), float(margin.min())


def nearest(x, k):
    # The argmin runs over individual keys. The last bit indexes voice.
    v = k.reshape(-1, 1024)
    d = cdist(x, v, metric="cosine")
    idx = d.argmin(1)
    rank, gap = unique(d.reshape(len(x), -1, 2).min(2))
    np.testing.assert_array_equal(idx // 2, rank)
    sq = cdist(unit(x), unit(v), metric="sqeuclidean")
    np.testing.assert_allclose(sq, 2 * d, atol=1e-12, rtol=1e-12)
    np.testing.assert_array_equal(sq.argmin(1) // 2, rank)
    return rank, gap


def receive(model, x, k):
    # No access to input ordering, keys' text, source, gold, query, or schedule.
    winner, gap = nearest(x, k)
    signed = independently_score(model, unit(x), unit(k))
    result = {"nearest": winner}
    for name in READERS[1:]:
        result[name] = unique(-signed[name])[0]
    # Original implementation used only as a numerical cross-check.
    reference = read(model, unit(x), unit(k))[0]
    for name, y in result.items():
        np.testing.assert_array_equal(reference[name].argmax(1), y)
        if name != "nearest":
            np.testing.assert_allclose(
                reference[name], signed[name], atol=1e-9, rtol=1e-10
            )
    return np.column_stack(list(result.values())), gap


def raw(folder, k, n):
    path = folder / (k + ".f32")
    if path.stat().st_size != 4096 * n:
        raise ValueError(path)
    a = np.fromfile(path, "<f4").reshape(n, 1024)
    unit(a)
    return a


def decode(model, folder):
    k = raw(folder, "keys", 40).reshape(10, 4, 1024)
    x = raw(folder, "messages", 72)
    result, gap = receive(model, x, k)
    flip, _ = receive(model, x[::-1], k[::-1][:, [2, 3, 0, 1]])
    np.testing.assert_array_equal(result, 19 - flip[::-1])
    for j in [0, 37, 71]:
        one, _ = receive(model, x[j : j + 1], k)
        np.testing.assert_array_equal(one[0], result[j])
    return dict(local=result.tolist(), minGap=round(gap, 12))


def facts(events, state):
    records = []
    for i, (a, v, b) in enumerate(events):
        c = dict(actor=a, verb=v, patient=b, negative=False, event="Report")
        s = state[i // 2]
        records.append(
            []
            if s == "unknown"
            else [c, dict(c, actor=b, patient=a)] if s == "conflict" else [c]
        )
    return [records[(j % 48) // 2] for j in range(96)]


def schedule(model, folder, i):
    # Separate sender pass. No message embedding is opened by this function.
    k = raw(folder, "keys", 40).reshape(10, 4, 1024)
    x = raw(folder, "queries", 96)
    s = independently_score(model, unit(x), unit(k))["native"]
    top = unique(-s)[0]
    ref = read(model, unit(x), unit(k))[0]["native"]
    np.testing.assert_allclose(s, ref, atol=1e-9, rtol=1e-10)

    def order(z):
        return np.argsort(
            -np.diff(np.sort(z, axis=1)[:, -2:], axis=1).ravel(), kind="stable"
        )[:48]

    np.testing.assert_array_equal(order(s), order(ref))
    texts, events, state, ids, seq = block(i)
    src = Source(x, facts(events, state), events)
    log = []
    for row in order(s):
        j = int(row)
        t = ids[top[j]]
        verdict = src.ask(j, t)
        packet = 0
        if verdict == "yes":
            u, active, packet = src.sent[j]
            assert u == t and active == receipt(events[t]) and 0 < packet <= 8192
            a, v, b = events[t]
            msg = texts["messages"][seq.index(3 * t)]
            assert msg == f"Report — {b} was {v} by {a}." and len(msg.encode()) <= 128
        log.append([j, t, verdict, packet])
    return log


def freeze(root, out):
    check()
    manifest = load(OUT / "texts.json")
    files = {}
    for p, sha in manifest.items():
        if digest(root / p) != sha:
            raise ValueError(p)
        vector = Path(p).with_suffix(".f32")
        files[str(vector)] = digest(root / vector)
    for name in ("frames", "cross"):
        for suffix in ("json", "f32"):
            p = f"group/{name}.{suffix}"
            files[p] = digest(root / p)
            assert files[p] == load(OUT.parent / "q47/lock.json")["inputs"]["val/" + p]
    assert len(files) == 3 * N + 4
    model = historical(root / "group")
    out.mkdir(exist_ok=True, parents=True)
    save(out / "vectors.json", files)
    save(out / "requests.json", [schedule(model, root / str(i), i) for i in range(N)])
    save(out / "predictions.json", [decode(model, root / str(i)) for i in range(N)])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    freeze(a.root, a.out)
