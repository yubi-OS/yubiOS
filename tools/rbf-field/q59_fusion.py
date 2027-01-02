"""Q59 pilot. One source, frozen keys, signed evidence. No evaluation targets here."""

import sys
from pathlib import Path

import numpy as np
import torch
from nexus_blind import prep
from nexus_field import BOTH, ORIGINAL, lens, read, scale
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator
from q57_cache import stream
from turn_read import channels, parts, readout
from turn_relative import keys
from turn_select import EPS

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q59"
POWERS = {"half": 0.5, "native": 1, "two": 2, "four": 4}
# A single coefficient for every fixed fusion, including both scale controls.
GAIN = 0.5


def literal(g, power):
    """Signed gap, gain-only term and pole offset in the native chord units."""
    z = lens(g, power)
    ratio = scale(g) / scale(z)
    d = 1 - g[:, 0, [1, 6]]
    h = g[:, [0, 1, 6], -1]
    x, a, b = (2 * power / (1 + h + power**2 * (1 - h))).T
    gain = x * (a + b) * (d[:, 1] - d[:, 0]) * 0.5
    shift = x * (b - a) * d.mean(1)
    raw = z[:, 0, 1] - z[:, 0, 6]
    np.testing.assert_allclose(gain + shift, raw, atol=2e-14, rtol=0)
    return ratio * raw, ratio * gain, ratio * shift


def evidence(folder):
    """The six gap signs are oriented to proposal zero, never to the gold actor."""
    obs, _, gaps = readout(folder)
    g = read(folder)
    h, anchor, _ = channels(folder, g, obs)
    a, b = BOTH
    role, _, norm2 = parts(g, h, a + b)
    if anchor.any() or np.min(norm2) <= EPS:
        raise ValueError("pilot requires unanchored event lists")
    src, groups, _, _ = prep(folder)
    by_key = {digest(t): x for t, x in src.items()}
    aux, _ = stream(folder, "relative")
    people, relative = [], []
    for row in obs:
        k = row["key"]
        f = groups[k]["options"][0]["frame"]
        people.append("/".join(sorted((f["actor"], f["recipient"]))))
        r = unit(np.stack([aux[s] for s in keys(f)])) @ unit(by_key[k])[0]
        relative.append(r)
    left = np.column_stack([g[:, 0, a], np.asarray(relative)[:, 0]])
    right = np.column_stack([g[:, 0, b], np.asarray(relative)[:, 1]])
    odd = np.column_stack([left - right, role, literal(g, 2)[0]])
    return (odd, (left + right) / 2, np.array(people)), obs, gaps, g


def development(folders):
    """Only the previously published Turn panels may supply training labels."""
    data, targets = [], []
    for folder, expected in zip(
        folders, (ROOT.parent / "turn", ROOT.parent / "turn/relative"), strict=True
    ):
        for name in ("panel", "head", "capture", "lists"):
            if sha(folder / (name + ".json")) != sha(expected / (name + ".json")):
                raise ValueError("development receipt mismatch")
        fields, obs, _, _ = evidence(folder)
        truth = {digest(r["text"]): r["gold"] for r in load(folder / "panel.json")}
        data.append(fields)
        for o, pair in zip(obs, fields[2], strict=True):
            f = truth[o["key"]]
            if pair != "/".join(sorted((f["actor"], f["recipient"]))):
                raise ValueError("unavailable development dyad")
            targets.append(1 if f["actor"] == o["frames"][0]["actor"] else -1)
    return (*[np.concatenate(x) for x in zip(*data, strict=True)], np.array(targets))


def features(odd, even, center, interact, use_lens):
    x = odd if use_lens else odd[:, :-1]
    if not interact:
        return x
    product = x[:, :, None] * (even - center)[:, None, :]
    return np.column_stack([x, product.reshape(len(x), -1)])


def predict(dev, test, interact=True, use_lens=False, omit=None):
    """Train-only centering, RMS and ridge. Reversing all odd channels negates the score."""
    odd, even, people, y = dev
    ix = np.ones(len(y), dtype=bool) if omit is None else people != omit
    if not ix.any():
        raise ValueError("no eligible reference rows")
    center = even[ix].mean(0)
    x = features(odd[ix], even[ix], center, interact, use_lens)
    rms = np.sqrt((x * x).mean(0))
    if not np.isfinite(rms).all() or np.min(rms) < EPS:
        raise ValueError("degenerate reference feature")
    x = x / rms
    beta = np.linalg.solve(x.T @ x + 0.1 * len(x) * np.eye(x.shape[1]), x.T @ y[ix])
    return (features(*test[:2], center, interact, use_lens) / rms) @ beta


def scores(dev, folder):
    test, obs, margins, g = evidence(folder)
    m = {k: margins[k] for k in ("q56", "projected")}
    for tag, power in POWERS.items():
        m["pair_" + tag] = literal(g, power)[0]
    gap, gain, _ = literal(g, 2)
    for name, term in (
        ("fusion", gap),
        ("native_fusion", m["pair_native"]),
        ("gain_fusion", gain),
    ):
        m[name] = m["projected"] + GAIN * term
        m["q56_" + name] = m["q56"] + GAIN * term
    m["linear"] = predict(dev, test, interact=False)
    m["interaction"] = predict(dev, test)
    m["interaction_lens"] = predict(dev, test, use_lens=True)
    m["omit_dyad"] = np.empty(len(obs))
    for who in np.unique(test[2]):
        eligible = test[2] == who
        m["omit_dyad"][eligible] = predict(dev, test, omit=who)[eligible]
    if not np.isfinite(np.stack(list(m.values()))).all():
        raise ArithmeticError("invalid margins")
    return m, obs, g


def seal(weights, folders, folder):
    """Freeze outcomes, including the relative reader run by turn_run.choose."""
    dev = development(folders)
    m, obs, g = scores(dev, folder)
    src, groups, bank, _ = prep(folder)
    selected = load(folder / "selected.json")
    lock = load(folder / "cycle-lock.json")
    if lock["selected"] != sha(folder / "selected.json") or len(selected) != len(src):
        raise ValueError("selection drift")
    best = np.asarray(ORIGINAL[0])[g[:, 0, ORIGINAL[0]].argmax(1)] - 1
    for i, o in enumerate(obs):
        k = o["key"]
        for tag, v in m.items():
            j = (
                (int(best[i]) if v[i] > 0 else 5)
                if abs(v[i]) > EPS
                else o["choices"]["q56"]
            )
            text = groups[k]["options"][j]["text"]
            if tag in selected[k] and selected[k][tag] != text:
                raise ArithmeticError("base choice drift")
            selected[k][tag] = text
    gen = Generator(weights)
    chosen = sorted(
        {s for arms in selected.values() for s in arms.values()}, key=digest
    )
    missing = sorted(
        {o["text"] for s in chosen for o in gen.propose(bank[s])["options"]}
        - bank.keys(),
        key=digest,
    )
    if missing:
        batches(folder, "cycle", missing)
    save(folder / "selected.json", selected)
    save(
        folder / "cycle-lock.json",
        dict(
            lock,
            selected=sha(folder / "selected.json"),
            unique=len(chosen),
            missing=len(missing),
            keys=digest("\n".join(missing)),
            training=[sha(x / "panel.json") for x in folders],
            ties={k: int((abs(v) <= EPS).sum()) for k, v in m.items()},
        ),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    weights, primary, second, root = map(Path, sys.argv[1:])
    seal(weights, (primary, second), root)
