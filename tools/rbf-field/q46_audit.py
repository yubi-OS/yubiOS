"""Rebuild the paid schedules and join frozen receiver decisions to outcomes."""

from collections import Counter, defaultdict
import argparse, json
from pathlib import Path
import numpy as np
from q45_policy import acquire
from q45_freeze import answer, load
from q46_model import MODES, OUT, restore
from q46_data import manifests
from entropy_math import processing, partition


def report(out, name, obj, write):
    def convert(x):
        if isinstance(x, dict):
            return {str(k): convert(v) for k, v in x.items()}
        if isinstance(x, (list, tuple, np.ndarray)):
            return [convert(y) for y in x]
        if isinstance(x, (float, np.floating)):
            return round(float(x), 9)
        if isinstance(x, np.generic):
            return x.item()
        return x

    path = out / (name + ".json")
    payload = json.dumps(convert(obj), indent=2, allow_nan=False) + "\n"
    if write:
        path.write_text(payload)
    elif path.read_text() != payload:
        raise ValueError("replay mismatch: " + name)
    print("Wrote" if write else "Verified", name)


def interval(a, b):
    delta = a.astype(int) - b.astype(int)
    means = delta.mean(1)
    draws = np.random.default_rng(46046).choice(means, (20000, len(means))).mean(1)
    return dict(
        repairs=(delta == 1).sum(),
        harms=(delta == -1).sum(),
        blockDelta=delta.sum(1),
        gain=delta.mean(),
        interval=np.quantile(draws, [0.025, 0.975]),
    )


def classify(ids, pred):
    ids = np.array(ids).reshape(-1, 2)
    z = np.asarray(pred).reshape(-1, 2)
    good = (z == ids).all(1)
    swap = (z == ids[:, ::-1]).all(1)
    same = (z[:, 0] == z[:, 1]) & (z[:, 0] // 2 == ids[:, 0] // 2)
    return Counter(
        both=int(good.sum()),
        swap=int(swap.sum()),
        collapse=int(same.sum()),
        other=int((~(good | swap | same)).sum()),
        right=int((z == ids).sum()),
        wrongEvent=int((z // 2 != ids // 2).sum()),
    )


def calibration(x):
    x = np.vstack(x)
    return dict(
        n=len(x),
        predicted=x[:, 0].mean(),
        observed=x[:, 1].mean(),
        brier=np.mean((x[:, 0] - x[:, 1]) ** 2),
    )


def audit(out):
    plans = load(out / "predictions.json")
    paid = load(out / "paid.json")
    table = load(out / "back.json")
    counts = defaultdict(Counter)
    pairs = defaultdict(Counter)
    masks = defaultdict(list)
    prob = defaultdict(list)
    diagnostics = defaultdict(list)
    controls = defaultdict(Counter)
    expected = load(out / "lock.json")["size"]["blocks"]
    assert (
        set(plans)
        == set(paid)
        == set(table)
        == {str(j) for j in range(10, 10 + expected)}
    )
    for ix, raw in plans.items():
        p = restore(raw)
        a = paid[ix]
        b = restore(table[ix])
        texts, bank, gold, source = manifests(int(ix))
        ids = p["ids"]
        np.testing.assert_array_equal(
            ids.reshape(-1, 2), 2 * np.array(bank["visible"])[:, None] + [0, 1]
        )
        assert len(set(table[ix]["binding"])) == 48
        assert a["texts"] == texts["returns"]
        assert (p["choices"][:, 1] == (p["choices"][:, 0] ^ 1)).all()
        assert np.isin(p["choices"], ids).all()
        y = np.array([g["target"] for g in gold])
        v = np.array([g["voice"] for g in gold])
        single = np.array([g["state"] == "single" for g in gold])
        eligible = np.unique(y[single])
        assert len(eligible) == 16
        voice = np.zeros(24, int)
        voice[ids] = p["forecast"][:, :, 3].argmax(1)
        directed = np.repeat(ids, 2)
        sent = 2 * directed + np.tile([0, 1], len(ids))
        back = b["readers"]
        for name, values in back.items():
            for label, z in [
                ("active", 0),
                ("passive", 1),
                ("selected", voice[eligible]),
            ]:
                pairs[name + "-" + label].update(
                    classify(eligible, values[2 * eligible + z])
                )
            ok = values[2 * eligible[:, None] + [0, 1]] == eligible[:, None]
            controls[name].update(
                oracle=int(ok.any(1).sum()),
                oracleBoth=int(ok.any(1).reshape(-1, 2).all(1).sum()),
            )
            for tag, c in b["controls"].items():
                assert (c[name] // 2 != directed // 2).all()
                controls[name].update({tag: len(directed)})
        hit = back["cal"][sent] == directed
        for j, mode in enumerate(MODES):
            z = p["forecast"][:, :, j]
            prob[mode].append(np.column_stack([z.ravel(), hit]))
            chosen = z.argmax(1)
            selected = back["cal"][2 * ids + chosen]
            controls["wording"].update({mode: int((selected == ids).sum())})
        prob["confidence"].append(np.column_stack([b["confidence"][sent], hit]))
        for role in [0, 1]:
            for form in [0, 1]:
                keep = (directed % 2 == role) & (sent % 2 == form)
                prob[f"role{role}-voice{form}"].append(
                    np.column_stack([p["forecast"][:, :, 3].ravel()[keep], hit[keep]])
                )
        z = back["cal"][sent].reshape(-1, 2, 2)
        swap = (z == (directed.reshape(-1, 2, 2) ^ 1)).all(1)
        collapse = z[:, 0] == z[:, 1]
        for j, (name, target) in enumerate([("swap", swap), ("collapse", collapse)]):
            prob[name].append(
                np.column_stack([p["pair"][:, :, j].ravel(), target.ravel()])
            )
        for order in ["fixed", "scaled"]:

            def ask(i, t):
                return answer(source[i], bank["events"][t])

            for cap in [0, 48, 96, 192]:
                log = acquire(p["choices"], p[order], ask, cap)
                assert [list(row) for row in log] == a["logs"][order][:cap]
                selected = np.full(96, -1)
                packet = 0
                for i, t, r in log:
                    if r == "yes":
                        k, f, size = a["sent"][str(i)]
                        assert (
                            k == t
                            and f == voice[t]
                            and size <= 8192
                            and selected[i] < 0
                        )
                        selected[i] = t
                        packet += size
                mask = selected >= 0
                bad = mask & ((selected != y) | ~single)
                for reader in ["mean", "cal"]:
                    for mode in ("active", "selected"):
                        label = f"{order}-{cap}-{reader}-{mode}"
                        token = np.full(len(selected), -1)
                        # Use only the paid message to address the receiver.
                        token[mask] = 2 * selected[mask] + (
                            voice[selected[mask]] if mode == "selected" else 0
                        )
                        result = np.where(mask, back[reader][token], -1)
                        lengths = [len(a["texts"][t].encode()) for t in token[mask]]
                        assert all(n <= 128 for n in lengths)
                        success = (result == y) & mask & ~bad
                        masks[label].append(success)
                        counts[label].update(
                            checks=len(log),
                            verified=int(mask.sum()),
                            abstain=int((~mask).sum()),
                            false=int(bad.sum()),
                            delivered=int(success.sum()),
                            reversed=int((result == (y ^ 1)).sum()),
                            wrongEvent=int((mask & (result // 2 != y // 2)).sum()),
                            passive=int((token[mask] % 2).sum()),
                            packetBytes=packet,
                            textBytes=sum(lengths),
                            embeddingBytes=4096 * len(lengths),
                            paidBoth=int(
                                np.isin(eligible, np.unique(y[success]))
                                .reshape(-1, 2)
                                .all(1)
                                .sum()
                            ),
                        )
                        if cap == 48:
                            info = processing(y, selected, token, result)
                            diagnostics[label].append(info)
        diagnostics["input"].append(partition(y, v, p["choices"][:, 0])["semantic"])
    masks = {k: np.stack(v) for k, v in masks.items()}
    base = masks["fixed-48-mean-active"]
    candidate = masks["fixed-48-cal-selected"]
    primary = interval(candidate, base)
    gate = dict(
        superior=primary["interval"][0] > 0,
        safe=counts["fixed-48-cal-selected"]["false"]
        <= counts["fixed-48-mean-active"]["false"],
        budget=counts["fixed-48-cal-selected"]["checks"]
        == counts["fixed-48-mean-active"]["checks"]
        == 48 * expected,
        pairs=pairs["cal-selected"]["both"] >= pairs["mean-active"]["both"],
    )
    return dict(
        blocks=expected,
        rows=base.size,
        primary=primary,
        gate=gate,
        promote=all(gate.values()),
        secondary=interval(masks["scaled-48-cal-selected"], candidate),
        pairs=pairs,
        controls=controls,
        calibration={k: calibration(v) for k, v in prob.items()},
        information={k: np.mean(v, 0) for k, v in diagnostics.items()},
        arms=counts,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    report(a.out, "results", audit(a.out), a.write)
