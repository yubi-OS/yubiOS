"""Two-stage freeze. No target joins or selection of receivers."""

from pathlib import Path
import argparse
import numpy as np
from group_bank import archive
from q45_freeze import Source, load
from q45_data import digest, save
from q45_policy import priority, acquire, read
from q46_model import historical
from passive_data import N, check

OUT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/passive"
READERS = ("native", "phase")
WRAPPERS = ("returns", "alternate")


def normalized(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def independently_score(model, x, k):
    """Expand even and odd terms directly, sharing only the frozen parameters."""

    def invert(a):
        h = (a * model.pole).sum(-1, keepdims=True)
        r2 = (1 - h) / (1 + h)
        u = (a - h * model.pole) / (1 + h)
        t = model.Q * u
        d = model.Q**2 * r2
        return (2 * t + (d - 1) * model.pole) / (1 + d)

    x = normalized(x)
    k = normalized(k)
    result = {name: np.zeros((len(x), len(k), 2)) for name in READERS}
    for view, (q, bank) in enumerate(((x, k), (invert(x), invert(k)))):
        sim = np.einsum("nd,efd->nef", q, bank)
        for j, power in enumerate([1, 2, 4]):
            a, b, c, d = np.moveaxis(sim**power, 2, 0)
            shared = (a + b + c + d) / 4
            role = (a + b - c - d) / 4
            voice = (a - b + c - d) / 4
            interaction = (a - b - c + d) / 4
            product = voice * interaction / np.sqrt(voice**2 + interaction**2 + 1e-12)
            for name, value in result.items():
                w = model.weights[name][view, j] / model.scale[view, j]
                common = w[0] * (shared - model.center[view, j, 0])
                odd = w[1] * role + w[2] * product
                value[:, :, 0] += common + odd
                value[:, :, 1] += common - odd
    return {name: a.reshape(len(x), -1) for name, a in result.items()}


def checked_scores(model, x, keys):
    scores, _ = read(model, x, keys)
    other = independently_score(model, x, keys)
    for name in READERS:
        np.testing.assert_allclose(scores[name], other[name], atol=1e-9, rtol=1e-10)
        np.testing.assert_array_equal(scores[name].argmax(1), other[name].argmax(1))
        top = np.sort(scores[name], axis=1)[:, -2:]
        if np.any(top[:, 1] - top[:, 0] <= 1e-10):
            raise ValueError("ambiguous winner")
    return scores


def keys_for(w):
    b = load(w / "bank.json")
    visible = np.array(b["visible"])
    ids = (2 * visible[:, None] + [0, 1]).ravel()
    keys = archive(w, "keys", load(w / "keys.json")).reshape(-1, 4, 1024)[visible]
    return b, keys, ids


def schedule(model, w):
    b, k, ids = keys_for(w)
    x = archive(w, "queries", load(w / "queries.json"))
    scores = checked_scores(model, x, k)
    a = scores["native"]
    first = ids[a.argmax(1)]
    choice = np.column_stack([first, first ^ 1])
    gap = np.diff(np.sort(a, axis=1)[:, -2:], axis=1).ravel()
    # Exact Q45 simple priority. The half-budget cannot reach the retry queue.
    rank = priority(
        dict(gap=gap, agree=scores["nearest"].argmax(1) == a.argmax(1)),
        np.zeros((len(x), 3)),
        None,
        "large",
        1,
        1,
    )
    raw = np.fromfile(w / "queries.f32", "<f4").reshape(-1, 1024)
    oracle = Source(raw, load(w / "source.json"), b["events"])
    paid = acquire(choice, rank, oracle.ask, 48)
    np.testing.assert_array_equal(
        [i for i, _, _ in paid], np.argsort(-gap, kind="stable")[:48]
    )
    for i, t, r in paid:
        if r == "yes":
            token, text, size = oracle.sent[i]
            assert (
                token == t and size <= 8192 and text == load(w / "returns.json")[2 * t]
            )
    return dict(
        first=first.tolist(),
        gap=gap.tolist(),
        paid=paid,
        packetBytes={str(i): a[2] for i, a in oracle.sent.items()},
    )


def receive(model, w, folder):
    _, k, ids = keys_for(w)
    out = {}
    for name in WRAPPERS:
        x = archive(folder, name, load(w / (name + ".json")))
        if len(np.unique(x, axis=0)) != len(x):
            raise ValueError("receipt collision")
        scores = checked_scores(model, x, k)
        # Confirm row isolation with standalone forward passes.
        for j in range(len(x)):
            single, _ = read(model, x[j : j + 1], k)
            for reader in READERS:
                np.testing.assert_allclose(
                    single[reader][0], scores[reader][j], atol=1e-9, rtol=1e-10
                )
        # Scramble the rows independently of event order, reverse roles within
        # each key quartet and reverse the event bank. Undo only index maps.
        idx = np.random.default_rng(402).permutation(len(x))
        alt = checked_scores(model, x[idx], k[::-1][:, [2, 3, 0, 1]])
        newids = ids.reshape(-1, 2)[::-1, ::-1].ravel()
        out[name] = {}
        for reader in READERS:
            winner = ids[scores[reader].argmax(1)]
            np.testing.assert_array_equal(winner[idx], newids[alt[reader].argmax(1)])
            out[name][reader] = winner.tolist()
    return out


def freeze(root, held, out, stage):
    check()
    model = historical(root / "group")
    out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    table = {}
    old = load(OUT.parent / "survival/lock.json")["inputs"]
    for p in sorted((root / "group").glob("*")):
        key = "group/" + p.name
        if digest(p) != old[key]:
            raise ValueError("reference drift")
        hashes[key] = old[key]
    for i in range(N):
        w = root / str(i)
        folder = held / str(i)
        names = [
            "bank.json",
            "keys.json",
            "keys.f32",
            "queries.json",
            "queries.f32",
            "source.json",
            "returns.json",
            "alternate.json",
        ]
        for name in names:
            hashes[f"{i}/{name}"] = digest(w / name)
        if stage == "paid":
            table[i] = schedule(model, w)
        else:
            table[i] = receive(model, w, folder)
            for kind in WRAPPERS:
                hashes[f"{i}/{kind}.f32"] = digest(folder / (kind + ".f32"))
    if stage == "back":
        prev = load(out / "paid.json")["inputs"]
        if any(hashes[k] != v for k, v in prev.items()):
            raise ValueError("input changed since payment")
        hashes = {k: v for k, v in hashes.items() if k not in prev}
    save(out / (stage + ".json"), dict(inputs=hashes, blocks=table))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Verification needs Python assertions enabled")
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["paid", "back"])
    ap.add_argument("root", type=Path)
    ap.add_argument("--held", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    freeze(a.root, a.held or a.root, a.out, a.stage)
