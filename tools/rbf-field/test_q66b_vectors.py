"""Public checks, including exact decisions reconstructed without private vectors."""

import itertools
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest
from q53_data import load, save
from q55b_generate import parse
from q66b_probe import ROOT
from q66b_quantity import Dated
from q66b_score import score
from q66b_vectors import training


def test_locked_sources():
    for line in (ROOT / "design.sha256").read_text().splitlines():
        digest, name = line.split()
        if name == "train-labels.json":
            values = [{k: v for k, v in r.items() if k != "text"} for r in training()]
            data = (json.dumps(values, separators=(",", ":")) + "\n").encode()
        else:
            data = (
                (Path(__file__).resolve().parents[2] if "/" in name else ROOT) / name
            ).read_bytes()
        assert sha256(data).hexdigest() == digest
    assert [r["text"] for r in training()] == load(ROOT / "train.json")


def test_dyads():
    rows = load(ROOT / "trial-labels.json")
    texts = load(ROOT / "trial.json")
    assert len(set(texts)) == len(rows) == 3072
    assert not set(texts).intersection(load(ROOT / "train.json"))
    seen = set()
    for block, group in itertools.groupby(rows, key=lambda s: s["block"]):
        unique = set()
        pairs = set()
        for r in group:
            f = r["fact"]
            pairs.add(tuple(sorted((f["actor"], f["recipient"]))))
            unique.add(
                (f["count"], f["actor"], f["negative"], r["passive"], r["regime"])
            )
            expect = (
                "equal"
                if r["day"] == f["count"]
                else "outside"
                if r["day"] > 11
                else "different"
            )
            assert r["regime"] == expect
        assert len(unique) == 48 and len(pairs) == 1 and not seen.intersection(pairs)
        seen.update(pairs)
    assert len(seen) == 64


def test_single_input_only():
    head = Dated()
    x = np.linspace(-1, 1, 1024)
    assert head.read(x) == head.read(3 * x)
    for bad in (np.stack((x, x)), np.zeros(1024), np.full(1024, float("nan")), x[:512]):
        with pytest.raises(ValueError):
            head.read(bad)


def test_public_recount():
    result = score(ROOT)
    assert result == load(ROOT / "vector-results.json")
    assert result["heads"]["all"]["new"] == 3007
    assert result["heads"]["different"]["old"] == 816
    assert result["qualified_delivery"] == 0


def test_cosine_sign_controls_choice(tmp_path):
    for k in ("trial-labels", "vector-rows", "captions", "returned"):
        (tmp_path / (k + ".json")).symlink_to(ROOT / (k + ".json"))
    gaps = load(ROOT / "cosine.json")
    gaps[0][-1] = 1.0 if gaps[0][-1] <= 0 else -1.0
    save(tmp_path / "cosine.json", gaps)
    with pytest.raises(ValueError, match="runner decision drift"):
        score(tmp_path)


def test_stage_margins():
    rows = load(ROOT / "vector-rows.json")
    captions = load(ROOT / "captions.json")
    labels = load(ROOT / "trial-labels.json")
    scores = load(ROOT / "margins.json")
    counts = load(ROOT / "stages.json")["chart"]
    correct = np.zeros(len(counts["role_correct"]), int)
    available = 0
    for r, t, y in zip(rows, labels, scores, strict=True):
        if not r[7]:
            assert y is None
            continue
        m = parse(captions[r[7][0]])
        pair = sorted((m["actor"], m["recipient"]))
        f = t["fact"]
        if pair == sorted((f["actor"], f["recipient"])):
            available += 1
            correct += np.asarray(y) * (1 if pair[0] == f["actor"] else -1) > 0
    assert counts["pair_present"] == available
    assert list(counts["role_correct"].values()) == correct.tolist()


def test_open_vocabulary():
    rows = load(ROOT / "panel-open.json")["cases"]
    bare = load(ROOT / "open-bare.json")
    check = defaultdict(int)
    for target, (old, new, gap) in zip(rows, bare["picks"], strict=True):
        gold = {k: v for k, v in target["fact"].items() if k != "day"}
        for k, s in (("q65e", old), ("dated", new)):
            check[target["regime"], k] += int(bool(s) and parse(s) == gold)
        assert (gap is None) == (not (old and new))
    for (g, k), v in check.items():
        assert v == bare["groups"][g][k]["exact"]


def test_all_offer_differences():
    rows = load(ROOT / "vector-rows.json")
    gaps = np.asarray(load(ROOT / "cosine.json"))
    with np.load(ROOT / "offer-differences.npz", allow_pickle=False) as receipt:
        original, dated = receipt["original"], receipt["dated"]
    assert original.shape == dated.shape == (3072, 29)
    assert np.isfinite(original).all() and np.isfinite(dated).all()
    ids = np.asarray([r[9] for r in rows], dtype=int)
    rr = np.arange(len(ids))
    assert (original[rr, ids[:, 3]] == 0).all()
    for j in range(7):
        z = original if j < 6 else dated
        np.testing.assert_allclose(z[rr, ids[:, j]], gaps[:, j], atol=2e-14, rtol=0)


def test_dated_targets_cannot_pass_through_six_field_captions():
    rows = load(ROOT / "trial-labels.json")
    assert all(1 <= r["day"] <= 28 for r in rows)
    six = {"actor", "recipient", "negative", "verb", "item", "count"}
    assert all(set(parse(s)) == six for s in load(ROOT / "captions.json"))
    assert all(
        set(parse(s)) == six
        for _, _, returned, _ in load(ROOT / "returned.json").values()
        for s in returned
        if s
    )
    assert load(ROOT / "vector-results.json")["qualified_delivery"] == 0
