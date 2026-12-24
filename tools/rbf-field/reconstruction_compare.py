"""Frozen paired comparisons on the same 24 cards, plus a label-free review export."""

import sys, json, hashlib
from pathlib import Path
import numpy as np
from ordered_score import cards_idx, field, get, c, gold, compact
from ordered_reader import output, record
from bridge_panel import f1
from fact_checks import score
from ordered_data import pairs
from ordered_train import corpus, digest


def gather(w):
    p = w / "ordered"
    idx = cards_idx()
    rows, bank, ref, test = c.bank()
    golds = [rows[test[i]]["text"] for i in idx]
    baseline = {}
    for seed, obj in get("integration/seed-audit.json")["bySeed"].items():
        y = json.loads((w / "seeds" / seed / "result.json").read_text())["answers"]["E"]
        assert (
            hashlib.sha256(json.dumps(y).encode()).hexdigest()
            == obj["E"]["answersSha256"]
        )
        baseline["Q39E_" + seed] = [y[i] for i in idx]
    refidx = ref[(field(w)[idx] @ c.unit(bank[ref]).T).argmax(1)]
    baseline["nearest"] = [rows[j]["text"] for j in refidx]
    for tag in [
        "external0",
        "34245/adapt0",
        "34245/correct0",
        "34246/correct0",
        "34247/correct0",
    ]:
        f = p / (tag + ".beams")
        if f.exists():
            y = json.loads(f.read_text())
            baseline[tag] = [
                (y[i] or [""])[0] for i in (idx if len(y) == 314 else range(24))
            ]
    return golds, baseline


def exposure(w):
    from transformers import AutoTokenizer

    _, ext = corpus(w)
    _, train = pairs(w)
    test, roles = gold(w)
    norm = lambda ss: set(" ".join(s.casefold().split()) for s in ss)
    common = norm(ext + train) & norm(test)
    if common:
        raise ValueError(common)
    tok = AutoTokenizer.from_pretrained(w / "flan", local_files_only=True)
    ids = tok(test, verbose=False).input_ids
    return dict(
        overlap=len(common),
        held=len(ids),
        maxTokens=max(map(len, ids)),
        over320=sum(len(i) > 320 for i in ids),
        sharedFrame=404,
        external=len(ext),
        adapt=len(train),
        baseBytes=sum(f.stat().st_size for f in (w / "flan").iterdir() if f.is_file()),
        adapterBytes=(w / "ordered/34245/correct.pt").stat().st_size,
    )


def prepare(w):
    _, data = gather(w)
    assert len(data) == 9
    output(
        w / "direct.json",
        list(dict.fromkeys(s for rows in data.values() for s in rows if s)),
    )


def evaluate(w, out):
    golds, arms = gather(w)
    bank = json.loads((w / "direct.json").read_text())
    z = c.unit(np.fromfile(w / "direct.f32", "<f4").reshape(len(bank), 1024))
    lookup = dict(zip(bank, z))
    lookup[""] = np.zeros(1024)
    rows = field(w)[cards_idx()]
    scores = {}
    for name, a in arms.items():
        sim = np.stack([lookup[t] for t in a]) @ rows.T
        F = np.array([f1(s, t) for s, t in zip(golds, a)])
        if not scores:
            ref = F
        delta = F - ref
        ci = np.quantile(
            np.random.default_rng(342).choice(delta, (20000, len(delta))).mean(1),
            [0.025, 0.975],
        )
        scores[name] = dict(
            f1=float(F.mean()),
            wins=int((delta > 0).sum()),
            losses=int((delta < 0).sum()),
            delta95=ci.tolist(),
            cos=float(np.diag(sim).mean()),
            first=int((np.diag(sim) > (sim - 10 * np.eye(len(rows))).max(1)).sum()),
            support=score(get("grounded/cards.json"), a),
            answers=a,
        )
    output(
        out,
        dict(arms=scores, bank=record(w / "direct.json", True), exposure=exposure(w)),
    )


def blind(w, path):
    # The mapping stays separate from the sheet. Never infer agreement from an empty sheet.
    truth, arms = gather(w)
    items = [(i, name, v) for name, lines in arms.items() for i, v in enumerate(lines)]
    np.random.default_rng(342).shuffle(items)
    output(
        path / "grading.json",
        [
            dict(
                row=j,
                source=truth[i],
                output=v,
                supported=None,
                contradicted=None,
                unsupportedExtras=None,
            )
            for j, (i, _, v) in enumerate(items)
        ],
    )
    output(path / "key.json", [[j, i, name] for j, (i, name, _) in enumerate(items)])


if __name__ == "__main__":
    w = Path(sys.argv[1])
    if sys.argv[2] == "prepare":
        prepare(w)
    elif sys.argv[2] == "blind":
        blind(w, Path(sys.argv[3]))
    else:
        evaluate(w, Path(sys.argv[2]))
