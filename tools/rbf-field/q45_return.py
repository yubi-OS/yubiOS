"""Post-outcome receiver controls. Reuse identical emissions, budgets and source checks."""

import argparse
from pathlib import Path
from collections import Counter
import numpy as np
from q45_freeze import ROOT, load, save, training, PhaseReader, read, unit
from q45_audit import paired


def outputs(w):
    model = PhaseReader(training(w.parent / "group"), True)

    def rows(name):
        x = np.fromfile(w / f"test-{name}.f32", "<f4").reshape(-1, 1024)
        return unit(x.astype(float))

    y = rows("returns")
    bank = rows("keys").reshape(-1, 4, 1024)
    visible = load(w / "test.bank")["visible"]
    ids = (np.array(visible)[:, None] * 2 + [0, 1]).ravel()
    scores, _ = read(model, y, bank[visible])
    table = {}
    for name, s in scores.items():
        a = np.sort(s, axis=1)
        assert (a[:, -1] - a[:, -2] > 1e-10).all()
        table[name] = ids[s.argmax(1)].tolist()
    # Independent cross-check via individual Euclidean distances to four keys.
    keys = bank[visible].reshape(-1, 1024)
    euclidean = [int(ids[np.linalg.norm(keys - x, axis=1).argmin() // 2]) for x in y]
    assert euclidean == table["nearest"]
    return table


def score(d, w, table):
    o = load(d / "offers.json")
    q = load(d / "queue.json")
    lock = load(d / "lock.json")
    texts = load(w / "test-returns.json")
    gold = load(w / "test.gold")
    assert [o["back"][t] for t in texts] == table["nearest"]
    eligible = [i for i, g in enumerate(gold) if g["state"] == "single"]
    targets = np.unique([gold[i]["target"] for i in eligible])
    assert len(targets) == 72
    result = {}
    for method, ids in table.items():
        # Each ID refers to a sentence, not a side channel into the receiver.
        kinds = Counter()
        for t in targets[::2]:
            x, y = ids[t : t + 2]
            if (x, y) == (t, t + 1):
                kinds["both"] += 1
            elif (x, y) == (t + 1, t):
                kinds["flipped"] += 1
            elif x == y:
                kinds["collapsed"] += 1
            else:
                kinds["other"] += 1
        masks = {}
        for arm in ["simple", "learned"]:
            mask = np.zeros(480, bool)
            for entry in q[lock[arm]][:240]:
                i, r = divmod(entry, 4)
                if r != 1:
                    continue
                k, s, _ = o["sent"][str(i)]
                assert texts[k] == s and k == gold[i]["target"]
                mask[i] = ids[texts.index(s)] == k
            masks[arm] = mask
        result[method] = dict(
            pairs=dict(kinds),
            ceiling=sum(
                int(ids[gold[i]["target"]] == gold[i]["target"]) for i in eligible
            ),
            simple=int(masks["simple"].sum()),
            learned=int(masks["learned"].sum()),
            delta=paired(masks["learned"], masks["simple"]),
        )
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    tab = outputs(args.work)
    result = score(ROOT, args.work, tab)
    out = dict(table=tab, scores=result)
    if args.write:
        save(ROOT / "receivers.json", out)
    else:
        assert out == load(ROOT / "receivers.json")
    print(result)
