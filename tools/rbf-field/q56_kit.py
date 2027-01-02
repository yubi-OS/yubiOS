"""Build the private Q56 inference kit from the original Q55b release.

python tools/rbf-field/q56_kit.py work55/release/ssm-q55 work56/direction.npz work56/ssm-q56 ssm-q56-kit.zip
"""

import hashlib
import inspect
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

MANIFEST = "f55395c150d0d8aefd4ee2910aeb62ab0e9647a1446ab0231cc1e26c79a90921"
HERE = Path(__file__).resolve().parent

README = """# SSM Q56 · Local inference

This kit runs the Q55b generators with two selectors on the same ordered
candidates. Q56 uses evidence about the direction of a transfer. The Q55b
baseline chooses the largest cosine after re-embedding each candidate.
Both use a single incoming vector per endpoint.

## Run the offline demo

Open a terminal in the extracted ssm-q56 folder. The tested setup uses
Linux, Python 3.12, CPU PyTorch, NumPy and SciPy. Install from a wheel
cache or a networked package index if needed.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
```

The demo checks file hashes and lossless packet restoration, reads the
original statements, compares both selectors on four bare vectors, and
checks judgments for a paraphrase, a denial and a reverse transfer.
The examples are controlled regression checks. They cannot establish
accuracy on new descriptions. File checksums detect accidental damage.

## Compare the selections

```bash
python ssm.py decode passage.f32 --weights .
python ssm.py decode passage.f32 --weights . --cache generated.json --selector cosine
python ssm.py decode passage.f32 --weights . --cache generated.json --selector q56
python ssm.py judge passage.f32 same.f32 --weights . --cache generated.json
python ssm.py judge passage.f32 negated.f32 --weights . --cache generated.json --selector q56
python ssm.py judge passage.f32 reversed.f32 --weights . --cache generated.json --conservative
```

Decoding without feedback only lists proposals. With feedback, the default
`--selector auto` loads Q56 when direction.npz is present and uses cosine in a
legacy kit without those weights. Choose `--selector q56` to require Q56.
Choose `--selector cosine` to reproduce the earlier selector. Selection cannot
add candidates. Inspect the selected text, actor, recipient, quantity, item,
action and negation. A correct judgment can conceal reversed roles when both
endpoints are wrong in the same way.

In this limited transfer grammar each actor, recipient, action and item has
one nonnegative total. A denial excludes only the given count. A transfer in
the other direction is a separate fact. Unknown means both answers are
consistent with the evidence. Conservative mode abstains unless both selected
sentences have event frames and cosine at least 0.9995. Abstention requests
the original evidence. Neither a high score nor an accepted result verifies
an inferred fact. Without conservative mode the learned reader handles
pairs outside the two-frame case. General prose and captions can lose facts.

## Keep exact source evidence

```bash
python ssm.py pack passage.txt original.ssm --embedding passage.f32
python ssm.py unpack original.ssm restored.txt restored.f32
python ssm.py write same.json evidence.sse --cache source.json
python ssm.py read evidence.sse --events
python ssm.py read evidence.sse --weights .
```

Use fresh output paths and vectors corresponding to the supplied text.
The default SSM1 packet preserves UTF-8 bytes and vector bits. Compact
mode rounds the vector. SSE1 stores two texts, their vectors and windows.
The `--events` reader uses the stored text and abstains outside the supported
grammar. The learned source reader uses the stored pair and weights.
Neither path uses the feedback selector.

## New inputs

Bare inputs are 1,024 little-endian float32 coordinates from Cloudflare
BGE-M3 CLS. An offline cache holds a JSON list of unique strings plus a
same-stem .f32 matrix in that order. The supplied generated cache covers
the demo candidates and windows only. New observations may need more
entries. A missing entry stops inference without a network fallback.

For live use, configure CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN
in your shell and use only data approved for Cloudflare Workers AI. Calls
may incur charges. Embed submits the original text. Live feedback submits
generated hypotheses and any necessary windows. Live results may vary.

```bash
python ssm.py embed my-passage.txt my-passage.f32 --cloudflare
python ssm.py embed my-claim.txt my-claim.f32 --cloudflare
python ssm.py judge my-passage.f32 my-claim.f32 --weights . --selector q56 --cloudflare
```

The structured vocabulary in q55_frames.py has 16 people, six actions,
ten items and counts 2 through 11. Keep the source for factual decisions.
See PR 342 on yubi-OS/yubiOS for the controlled and independent evaluations.
"""


def demo():
    """Keep the Q55b transport and reader checks, then compare the two selectors."""
    import io
    import json
    from contextlib import redirect_stdout
    from pathlib import Path

    import source_checks

    source_checks.demo()
    from ssm import main

    root = Path(__file__).resolve().parent

    def decode(key, mode):
        args = [
            "decode",
            str(root / (key + ".f32")),
            "--weights",
            str(root),
            "--cache",
            str(root / "generated.json"),
            "--selector",
            mode,
        ]
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(args)
        if code:
            raise RuntimeError(f"{mode} selection failed for {key}")
        return json.loads(out.getvalue())

    print()
    for name in ("passage", "same", "negated", "reversed"):
        q56 = decode(name, "q56")
        baseline = decode(name, "cosine")
        if decode(name, "auto") != q56 or baseline["options"] != q56["options"]:
            raise ValueError(f"selector dispatch or candidate mismatch for {name}")
        text = (root / (name + ".txt")).read_text(encoding="utf-8")
        for result in (q56, baseline):
            pick = result["selected"]
            if pick["verified"] or pick["caption"] != text:
                raise ValueError(f"unexpected demo return for {name}")
        print("Q56 and cosine agree on", text)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def build(source, direction, directory, archive=None):
    manifest = (source / "SHA256SUMS").read_bytes()
    if digest(manifest) != MANIFEST:
        raise ValueError("expected the original Q55b inference kit")
    files = {}
    for line in manifest.decode().splitlines():
        expected, name = line.split("  ", 1)
        blob = (source / name).read_bytes()
        if digest(blob) != expected:
            raise ValueError(f"changed Q55b file {name}")
        files[name] = blob
    files["source_checks.py"] = files.pop("demo.py")
    files["demo.py"] = (
        inspect.getsource(demo) + '\n\nif __name__ == "__main__":\n    demo()\n'
    ).encode()
    files["README.md"] = README.encode()
    for name in ("ssm.py", "q56_select.py"):
        files[name] = (HERE / name).read_bytes()
    files["direction.npz"] = direction.read_bytes()
    files["SHA256SUMS"] = "".join(
        f"{digest(blob)}  {name}\n" for name, blob in sorted(files.items())
    ).encode()
    directory.mkdir(parents=True)
    for name, blob in files.items():
        (directory / name).write_bytes(blob)
    if archive is not None:
        with ZipFile(archive, "x") as out:
            for name, blob in sorted(files.items()):
                out.writestr(
                    ZipInfo("ssm-q56/" + name), blob, compress_type=ZIP_DEFLATED
                )
        print(archive, digest(archive.read_bytes()), len(files), "files")


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
