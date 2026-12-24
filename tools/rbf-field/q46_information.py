"""Q46 diagnostic replay on the pinned test inputs after the decision freeze."""

import argparse
from pathlib import Path
import numpy as np
from decoder import lift
from entropy_flow import geometry, sweep, noise_probe
from entropy_math import processing, partition, rate_distortion, chain, thermal
from group_attention import Memory
from group_bank import training
from q45_data import digest
from q46_data import manifests
from q46_model import OUT, load, bank, matrix, restore, historical
from q46_external import evaluate
from q46_audit import report


def mean_of(rows):
    if isinstance(rows[0], dict):
        return {k: mean_of([r[k] for r in rows]) for k in rows[0]}
    values = [r for r in rows if r is not None]
    return np.mean(values, 0) if values else None


def analyze(root, out):
    params = load(out / "lock.json")
    for f, sha in {**params["inputs"], **load(out / "inputs.json")}.items():
        if digest(root / f) != sha:
            raise ValueError(f)
    plans = load(out / "predictions.json")
    back = load(out / "back.json")
    mem = Memory(training(root / "group"))
    xs = []
    ys = []
    vs = []
    grid = []
    measured = []
    for ix, plan in plans.items():
        w = root / ix
        _, _, gold, _ = manifests(int(ix))
        x = matrix(w, "queries")
        k, ids = bank(w)
        # Sort only for the diagnostic Gibbs grid, never for readback.
        k = k[np.argsort(ids[::2])]
        ids = np.sort(ids)
        y = np.array([g["target"] for g in gold])
        v = np.array([g["voice"] for g in gold])
        present = np.isin(y, ids)
        np.testing.assert_array_equal(
            (2 * y + v)[present],
            np.tile(np.repeat(2 * ids, 2) + np.tile([0, 1], len(ids)), 2),
        )
        xs.append(x)
        ys.append(y + 24 * int(ix))
        vs.append(v)
        frames = {}
        for name, scale in [
            ("native", 1),
            ("lens", mem.scale),
            ("doubleLens", 2 * mem.scale),
        ]:

            def view(z):
                if scale == 1:
                    return z
                return lift(z.reshape(-1, 1024), mem.pole, scale).reshape(z.shape)

            z = view(x[present])
            b = view(k)
            frames[name] = dict(
                grid=sweep(z, b, ids, y[present], v[present]),
                gaussian=noise_probe(np.tile(b, (2, 1, 1)), z.reshape(-1, 4, 1024)),
            )
        grid.append(frames)
        words = np.array(load(w / "returns.json"))
        receipts = matrix(w, "returns")
        from hashlib import sha256

        raw = np.fromfile(w / "returns.f32", "<f4").reshape(-1, 1024)
        assert back[ix]["binding"] == [sha256(r.tobytes()).hexdigest() for r in raw]
        active = ids * 2
        voice = np.zeros(24, int)
        voice[plan["ids"]] = np.array(plan["forecast"])[:, :, 3].argmax(1)
        baseline = {}
        first = np.asarray(plan["choices"])[:, 0]
        for nm, token in [("active", active), ("selected", active + voice[ids])]:
            p, c = thermal(receipts[token] @ k.reshape(-1, 1024).T, 100)
            paths = {}
            for reader, values in back[ix]["readers"].items():
                decision = np.array(values)[token]
                paths[reader] = dict(
                    bits=processing(ids, ids, words[token], receipts[token], decision),
                    distortion=np.mean(
                        (decision != ids).astype(float) + (decision // 2 != ids // 2)
                    ),
                )
            baseline[nm] = dict(
                terms=chain(p.reshape(len(ids), -1, 2, 2)).mean(0),
                heat=c.mean(),
                paths=paths,
            )
        # Deterministic representation costs on the same visible queries.
        for label, code in [
            ("event", first // 2),
            ("directed", first),
            ("wording", 2 * first + voice[first]),
        ]:
            baseline[label] = partition(y[present], v[present], code[present])
        measured.append(baseline)
    n = len(ids)
    t = np.arange(n)
    d = (t[:, None] != t).astype(float) + (t[:, None] // 2 != t // 2)
    rd = {
        str(s): rate_distortion(np.ones(n) / n, d, s)
        for s in [0, 1, 2, 4, 6, 8, 12, 20]
    }
    chart = geometry(
        mem, np.vstack(xs), np.concatenate(ys), np.concatenate(vs), check_q45=False
    )
    return dict(
        blocks=len(xs),
        referenceScale=mem.scale,
        geometry=chart,
        frameMeans=mean_of(grid),
        returnMeans=mean_of(measured),
        rateDistortion=rd,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    report(a.out, "information", analyze(a.root, a.out), a.write)
    model = historical(a.root / "group")
    policy = restore(load(a.out / "lock.json")["policy"])
    report(a.out, "external", evaluate(model, a.root / "external", policy), a.write)
