"""Assemble a private, SHA-checked Q54 inference kit from local research data.

Run python tools/rbf-field/q54_kit.py work53 work54 ssm-q54-kit.zip.
The package includes only authored examples and their generated candidates.
"""

import hashlib
import inspect
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import q54_decoder
import ssm_text
from q53_data import HERE, load, sha
from q54_feedback import Beam
from ssm_codec import pack
from ssm_pair import write_pair

RESULTS = HERE.parents[1] / "papers/data/rbf-field/q54"
MODULES = (
    "q53_adapt",
    "q53_model",
    "q54_model",
    "q54_constraints",
    "q54_scope",
    "q54_strict",
    "q54_feedback",
    "ssm_pair",
    "ssm_codec",
    "vector_codec",
)

GUIDE = """# SSM Q54 · Codec and evidence kit

## Run offline

Extract the ZIP and open a terminal in the ssm-q54 directory. Use Python 3.12.
The examples run on CPU. Package installation requires a network or a local
wheel cache. After installation the demo makes no network requests.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
```

The demo checks SHA256SUMS and both frame formats. It then generates captions
from the two vectors in example.sse. {feedback}
It finishes with three constrained readings for the same claim.
The checksum manifest detects damaged files. It cannot authenticate their origin.

## Source-preserving transport

```bash
python ssm_codec.py unpack example.ssm restored.txt restored.f32
python ssm_codec.py pack example.txt new.ssm --embedding example.f32
python ssm_codec.py pack example.txt fixed.ssm --embedding example.f32 --compact
python ssm_codec.py armor example.f32 printable.txt
python ssm_codec.py unarmor printable.txt recovered.f32
```

Choose new output paths each time. The full frame stores the compressed UTF-8
source and all 1,024 little-endian float32 BGE-M3 CLS coordinates. A compact
frame stores the exact source and quantized coordinates in 4,096 bytes, with
room for at most 1,999 compressed text bytes. Armor transports vector bytes
in printable form. When supplying embeddings, ensure the text matches the vector.

## Bare vector to text

```bash
python ssm_codec.py describe example.f32 caption.txt --weights decoder.npz
python q54_feedback.py example.f32 --weights decoder.npz
```

The first command decodes greedily. The second lists the greedy candidate
and unique beam candidates. The decoder was trained on
SICK captions. It can introduce, drop or reverse facts. Generated text and
semantic scores are unverified, even when similarity is high.

## Examine a judgment

```bash
python ssm_pair.py read example.sse --weights .
python ssm_pair.py read support.sse --weights . --strict
python ssm_pair.py read conflict.sse --weights . --strict
python ssm_pair.py read missing.sse --weights . --strict
```

The first example is the conflict passage for Q54 c19. Its reference claim
says the parade started before the ferry arrived. The passage says the ferry
landed ten minutes before the parade began. The other three records use Q54
l01. They ask whether Ada packed exactly 18 cartons. Weighing a carton and
packing it are separate events. The restricted counter assumes one total per
subject, verb and object. A null constraints result leaves the decision to
the learned classifier. Compare the trace with the actual passage.

## Opt-in Cloudflare requests

Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in the environment.
Only the following commands contact Workers AI. They send the supplied source,
generated candidates or the contents of pair.json and sentence windows to
@cf/baai/bge-m3 with CLS pooling. Use approved text only. Charges may apply.

```bash
python ssm_codec.py embed example.txt live.f32 --cloudflare
python q54_feedback.py live.f32 --weights decoder.npz --cloudflare
python ssm_pair.py write pair.json live.sse --cloudflare
python ssm_pair.py read live.sse --weights .
```

Edit pair.json to try a different passage and claim online. Local examples
keep their original cached vectors. Live embeddings may vary across requests.
This kit is for inference and includes standalone extracts of the decoder and
Cloudflare adapter. For methods and limitations see yubi-OS/yubiOS PR 342,
DATAFLOW.md and MATH.md at Q54.
"""


def demo():
    """Run the extracted kit without the repository or credentials."""
    import hashlib
    import json
    from pathlib import Path

    import numpy as np
    import torch
    from q53_model import load_weights
    from q54_decoder import decode
    from q54_feedback import Beam, choose
    from q54_model import classify
    from ssm_codec import armor, pack, unarmor, unpack
    from ssm_pair import infer, read_pair

    root = Path(__file__).resolve().parent
    for line in (root / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Checksum mismatch for {name}")

    source = (root / "example.txt").read_bytes()
    raw = (root / "example.f32").read_bytes()
    text, x = unpack((root / "example.ssm").read_bytes())
    if (
        text.encode() != source
        or x.tobytes() != raw
        or unarmor(armor(x)).tobytes() != raw
    ):
        raise ValueError("Lossless transport mismatch")
    fixed = pack(text, x, compact=True)
    compact_text, y = unpack(fixed)
    if compact_text.encode() != source or len(fixed) != 4096:
        raise ValueError("Compact transport mismatch")
    print(
        "Checksums and source recovery passed. Maximum compact coordinate error",
        float(abs(x - y).max()),
    )

    torch.set_num_threads(1)
    hybrid = load_weights(root / "hybrid.npz")
    with np.load(root / "contrast.npz", allow_pickle=False) as fh:
        model = dict(fh)
    p, h, bank = read_pair((root / "example.sse").read_bytes())
    if p != text or bank[p].tobytes() != raw:
        raise ValueError("Example pair does not match the standalone frame")
    print("Reference label for c19 is contradicted.")
    print("Original source", p, h)
    print(
        "Original learned decision", classify(p, h, bank, hybrid, model)["prediction"]
    )
    weights = root / "decoder.npz"
    beam = Beam(weights)
    proposal = {}
    selected = {}
    cache = {}
    feedback = (root / "passage.f32").is_file()
    for original, key in [(p, "passage"), (h, "claim")]:
        vec = bank[original]
        greedy = decode(weights, vec)[0]
        items = list(dict.fromkeys([greedy, *beam(vec)]))
        expected = json.loads((root / (key + ".json")).read_text(encoding="utf-8"))
        if items != expected:
            raise ValueError(
                "Beam changed. Use pinned CPU dependencies to replay this sample."
            )
        if not feedback:
            print(
                "Unverified greedy output",
                key,
                greedy,
                len(items),
                "candidate(s). Feedback requires --cloudflare.",
            )
            continue
        vectors = np.fromfile(root / (key + ".f32"), "<f4").reshape(-1, 1024)
        cache.update(zip(items, vectors, strict=True))
        result = choose(vec, items, vectors)
        proposal[key] = greedy
        selected[key] = result["caption"]
        print("Unverified feedback", key, result)
    results = [("greedy", proposal), ("feedback", selected)] if feedback else []
    for key, pair in results:
        label = classify(pair["passage"], pair["claim"], cache, hybrid, model)[
            "prediction"
        ]
        print(key, pair, "Learned decision", label)
    for name, label in [
        ("support", "supported"),
        ("conflict", "contradicted"),
        ("missing", "unknown"),
    ]:
        data = (root / (name + ".sse")).read_bytes()
        out = infer(data, hybrid, model, "strict")
        if not out["constraints"] or out["decision"] != label:
            raise ValueError(f"Ledger trace mismatch for {name}")
        print(name, label, out["constraints"]["trace"])


def checked(path, digest):
    if sha(path) != digest:
        raise ValueError(f"Unexpected file {path}")
    return path.read_bytes()


def bank(root, batches, prefix):
    rows = {}
    for tag, (text_hash, vector_hash) in batches.items():
        if not tag.startswith(prefix):
            continue
        items = json.loads(checked(root / (tag + ".json"), text_hash))
        vectors = np.frombuffer(
            checked(root / (tag + ".f32"), vector_hash), "<f4"
        ).reshape(-1, 1024)
        rows.update(zip(items, vectors, strict=True))
    return rows


def build(old, root, dest):
    import torch

    torch.set_num_threads(1)
    fit = load(RESULTS / "fit.json")
    decoder = load(RESULTS / "decoder-results.json")["files"]
    files = {
        "requirements.txt": b"numpy==2.3.5\nscipy==1.17.0\ntorch==2.9.1\n",
        "decoder.npz": checked(root / "decoder.npz", decoder["decoder.npz"]),
        "hybrid.npz": checked(old / "hybrid.npz", fit["historical"]["hybrid.npz"]),
        "contrast.npz": checked(root / "contrast.npz", fit["weights"]["contrast"]),
        "demo.py": (
            inspect.getsource(demo) + '\n\nif __name__ == "__main__":\n    demo()\n'
        ).encode(),
    }
    for name in MODULES:
        files[name + ".py"] = (HERE / (name + ".py")).read_bytes()
    files["ssm_text.py"] = (
        "import json, os, re\nfrom urllib.request import Request, urlopen\n\n"
        + inspect.getsource(ssm_text.cloudflare)
    ).encode()
    api = "import re\nimport torch\nimport numpy as np\nfrom torch import nn\nfrom torch.nn import functional as F\n"
    for k in ("PAD", "BOS", "EOS", "HIDDEN", "LIMIT", "BATCH"):
        api += f"{k} = {getattr(q54_decoder, k)}\n"
    for obj in (q54_decoder.unit, q54_decoder.Generator, q54_decoder.decode):
        api += "\n\n" + inspect.getsource(obj)
    files["q54_decoder.py"] = api.encode()

    panel = bank(root, load(RESULTS / "seal.json")["inputs"], "counter")
    ledger = bank(root, load(RESULTS / "ledger.json")["inputs"], "ledger")
    trial = next(r for r in load(HERE / "q54_ledger.json") if r["id"] == "l01")
    for k in ("support", "conflict", "missing"):
        files[k + ".sse"] = write_pair(trial[k], trial["claim"], ledger)

    row = next(r for r in load(HERE / "q54_counter.json") if r["id"] == "c19")
    p, h = row["conflict"], row["claim"]
    files["example.txt"] = p.encode()
    files["example.f32"] = panel[p].tobytes()
    files["example.ssm"] = pack(p, panel[p])
    files["example.sse"] = write_pair(p, h, panel)
    files["pair.json"] = (
        json.dumps({"passage": p, "claim": h}, indent=2) + "\n"
    ).encode()
    summary = root / "feedback.json"
    if summary.exists():
        vectors = bank(root, load(summary)["batches"], "loop")
        note = "Cached candidate vectors allow offline cosine ranking and a comparison of the resulting evidence judgments."
    else:
        vectors = None
        note = "This build includes candidate generation only offline. Use the explicit live feedback command below for cosine ranking."
    files["README.md"] = GUIDE.format(feedback=note).encode()
    beam = Beam(root / "decoder.npz")
    for text, name in [(p, "passage"), (h, "claim")]:
        row = panel[text]
        candidates = list(
            dict.fromkeys([*q54_decoder.decode(root / "decoder.npz", row), *beam(row)])
        )
        files[name + ".json"] = json.dumps(candidates, indent=2).encode()
        if vectors is not None:
            files[name + ".f32"] = (
                np.stack([vectors[c] for c in candidates]).astype("<f4").tobytes()
            )
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(content).hexdigest()}  {name}\n"
        for name, content in sorted(files.items())
    ).encode()
    with ZipFile(dest, "x", compression=ZIP_DEFLATED) as archive:
        for name, content in sorted(files.items()):
            archive.writestr(
                ZipInfo("ssm-q54/" + name), content, compress_type=ZIP_DEFLATED
            )
    print(dest, sha(dest), len(files), "files")


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
