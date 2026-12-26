"""Build the private Q53 reader. Also check Python-facing requests against frozen predictions."""

import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from q53_adapt import spans
from q53_data import HERE, KEYS, D, load, save, sha
from q53_follow import read as bank_for
from q53_follow import split
from q53_model import LABELS
from ssm_evidence import models, read
from ssm_infer import process

GUIDE = """# SSM / Q53 research reader

This reader ranks English passages and estimates whether the closest one supports, contradicts or leaves a claim unresolved. It does not know whether a source is true or whether the collection contains a relevant answer. Inspect the quoted evidence. Neither the cosine nor the output score is a verification.

## Offline trial

Open the extracted ssm folder in a terminal. Use Python 3.12.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python ssm_trial.py
python ssm_trial.py --case 1
python ssm_evidence.py sample.json
python ssm_infer.py baseline.json
```

The trial runs all 180 new claims and can inspect any one by index from 1 to 180. Each is scored alone with its assigned passage. The sample search uses a sentence-aware adapter and returns the three closest passages verbatim, their original indices, similarity scores and a set of possible labels. It abstains on retrieval ties or when the set has zero or multiple labels. An 'unknown' label means insufficient evidence for either answer. Abstention means the model withheld a decision. The baseline command runs the SICK-only experimental reader on the same observation. Cached vectors allow both to run without a network connection. Do not edit text while keeping the old vectors.

## Your own claims

Edit live.json to supply claim and either passage (string) or passages (array). Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in the calling environment. The following opt-in commands send the supplied texts to Cloudflare Workers AI for BGE-M3 CLS embeddings. The sentence-aware reader may also send windows from the top passage. Account charges may apply. Send only approved data.

```bash
python ssm_evidence.py live.json --cloudflare
python ssm_infer.py live.json --cloudflare
```

Accepts up to 128 passages, 8,192 characters per text and 65,536 total. Use shorter passages for faithful embedding. Inputs are expected in English. For offline use add vectors in [claim, *passages] order. These are 1,024-coordinate CLS arrays, one per input. For ssm_evidence.py also include windows, mapping the remaining sentences of the highest ranked passage to their vectors. Sentence boundaries are defined in q53_adapt.spans. The caller is responsible for binding vectors to text and checking the source.

## Limits

The base hybrid scored 4,273/4,927 across disjoint SICK sentence groups, but just 101/288 on two new passage panels with the assigned evidence. The adapter then used those panels for training and calibration. On 180 further claims, forced decisions improved from 67 to 86 correct. Only seven sets singled out an answer, of which six were right. Candidate sets contained the correct label on 160/180. The model remains experimental. Do not automate consequential decisions with it.

See yubi-OS/yubiOS PR 342, DATAFLOW.md and MATH.md, section Q53. This kit contains fitted parameters and a small demonstration. A separate research archive supports the full replay. No Q52 source verifier is invoked.
"""


def build(root, dest):
    from tempfile import TemporaryDirectory

    train, cal, test = split()
    v = bank_for(root)
    w, adapter = models(root)
    assert sha(root / "hybrid.npz") == load(D / "fit.json")["standalone"]
    assert sha(root / "adapter.npz") == load(D / "followup-seal.json")["adapter.npz"]
    held = load(root / "followup-blind.json")
    allpass = [r["passage"] for r in train + cal + test]
    counts = {
        "given": 0,
        "retrieval": 0,
        "joint": 0,
        "selected": 0,
        "selectedCorrect": 0,
    }
    err = 0.0

    def embed(texts):
        return np.stack([v[s] for s in texts])

    for j, row in enumerate(test):
        p = row["passage"]
        for y, key in enumerate(KEYS):
            h = row[key]
            i = 3 * j + y
            given = {"claim": h, "passage": p}
            a = process(given, w, embed)
            b = read(given, w, adapter, embed)
            for k, prob in [
                ("original", a["candidates"][0]["probabilities"]),
                ("windows", b["scores"]),
            ]:
                err = max(
                    err, float(abs(np.asarray(list(prob.values())) - held[k][i]).max())
                )
            assert not b["verified"]
            counts["given"] += int(max(b["scores"], key=b["scores"].get) == LABELS[y])
            counts["selected"] += int(b["decision"] != "abstain")
            counts["selectedCorrect"] += int(b["decision"] == LABELS[y])
            # CLI supports at most 128 passages. Rank both halves and join their finalists.
            finals = []
            for start in (0, 78):
                a = process(
                    {"claim": h, "passages": allpass[start : start + 78]}, w, embed
                )
                finals.extend(r["passage"] for r in a["candidates"])
            d = read({"claim": h, "passages": finals}, w, adapter, embed)
            best = d["evidence"][0]["text"]
            assert allpass.index(best) == held["retrieved"][i]
            counts["retrieval"] += int(best == p)
            counts["joint"] += int(
                best == p and max(d["scores"], key=d["scores"].get) == LABELS[y]
            )
    assert err < 1e-4
    expected = load(D / "followup-results.json")
    assert counts == {
        "given": expected["windows"]["hits"],
        "retrieval": expected["retrieved"],
        "joint": expected["windows"]["joint"],
        "selected": expected["setCounts"][1],
        "selectedCorrect": expected["singletonCorrect"],
    }
    counts["maxError"] = err
    save(root / "cli.json", counts)
    with TemporaryDirectory() as tmp, ZipFile(dest, "w", compression=ZIP_DEFLATED) as z:
        folder = Path(tmp)
        p = test[0]["passage"]
        h = test[0][KEYS[0]]
        passages = [test[10]["passage"], p, test[20]["passage"], test[30]["passage"]]
        example = {"claim": h, "passages": passages}
        save(folder / "live.json", example)
        example["vectors"] = embed([h, *passages]).tolist()
        save(folder / "baseline.json", example)
        sample = {
            **example,
            "windows": {
                s: v[s].tolist()
                for a in passages
                for s in spans(a)
                if s not in passages
            },
        }
        save(folder / "sample.json", sample)
        assert read(sample, w, adapter)["evidence"][0]["text"] == p
        cases = [
            {"passage": r["passage"], "claim": r[key], "label": LABELS[j]}
            for r in test
            for j, key in enumerate(KEYS)
        ]
        strings = sorted(
            {s for c in cases for s in [c["claim"], c["passage"], *spans(c["passage"])]}
        )
        save(
            folder / "trial.json",
            {
                "texts": strings,
                "cases": cases,
                "expected": [
                    expected["original"]["hits"],
                    counts["given"],
                    counts["selected"],
                    counts["selectedCorrect"],
                    expected["containsTruth"],
                ],
            },
        )
        np.savez(folder / "trial.npz", bank=embed(strings))
        for name in [
            "ssm_trial",
            "ssm_infer",
            "ssm_evidence",
            "ssm_cli",
            "ssm_text",
            "q53_model",
            "q53_adapt",
        ]:
            z.write(HERE / f"{name}.py", f"ssm/{name}.py")
        for name in ["hybrid.npz", "adapter.npz"]:
            z.write(root / name, "ssm/" + name)
        for f in sorted(folder.iterdir()):
            z.write(f, "ssm/" + f.name)
        z.writestr("ssm/requirements.txt", "numpy==2.3.5\nscipy==1.17.0\n")
        z.writestr("ssm/README.md", GUIDE)
    print(counts)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
