"""Fresh, one-way test of transfer calibration. Original Q53 evidence is now development only."""

import sys
from pathlib import Path

import numpy as np
from q53_adapt import calibrate, fit_adapter, pair_features, predict, spans
from q53_audit import paired, stats
from q53_data import HERE, KEYS, D, load, save, sha, vectors
from q53_model import load_weights, unit


def split():
    train, cal = [], []
    rng = np.random.default_rng(53109)
    for name in ("field", "transfer"):
        a = load(HERE / f"q53_{name}.json")
        for k in sorted({r["skill"] for r in a}):
            group = [r for r in a if r["skill"] == k]
            rng.shuffle(group)
            train += group[:6]
            cal += group[6:]
    test = load(HERE / "q53_followup.json")
    assert [len(t) for t in [train, cal, test]] == [72, 24, 60]
    allrows = train + cal + test
    assert len({r["id"] for r in allrows}) == 156
    assert (
        len({r[k].casefold().strip() for r in allrows for k in ["passage", *KEYS]})
        == 624
    )
    return train, cal, test


def make(root):
    train, cal, test = split()
    used = set(vectors(root, "a"))
    texts = sorted(
        {
            z
            for r in train + cal + test
            for z in [r["passage"], *spans(r["passage"]), *[r[k] for k in KEYS]]
        }
        - used
    )
    batches = {}
    for j in range(0, len(texts), 215):
        name = f"extra{j}"
        save(root / (name + ".json"), texts[j : j + 215])
        batches[name] = sha(root / (name + ".json"))
    plan = {
        "question": "After Q53 failed on new passages, does fitting a small classifier on passage and best-sentence features improve accuracy on new cases?",
        "original": "Both original authored panels become development data. No new Q53 result. Same frozen hybrid.",
        "fit": [r["id"] for r in train],
        "calibration": [r["id"] for r in cal],
        "test": "60 separately authored passages, three independently scored claims each. No class quota. Rank against all 156 passages. Compare Q53, adapter, and full passage only ablation. Positive paired 95% lower bound against original for a gain. 60% macro F1 and joint accuracy, 1/3 complete triplets, 85% singleton accuracy at 25% coverage for promotion. Report class-conditioned sets with nominal 90% calibration per label and empirical coverage. No exchangeability assumed across authors.",
        "sources": {
            s: sha(HERE / f"q53_{s}.json") for s in ("field", "transfer", "followup")
        },
        "features": sha(HERE / "q53_adapt.py"),
        "batches": batches,
    }
    save(root / "followup-plan.json", plan)


def read(root):
    v = vectors(root, "a")
    plan = load(D / "followup-plan.json")
    assert plan == load(root / "followup-plan.json")
    for k, h in plan["batches"].items():
        p = root / (k + ".json")
        assert sha(p) == h
        x = np.fromfile(root / (k + ".f32"), "<f4").reshape(-1, 1024)
        if not np.isfinite(unit(x)).all():
            raise ValueError("embedding")
        v.update(zip(load(p), x, strict=True))
    return v


def freeze(root):
    make(root)
    bank = read(root)
    assert sha(root / "hybrid.npz") == load(D / "fit.json")["standalone"]
    w = load_weights(root / "hybrid.npz")
    train, cal, test = split()

    def design(rs):
        return np.stack(
            [pair_features(r["passage"], r[k], bank, w) for r in rs for k in KEYS]
        )

    x, a, z = map(design, [train, cal, test])
    results = {"original": z[:, 2:5].tolist(), "oldCut": float(w["cut"])}
    for tag, count in [("passage", 20), ("windows", x.shape[1])]:
        params = fit_adapter(x[:, :count], np.tile(np.arange(3), len(train)))
        params["floors"] = calibrate(
            predict(a[:, :count], params), np.tile(np.arange(3), len(cal))
        )
        if tag == "windows":
            np.savez(root / "adapter.npz", **params)
            results["floors"] = params["floors"].tolist()
        results[tag] = predict(z[:, :count], params).tolist()
    passages = [r["passage"] for r in train + cal + test]
    scores = (
        unit([bank[r[k]] for r in test for k in KEYS])
        @ unit([bank[p] for p in passages]).T
    )
    rank = scores.argmax(1)
    assert np.all(np.diff(np.sort(scores, axis=1)[:, -2:]) > 1e-7)
    results["retrieved"] = rank.tolist()
    save(root / "followup-blind.json", results)
    files = [
        "adapter.npz",
        "followup-plan.json",
        "followup-blind.json",
        *[f"{s}.f32" for s in load(D / "followup-plan.json")["batches"]],
    ]
    save(root / "followup-seal.json", {name: sha(root / name) for name in files})


def score(root):
    for name, h in load(D / "followup-seal.json").items():
        assert sha(root / name) == h
    x = load(root / "followup-blind.json")
    test = split()[2]
    y = np.tile(np.arange(3), len(test))
    group = np.arange(len(y)) // 3
    right = np.array(x["retrieved"]) == group + 96
    out = {"retrieved": int(right.sum()), "n": len(y), "floors": x["floors"]}
    correct = {}
    for tag in ["original", "passage", "windows"]:
        p = np.asarray(x[tag])
        ok = correct[tag] = (p.argmax(1) == y).astype(int)
        out[tag] = {
            **stats(p, y),
            "triplets": int(ok.reshape(-1, 3).all(1).sum()),
            "joint": int((ok * right).sum()),
        }
        if tag == "original":
            use = p.max(1) >= x["oldCut"]
            out[tag].update(selected=int(use.sum()), selectedHits=int(ok[use].sum()))
    out["deltas"] = paired(
        group, {k: correct["windows"] - correct[k] for k in ["original", "passage"]}
    )
    mask = np.array(x["windows"]) + 1e-12 >= np.array(x["floors"])
    sizes = mask.sum(1)
    hit = mask[np.arange(len(y)), y]
    out.update(
        setCounts=np.bincount(sizes, minlength=4).tolist(),
        containsTruth=int(hit.sum()),
        byClass=hit.reshape(-1, 3).sum(0).tolist(),
        singletonCorrect=int(hit[sizes == 1].sum()),
    )
    out["bySkill"] = {}
    for k in sorted({r["skill"] for r in test}):
        ix = np.repeat([r["skill"] == k for r in test], 3)
        out["bySkill"][k] = [
            int(ix.sum()),
            *[int(o[ix].sum()) for o in correct.values()],
        ]
    r = out["windows"]
    n = out["setCounts"][1]
    out["passed"] = bool(
        out["deltas"]["original"][1] > 0
        and r["macroF1"] >= 0.6
        and r["joint"] >= 0.6 * len(y)
        and r["triplets"] >= 20
        and n >= 0.25 * len(y)
        and out["singletonCorrect"] >= 0.85 * n
    )
    save(root / "followup-results.json", out)


if __name__ == "__main__":
    {"prepare": make, "freeze": freeze, "score": score}[sys.argv[2]](Path(sys.argv[1]))
