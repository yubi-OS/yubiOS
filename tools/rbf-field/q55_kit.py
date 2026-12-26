"""Package a private, offline Q55 CLI with four synthetic examples.

python tools/rbf-field/q55_kit.py work53 work54 work55 ssm-q55-kit.zip
"""

import hashlib
import inspect
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import ssm_text
import torch
from q53_adapt import spans
from q53_data import HERE, load, sha
from q54_kit import RESULTS as Q54
from q54_kit import bank, checked
from q55_frames import ITEMS, PAST, PEOPLE, challenge
from q55b_generate import Generator

Q55 = Q54.parent / "q55"
MODULES = (
    "ssm",
    "ssm_pair",
    "ssm_codec",
    "vector_codec",
    "q53_model",
    "q53_adapt",
    "q54_model",
    "q54_constraints",
    "q54_strict",
    "q54_scope",
    "q54_decoder",
    "q54_feedback",
    "q55_frames",
    "q55_generate",
    "q55b_generate",
    "q55_logic",
)
EXAMPLES = {
    "passage": "g00-0000",
    "same": "g00-0001",
    "negated": "g00-0101",
    "reversed": "g00-1001",
}

README = """# SSM Q55 · Local inference

Use `judge --conservative` to abstain unless both independently selected
texts are event frames and both cosine scores reach 0.9995. Abstention asks
for the source. An unknown verdict means the stated facts permit both answers.
Even accepted judgments are conditional on the frame and single-total assumption.

Extract the ZIP and open a terminal in the ssm-q55 folder. The tested
environment is Linux, Python 3.12, CPU PyTorch, NumPy and SciPy. Install
packages from a local wheel cache or a networked package index first.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
```

The demo checks file digests and runs the CLI offline. It compares two
ways of handling one observation and three related claims. These examples
use a pair of names withheld together from event training. Inspect the
recovered actors and quantities alongside each judgment. Correct judgments
can occur even when both generated sentences have the same role error.
The SHA256SUMS file can reveal damage. It does not prove authorship.

## Decode and judge bare vectors

```bash
python ssm.py decode passage.f32 --weights .
python ssm.py decode passage.f32 --weights . --cache generated.json
python ssm.py judge passage.f32 same.f32 --weights . --cache generated.json
python ssm.py judge passage.f32 negated.f32 --weights . --cache generated.json
python ssm.py judge passage.f32 reversed.f32 --weights . --cache generated.json
```

The first command returns candidate strings. The other commands use
re-embedded candidates and the Q54 cosine selector. The generator sees
one vector at a time. The generated cache contains candidate strings and
their sentence windows, embedded separately from the examples. The same
wording can appear in both caches if a candidate reproduces a source.
No reference label is used to rank candidates.

The three reference relationships are support (passive restatement),
contradiction (denial of the stated quantity) and unknown (reverse
direction). These labels describe the intended ledger interpretation.
Actual predictions can differ. The ledger treats the count as a single
nonnegative integer per actor, recipient, verb and item. A denial excludes
only the stated count. The reverse transfer is independent. If either
endpoint lacks an event frame, the learned reader handles both generated
sentences. Every result is unverified.

## Keep the original evidence

```bash
python ssm.py pack passage.txt original.ssm --embedding passage.f32
python ssm.py unpack original.ssm restored.txt restored.f32
python ssm.py write same.json evidence.sse --cache source.json
python ssm.py read evidence.sse --weights .
python ssm.py read evidence.sse --events
```

Choose fresh output paths. The full SSM1 packet stores compressed UTF-8
and all vector bits. Only use offline vectors that correspond to their
supplied texts. The optional --compact flag preserves the text but rounds
the vector. SSE1 stores a passage, claim and sentence windows. The read
command classifies the supplied source with the Q54 reader, which can
disagree with the judgment from decoded event frames. The --events option
uses only the two stored canonical sentences and abstains on unfamiliar syntax.

## Scope and input formats

Bare inputs are 1,024 little-endian float32 coordinates from Cloudflare
BGE-M3 CLS. Each cache consists of a JSON list of unique strings and a
same-stem .f32 matrix in list order. The example caches cover only these
four observations and their generated candidates. Other input vectors or
changes to the software stack can require new cache entries.

The router chooses among three generators trained on synthetic transfer
events, historical Q53/Q54 prose and SICK captions. The structured event
inventory is limited to these values.

- Names include {people}.
- Actions include {verbs}.
- Items include {items}.
- Counts range from 2 through 11. Voice and negation vary.

The controlled benchmark recovered all 256 preformatted messages. On 80
independently worded descriptions with the same vocabulary, 59 returned
all six fields correctly, 14 swapped the two people, and the conservative
gate accepted none. The gate limits use to very close returns. It cannot
verify identity. Use the stored source for any factual decision.

The prose and caption routes can invent or omit information. Routing and
cosine scores are not calibrated confidence levels. Keep original messages
for any use requiring fidelity. The research PR contains the study
protocol and evaluation. This kit is for inference.

## Optional live use

Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in your shell to enable
explicit live requests. Only submit text approved for Cloudflare Workers
AI. Calls may incur charges. Embed sends the source text. Decode and judge
with --cloudflare send generated candidates and any required windows.
The model is @cf/baai/bge-m3 with CLS pooling. Live vectors can vary.

```bash
python ssm.py embed my-passage.txt my-passage.f32 --cloudflare
python ssm.py embed my-claim.txt my-claim.f32 --cloudflare
python ssm.py judge my-passage.f32 my-claim.f32 --weights . --cloudflare
```
"""


def demo():
    """Run commands through the same entry point as python ssm.py."""
    import hashlib
    import io
    import json
    import tempfile
    from contextlib import redirect_stdout
    from pathlib import Path

    root = Path(__file__).resolve().parent
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {name}")

    from ssm import main

    def run(*args):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main([str(arg) for arg in args])
        if code != 0:
            raise RuntimeError(f"ssm {args[0]} failed")
        if stdout.getvalue().strip():
            return json.loads(stdout.getvalue())
        return None

    with tempfile.TemporaryDirectory() as tmp:
        packet = Path(tmp) / "demo.ssm"
        restored = Path(tmp) / "restored.txt"
        raw = Path(tmp) / "restored.f32"
        run("pack", root / "passage.txt", packet, "--embedding", root / "passage.f32")
        run("unpack", packet, restored, raw)
        if (
            restored.read_bytes() != (root / "passage.txt").read_bytes()
            or raw.read_bytes() != (root / "passage.f32").read_bytes()
        ):
            raise ValueError("Lossless packet mismatch")
        print("Checksums, source bytes and original vector bits match.")
        print("Source", restored.read_text(encoding="utf-8"))
        args = ("--weights", root, "--cache", root / "generated.json")
        result = run("decode", raw, *args)
        print("Generated", result["selected"]["caption"])
        for key, label in (
            ("same", "supported"),
            ("negated", "contradicted"),
            ("reversed", "unknown"),
        ):
            pair = root / (key + ".json")
            source = json.loads(pair.read_text(encoding="utf-8"))
            archive = Path(tmp) / (key + ".sse")
            run("write", pair, archive, "--cache", root / "source.json")
            original = run("read", archive, "--weights", root)
            if any(original[name] != source[name] for name in ("passage", "claim")):
                raise ValueError("Source pair mismatch")
            direct = run("read", archive, "--events")
            judged = run("judge", raw, root / (key + ".f32"), *args, "--conservative")
            if direct["decision"] != label or judged["decision"] != label:
                raise ValueError(f"event judgment mismatch for {key}")
            if (
                judged["verified"]
                or judged["premise"]["selected"] != result["selected"]
            ):
                raise ValueError("Inconsistent or verified generation")
            print()
            print("Claim", source["claim"])
            print("Generated", judged["claim"]["selected"]["caption"])
            print(
                "Reference",
                label,
                "| Source event",
                direct["decision"],
                "| Learned source reader",
                original["decision"],
                "| Bare vectors",
                judged["decision"],
                "via",
                judged["reader"],
                "(unverified)",
            )


def as_json(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def cache(files, name, strings, lookup):
    keys = sorted(strings)
    matrix = np.stack([lookup[k] for k in keys]).astype("<f4")
    if (
        matrix.shape != (len(keys), 1024)
        or not np.isfinite(matrix).all()
        or np.any(np.linalg.norm(matrix, axis=1) < 1e-8)
    ):
        raise ValueError("invalid cache vectors")
    files[name + ".json"] = as_json(keys)
    files[name + ".f32"] = matrix.tobytes()


def contents(old, prior, root):
    torch.set_num_threads(1)
    seal = load(root / "seal.json")
    fit = load(Q55 / "fit.json")
    historical = load(Q54 / "fit.json")
    if sha(Q55 / "fit.json") != seal["sha256"]["fit.json"]:
        raise ValueError("wrong Q55 fit")
    files = {name + ".py": (HERE / (name + ".py")).read_bytes() for name in MODULES}
    files["ssm_text.py"] = (
        "import json, os, re\nfrom urllib.request import Request, urlopen\n\n"
        + inspect.getsource(ssm_text.cloudflare)
    ).encode()
    for n in ("event.npz", "language.npz", "decoder.npz"):
        files[n] = checked(root / n, fit["models"][n])
    files["roles.npz"] = checked(
        root / "roles.npz", load(Q55 / "replication-fit.json")["roles"]
    )
    files["hybrid.npz"] = checked(
        old / "hybrid.npz", historical["historical"]["hybrid.npz"]
    )
    files["contrast.npz"] = checked(
        prior / "contrast.npz", historical["weights"]["contrast"]
    )
    files["requirements.txt"] = b"numpy==2.3.5\nscipy==1.17.0\ntorch==2.9.1\n"
    files["demo.py"] = (
        inspect.getsource(demo) + '\n\nif __name__ == "__main__":\n    demo()\n'
    ).encode()
    files["README.md"] = README.format(
        people=", ".join(PEOPLE), verbs=", ".join(PAST), items=", ".join(ITEMS)
    ).encode()

    sample = {
        row["id"]: row["text"] for row in challenge() if row["id"] in EXAMPLES.values()
    }
    source = bank(root, seal["eval"], "eval")
    model = Generator(root)
    requested = set()
    for name, rid in EXAMPLES.items():
        s = sample[rid]
        vector = source[s]
        files[name + ".txt"] = s.encode()
        files[name + ".f32"] = vector.tobytes()
        if name != "passage":
            files[name + ".json"] = as_json(
                {"passage": sample[EXAMPLES["passage"]], "claim": s}
            )
        for candidate in model.propose(vector)["options"]:
            t = candidate["text"]
            requested.update([t, *spans(t)])
    cache(files, "source", {t for s in sample.values() for t in [s, *spans(s)]}, source)
    selected = bank(root, seal["pick"], "pick")
    selected.update(
        bank(root, load(root / "replication-seal.json")["verify"], "verify")
    )
    cache(files, "generated", requested, selected)
    return files


def build(old, prior, root, dest):
    files = contents(old, prior, root)
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(blob).hexdigest()}  {k}\n"
        for k, blob in sorted(files.items())
    ).encode()
    with ZipFile(dest, "x", compression=ZIP_DEFLATED) as archive:
        for name, blob in sorted(files.items()):
            archive.writestr(
                ZipInfo("ssm-q55/" + name), blob, compress_type=ZIP_DEFLATED
            )
    print(dest, sha(dest), len(files), "files")


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
