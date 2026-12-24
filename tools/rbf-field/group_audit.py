"""Re-score the committed single-row predictions without model weights or network."""

import argparse, json
from pathlib import Path
import numpy as np
from fact_checks import has, triple_status
from group_bank import TEST, TRAIN, variants
from group_attention import decode, MODES

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/symmetry"


def cluster(delta):
    # Reuse the same draws for every matched comparison, holding all repeats together.
    by = delta.reshape(2, 12, 4).mean((0, 2))

    def band(v):
        rng = np.random.default_rng(342)
        means = rng.choice(v, (20000, len(v))).mean(1)
        return np.quantile(means, [0.025, 0.975]).tolist()

    return dict(
        wins=int((delta > 0).sum()),
        losses=int((delta < 0).sum()),
        difference=float(by.mean()),
        event95=band(by),
        pair95=band(by.reshape(2, 6).mean(0)),
    )


def audit(d):
    def get(k):
        return json.loads((d / (k + ".json")).read_text())

    assert set(sum((list(t) for t in TEST), [])).isdisjoint(
        sum((list(t) for t in TRAIN), [])
    )
    ledger = get("ledger")
    assert set(ledger) == set(MODES) | {"Q39EReturn", "relativeReturn", "bridgeReturn"}
    codes, v, m = decode(np.asarray(get("logits")), "relative")
    np.testing.assert_array_equal(codes, ledger["relative"]["eventRole"])
    np.testing.assert_array_equal(v, ledger["relative"]["voice"])
    np.testing.assert_allclose(m, ledger["relative"]["mass"], atol=1e-9)
    proposals = get("proposals")
    for i, (p, j, h) in enumerate(zip(proposals, codes, v, strict=True)):
        assert p["verified"] is False
        if j < 0:
            assert p["text"] is None
            continue
        a, w, b = TEST[j // 2][:: 1 - 2 * (j % 2)]
        assert (p["actor"], p["verb"], p["patient"]) == (a, w, b) and p[
            "passive"
        ] == bool(h)
        assert (
            p["text"]
            == "The record states that " + variants(TEST[j // 2])[2 * (j % 2) + h] + "."
        )
    gold = np.tile(np.arange(24).repeat(2), 2)
    voices = np.arange(96) % 2
    verbs = np.array([t[1] for t in TEST])
    metrics = {}
    success = {}
    for name, row in ledger.items():
        y = np.asarray(row["eventRole"])
        assert y.shape == gold.shape and ((y >= -1) & (y < 24)).all()
        valid = y >= 0
        event = y // 2 == gold // 2
        ok = y == gold
        success[name] = ok.astype(int)
        cube = ok.reshape(2, 12, 2, 2)
        metrics[name] = dict(
            correct=int(ok.sum()),
            covered=int(valid.sum()),
            pair=int(((y // 2 % 6 == gold // 2 % 6) & valid).sum()),
            predicate=int(((verbs[y // 2] == verbs[gold // 2]) & valid).sum()),
            event=int(event.sum()),
            reversed=int((event & ~ok).sum()),
            byFrame=cube.sum((1, 2, 3)).tolist(),
            byVoice=cube.sum((0, 1, 2)).tolist(),
            bothOrders=int(cube.all(2).sum()),
            bothVoices=int(cube.all(3).sum()),
            allEight=int(cube.all((0, 2, 3)).sum()),
        )
        if "voice" in row:
            metrics[name]["jointVoice"] = int((ok & (voices == row["voice"])).sum())
    assert metrics["onlyEven"]["covered"] == 0
    lines = get("generation")
    text = {}
    edits = get("cross-attention")
    assert set(edits) == {"rotary", "additive"}
    for name, rows in [
        ("Q39E", lines["Q39E"]),
        *edits.items(),
        ("bridge", lines["bridge"]),
        ("anyBeam", lines["beams"]),
        ("relative", [p["text"] or "" for p in proposals]),
    ]:
        full = names = pred = rev = 0
        for j, r in zip(gold, rows, strict=True):
            a, w, b = TEST[j // 2][:: 1 - 2 * (j % 2)]
            r = [r] if isinstance(r, str) else r
            names += any(has(t, a) and has(t, b) for t in r)
            pred += any(has(t, w) for t in r)
            statuses = [triple_status(t, a, w, b) for t in r]
            full += "supported" in statuses
            rev += "contradiction" in statuses
        text[name] = dict(bothNames=names, predicate=pred, supported=full, reverse=rev)
    assert text["relative"]["supported"] == metrics["relative"]["correct"]
    comparisons = {
        k: cluster(success["relative"] - y)
        for k, y in success.items()
        if k != "relative"
    }
    cutoff = {
        str(c): dict(
            covered=int((m >= c).sum()), correct=int(((m >= c) & (codes == gold)).sum())
        )
        for c in [0.9, 0.95, 0.99]
    }
    diagnostic = get("trace")
    for k, path in diagnostic["exploratory"].items():
        before = np.asarray(ledger[k]["eventRole"])
        after = np.asarray(path["returned"])
        assert before.shape == after.shape == gold.shape
        assert (
            path["before"] == (before == gold).sum()
            and path["after"] == (after == gold).sum()
        )
        assert path["changed"] == (before != after).sum()
        assert path["recovered"] == ((before != gold) & (after == gold)).sum()
        assert path["lost"] == ((before == gold) & (after != gold)).sum()
    assert (
        diagnostic["exploratory"]["relative"]["returned"]
        == ledger["relativeReturn"]["eventRole"]
    )
    from group_transfer import CASES, EVENTS
    from group_bank import prompts

    larger = get("transfer")
    lookup = {s: i // 2 for i, s in enumerate(prompts(CASES, ["{}."]))}
    target = np.tile([lookup[t] for t in prompts(EVENTS, ["{}."])], 2)
    np.testing.assert_array_equal(target, larger["truth"])
    for k, item in larger["methods"].items():
        y = np.asarray(item["ids"])
        after = np.asarray(item["after"])
        assert y.shape == after.shape == target.shape and ((0 <= y) & (y < 180)).all()
        ok = y == target
        assert int(ok.sum()) == item["correct"]
        assert int(((y ^ 1) == target).sum()) == item["reverse"]
        assert (y // 12 == target // 12).sum() == item["entityPair"]
        assert (y // 2 % 6 == target // 2 % 6).sum() == item["predicate"]
        assert ok.reshape(2, -1).sum(1).tolist() == item["byFrame"]
        assert int(ok.reshape(2, 12, 2, 2).all(2).sum()) == item["bothOrders"]
        assert int((after == target).sum()) == item["roundtrip"]
        if k != "mean":
            delta = (np.asarray(larger["methods"]["mean"]["ids"]) == target).astype(
                int
            ) - ok.astype(int)
            match = cluster(delta)
            del match["pair95"]
            assert match == larger["meanMinus"][k]
    back = get("cross-return")
    for k, v in edits.items():
        text[k]["changed"] = sum(
            a != b for a, b in zip(v, lines["bridge"], strict=True)
        )
        text[k]["readAfterReturn"] = int((np.array(back[k]["ids"]) == gold).sum())
    return dict(
        metrics=metrics,
        text=text,
        relativeMinus=comparisons,
        exploratoryMass=cutoff,
        slotControl=get("slot-control"),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--dir", type=Path, default=ROOT)
    a = p.parse_args()
    path = a.dir / "results.json"
    out = audit(a.dir)
    if a.write:
        path.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    assert out == json.loads(path.read_text())
    print("Group predictions, receipts and controls verified")
