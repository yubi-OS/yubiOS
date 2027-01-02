"""Build a private reader kit from local, authorized data after verification."""

import hashlib
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from coverage_audit import claim
from q48_data import digest, save
from q48_model import load
from q52_data import SPLIT, block
from q52_freeze import raw
from q52_model import D, Reader
from ssm_demo import demo

SRC = Path(__file__).resolve().parent
MODULES = [
    "ssm_cli",
    "ssm_demo",
    "ssm_text",
    "q52_model",
    "q51_model",
    "q51b_model",
    "semantic_packet",
    "vector_codec",
    "q50_data",
    "q49_data",
    "q48_data",
    "order_data",
    "axis_data",
]
GUIDE = """# Small Semantic Model · Q52

This is a research reader for directed claims with two named participants.
It runs on BGE-M3 CLS embeddings with 1,024 coordinates and a supplied event bank.
It cannot embed raw prose or independently establish facts.

## Run the two recorded cases

Extract this folder, open a terminal here and use Python 3.12.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python ssm_demo.py
```

The demo runs the default reader first, then the experimental selector.
It uses cached vectors and simulated sources from the first family in
each test panel. Neither an API key nor network inference is required. The
demo selects eight of sixteen observations, checks evidence for each chosen
slot and reads the verified short passive back from a separate Cloudflare
embedding pass. It also displays withheld claims and readback errors.
These two examples illustrate behavior. The full results are in DATAFLOW.md
on yubi-OS/yubiOS PR 342, section Q52.

## Try a new sentence

The optional ssm_text.py adapter sends your observation, reference sentences
and any verified passive text to Cloudflare Workers AI for embeddings. It
keeps the source record local. Usage may be billed to your Cloudflare account.
Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in your environment.
Only run this on content authorized for that service.

```bash
python ssm_text.py --cloudflare sample.json
```

The default reader withholds this sample because its proposed direction
disagrees with the simulated source. Try the experimental selector on the same input.

```bash
python ssm_text.py --cloudflare --experimental-selector sample.json
```

On the recorded vectors the selector proposed Sera as the actor and the passive
reader preserved the claim. Model responses may change. On the larger second
panel the selector made 5 more orientation errors than nearest. It is opt-in.
The default keeps nearest proposals and uses the corrected passive receiver.
The sample is a simulated source record. The adapter checks that the record
is for exactly the supplied observation. Omit record to get only an unverified
proposal. An independent source is required for verification. The application
is responsible for source authenticity, replay control and access policy.

## Use your own vectors

```bash
python ssm_cli.py keys events.json
python ssm_cli.py propose query.json --weights reader.npz
python ssm_cli.py acquire batch.json --weights reader.npz
python ssm_cli.py verify sourced.json --weights reader.npz
python ssm_cli.py readback return.json --weights reader.npz
```

Start with the included events.json. Each event gives two names and a verb
that works unchanged in the past tense and passive. Use the optional key_verbs
for reference paraphrases. The keys command prints 20 reference sentences
per event. Embed those strings in order with Cloudflare @cf/baai/bge-m3,
pooling cls. Use the same model for the input observation and the return.

For query.json add bank (events × 20 × 1024) and vector (1024 floats) to the
events object. Keep raw float32 values for evidence binding. Slots 2i and
2i+1 mean the forward and reverse roles in event i. A proposal is unverified.
Confidence is a ranking score, not a factual probability.

For batch.json replace vector with vectors (one row per observation) and add
an integer budget. Optional fallback contains one unique priority per row,
lower first. The study used Q48 ranks. If omitted the fallback is input order.
Both CLIs accept --experimental-selector. The default preserves the supplied
priority order within rounds. The experimental selector ranks by estimated
value when any row switches direction. The acquire command selects checks but never emits verified statements.

For sourced.json supply the original query plus an evidence object from an
independent trusted source. Its fields are source, vector_sha256 (SHA-256 of
the raw little-endian float32 observation), and claims, an array of records.
Each claim has event "Report", actor, verb, patient and a boolean negative.
A digest detects a mismatch. It does not authenticate sources. Never copy
the proposed claim into the evidence to manufacture verification.
The verify command emits text only on an exact affirmative match.

For return.json embed the emitted text independently and provide the original
bank, events and this new vector only. Compare the resulting slot with the
verified claim outside the receiver. The readback rule expects the exact
short passive construction. It is unsuitable for arbitrary generated prose.
"""


def build(root, folder):
    assert digest(root / "reader.npz") == load(D / "fit.json")["weights"]
    for name in MODULES:
        shutil.copyfile(SRC / (name + ".py"), folder / (name + ".py"))
    shutil.copyfile(root / "reader.npz", folder / "reader.npz")
    (folder / "README.md").write_text(GUIDE)
    (folder / "requirements.txt").write_text("numpy==2.3.5\nscipy==1.17.0\n")
    example = (
        "The bulletin states that Sera and Milon met, and the former helped the latter."
    )
    save(
        folder / "sample.json",
        {
            "events": [["Sera", "helped", "Milon"]],
            "key_verbs": ["assisted"],
            "observation": example,
            "record": {
                "source": "example-only",
                "observation": example,
                "claims": [claim(("Sera", "helped", "Milon"))],
            },
        },
    )
    groups = load(root / "groups.json")
    rerun = np.vstack(
        [
            np.fromfile(root / f"return{j}.f32", "<f4").reshape(-1, 1024)
            for j in range(0, len(groups), 240)
        ]
    )
    reader = Reader(root / "reader.npz")
    for i, name in [(0, "primary"), (SPLIT, "replication")]:
        z = raw(root, i)
        _, pools, events, state, ids, q = block(i)
        pool = pools["mixed"]
        out = load(root / f"{i}.blind")
        visible = [events[ids[j]] for j in range(0, len(ids), 2)]
        if i == 0:
            from q52_data import PRED

            save(
                folder / "events.json",
                {"events": visible, "key_verbs": [PRED[i][1]] * 5},
            )
        evidence = []
        for j in pool:
            text, t, *_ = q[j]
            status = state[t // 2] if t >= 0 else "unknown"
            facts = (
                [claim(events[t])]
                if status == "yes"
                else (
                    [claim(events[t]), claim(events[t ^ 1])]
                    if status == "conflict"
                    else [claim(events[0], True)]
                    if text.startswith("It is false")
                    else []
                )
            )
            evidence.append(
                {
                    "source": f"test-{i}-{j}",
                    "vector_sha256": hashlib.sha256(z[100 + j].tobytes()).hexdigest(),
                    "claims": facts,
                }
            )
        y = np.zeros_like(z[158:])
        for k, (family, slot, _, _) in enumerate(groups):
            if i == family:
                y[slot] = rerun[k]
        np.savez_compressed(
            folder / (name + ".npz"),
            bank=z[:100].reshape(5, 20, 1024),
            vectors=z[np.array(pool) + 100],
            returns=y,
        )
        save(
            folder / (name + ".json"),
            {
                "events": visible,
                "queries": [q[j][0] for j in pool],
                "evidence": evidence,
                "texts": block(i)[0][158:],
                "slots": [out["slots"]["selector"][j] for j in pool],
                "nearestSlots": [out["slots"]["nearest"][j] for j in pool],
                "nearestChecks": [
                    pool.index(j) for j in out["plans"]["mixed"]["nearest"]
                ],
                "checks": [pool.index(j) for j in out["plans"]["mixed"]["selector"]],
                "fallback": [out["ranks"]["old"][j] for j in pool],
            },
        )
        demo(folder, name, reader, False)
        demo(folder, name, reader, True)
    save(
        folder / "checksums.json",
        {p.name: digest(p) for p in sorted(folder.iterdir()) if p.is_file()},
    )


if __name__ == "__main__":
    with (
        TemporaryDirectory() as temp,
        ZipFile(sys.argv[2], "w", compression=ZIP_DEFLATED) as z,
    ):
        path = Path(temp)
        build(Path(sys.argv[1]), path)
        for f in sorted(path.iterdir()):
            z.write(f, "ssm/" + f.name)
