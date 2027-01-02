"""Fit on three earlier panels. Seal Q59 choices before reading the matched labels."""

import shutil
import sys
from pathlib import Path

import numpy as np
import ssm
import torch
from nexus_blind import Offline, prep
from nexus_field import ORIGINAL
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator
from q57_cache import stream
from q59_fusion import ROOT, development, evidence, literal, predict
from q59m_focus import EPS, gate, interpolate, ridge

FULL = ROOT / "full"


def inputs(folder):
    data, obs, gaps, g = evidence(folder)
    src, groups, bank, _ = prep(folder)
    raw = {digest(t): x for t, x in src.items()}
    x = unit(np.stack([raw[o["key"]] for o in obs]))
    return data, obs, gaps, g, x, raw, groups, bank


def fit(folders):
    dev = development(folders[:2])
    signed, source, position, target = [], [], [], []
    for f, expected in zip(
        folders,
        (ROOT.parent / "turn", ROOT.parent / "turn/relative", ROOT),
        strict=True,
    ):
        for name in ("panel.json", "head.json", "capture.json", "lists.json"):
            if sha(f / name) != sha(expected / name):
                raise ValueError("reference drift " + name)
        data, obs, _, _, x, *_ = inputs(f)
        rows = {digest(r["text"]): r for r in load(f / "panel.json")}
        source.append(x)
        signed.append(data[0][:, :9])
        for o, dyad in zip(obs, data[2], strict=True):
            row = rows[o["key"]]
            gold = row["gold"]
            if dyad != "/".join(sorted((gold["actor"], gold["recipient"]))):
                raise ValueError("reference lacks participant")
            target.append(1 if o["frames"][0]["actor"] == gold["actor"] else -1)
            position.append(row["position"])
    x = np.concatenate(source)
    s = np.concatenate(signed)
    p, y = map(np.asarray, (position, target))
    np.testing.assert_array_equal(s[:768], dev[0][:, :9])
    np.testing.assert_array_equal(y[:768], dev[-1])
    if x.shape != (1024, 1024) or set(p) != {1, -1}:
        raise ValueError("bad training design")
    mean = x.mean(0)
    axis = ridge(x - mean, p, 1)
    experts = np.column_stack([ridge(s[p == j], y[p == j]) for j in (1, -1)])
    return {
        "axis": axis,
        "offset": -mean @ axis,
        "experts": experts,
        "pooled": ridge(s, y),
        "linear": ridge(s[:768], y[:768]),
    }, dev


def margins(fit, data, gaps, g, x):
    s = data[0][:, :9]
    experts = s @ fit["experts"]
    p = gate(x, fit["axis"], fit["offset"])
    focus = interpolate(experts, p)
    gap, gain, _ = literal(g, 2)
    m = {
        "linear59": s @ fit["linear"],
        "pooled": s @ fit["pooled"],
        "focus": focus,
        "swap_gate": interpolate(experts, 1 - p),
        "reverse_sign": -focus,
        "early": experts[:, 0],
        "late": experts[:, 1],
        "pair_native": literal(g, 1)[0],
        "pair_two": gap,
        "native_fusion": gaps["projected"] + 0.5 * literal(g, 1)[0],
        "fusion": gaps["projected"] + 0.5 * gap,
        "gain_fusion": gaps["projected"] + 0.5 * gain,
    }
    if not np.isfinite(np.stack([*m.values(), p])).all():
        raise ValueError("nonfinite margin")
    return m, p


def seal(weights, folders, folder):
    fit_model, dev = fit(folders)
    models = folder / "models"
    models.mkdir(exist_ok=True)
    for file in weights.glob("*.npz"):
        if file.name != "q59-focus.npz":
            shutil.copyfile(file, models / file.name)
    np.savez_compressed(models / "q59-focus.npz", **fit_model)
    data, obs, gaps, g, x, raw, groups, bank = inputs(folder)
    if any(
        raw.keys() & {digest(r["text"]) for r in load(f / "panel.json")}
        for f in folders
    ):
        raise ValueError("unexpected source overlap")
    m, p = margins(fit_model, data, gaps, g, x)
    np.testing.assert_allclose(
        m["linear59"], predict(dev, data, interact=False), atol=1e-12, rtol=0
    )
    selected = load(folder / "selected.json")
    lock = load(folder / "cycle-lock.json")
    if (
        lock["selected"] != sha(folder / "selected.json")
        or selected.keys() != raw.keys()
    ):
        raise ValueError("missing baseline")
    best = np.asarray(ORIGINAL[0])[g[:, 0, ORIGINAL[0]].argmax(1)] - 1
    menu, order = {}, {}
    gen = Generator(weights)
    readers = {name: ssm._selector(name, models) for name in ("linear59", "focus")}
    offline = Offline({**bank, **stream(folder, "relative")[0]})
    max_error = 0.0
    for i, o in enumerate(obs):
        k = o["key"]
        options = groups[k]["options"]
        menu[k] = [op["text"] for op in options]
        order[k] = int(np.sign(p[i] - 0.5))
        for tag, v in m.items():
            j = (
                (int(best[i]) if v[i] > 0 else 5)
                if abs(v[i]) > EPS
                else o["choices"]["q56"]
            )
            selected[k][tag] = menu[k][j]
            if tag in readers:
                out = ssm.decode(raw[k], gen, offline, selector=readers[tag])
                item = out["selected"]
                if (
                    out["verified"]
                    or item["verified"]
                    or out["options"] != options
                    or item["index"] != j
                ):
                    raise ValueError("runtime drift")
                err = abs(item["direction_gap"] - v[i])
                if err > 1e-12 or abs(item["actor_first_weight"] - p[i]) > 1e-12:
                    raise ArithmeticError("runtime margin mismatch")
                max_error = max(max_error, float(err))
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
    for key, value in (("selected", selected), ("menu", menu), ("order", order)):
        save(folder / (key + ".json"), value)
        lock[key] = sha(folder / (key + ".json"))
    save(
        folder / "cycle-lock.json",
        dict(
            lock,
            unique=len(chosen),
            missing=len(missing),
            keys=digest("\n".join(missing)),
            training=[sha(f / "panel.json") for f in folders],
            model=sha(models / "q59-focus.npz"),
            ties={k: int((abs(v) <= EPS).sum()) for k, v in m.items()},
            runtime=len(obs) * len(readers),
            max_error=max_error,
        ),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    weights, a, b, c, d = map(Path, sys.argv[1:])
    seal(weights, (a, b, c), d)
