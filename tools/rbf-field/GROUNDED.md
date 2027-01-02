# Q40 · Using verified evidence with Q39D and Q39E

[Study and limits](../../papers/data/rbf-field/grounded/REPORT.md) · [Math](../../papers/data/rbf-field/MATH.md#verified-evidence) · [Example request](../../papers/data/rbf-field/grounded/example.json)

From the repository root with Python 3.12, NumPy, SciPy, openpyxl and PyTorch (tested with 2.8.0 CPU), run the included example.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
data=papers/data/rbf-field/grounded
python tools/rbf-field/grounded.py E "$data/example.json" --counterfactual
```

The observed text is “A equals 1. B equals 8. A is less than B.” The signed field is +1 because B is larger. The counterfactual field is deliberately false for this observation and is only for auditing. Choose D for masked scoring or E for the causal verifier. All inference runs locally using the frozen Q39 files. No endpoint changes or network keys are required.

## Supply evidence

Build requests at the trusted ingestion boundary. Bind the original, finite, nonzero 1,024-component BGE-M3 vector to the evidence **before** joining records. The fingerprint is SHA-256 over little-endian float32 bytes. Use the same vector to decode. Supply a traceable source ID. A digest checks association and cannot certify a claim. Only pass trusted templates, concepts and evidence.

```python
# With tools/rbf-field on PYTHONPATH
from grounded import Grounded, fingerprint
import json
from pathlib import Path

request = json.loads(Path("papers/data/rbf-field/grounded/example.json").read_text())
v = request["vector"]
reader = Grounded("D")
print(reader.respond(v, request["evidence"]))
```

Each evidence object has `vector_sha256`, `source` and exactly one field group below. The CLI accepts one JSON object with `vector` and optional `evidence`. Missing evidence returns `abstain`. Invalid input fails the request. Python callers should catch ValueError for invalid claims. Never assemble a new binding simply to clear a mismatch.

| Fields | Meaning |
|---|---|
| `a`, `b` | Positive integers, decimal strings or rational strings such as `"1/8"`. Both amounts need the same unit. The reader returns canonical fractions, exact B/A and sign(B−A), then chooses one of two compatible sentences. |
| `actor`, `verb`, `patient` | Two distinct single names and one of the twelve verbs in [the challenge](../../papers/data/rbf-field/grounded/REVERSAL.md). For example Alex, pays, Jordan. The reader may say “Jordan is paid by Alex.” The actor remains Alex. |
| `concepts`, `templates`, `verified` | One to sixteen trusted copy slots and two alternatives. Each must use each zero-based slot exactly once. An upstream verifier selects index 0 or 1. Without a selection, the reader abstains. See [cards](../../papers/data/rbf-field/grounded/cards.json) for examples. Term and source hash are benchmark metadata. |

The returned `facts` object is authoritative. The scores are length-normalized model preferences among licensed sentences, never probabilities of correctness. Words missing from memory appear under `unseen`. Exact spellings survive through the copy slots. Contradictory structured selectors, duplicate JSON keys, malformed slots and mismatched vectors fail closed. The reader cannot detect a false, internally consistent assertion or fact-check arbitrary text in a template.

## Audit after re-embedding

Use `--counterfactual` only with amounts. Embed the observed and reversed texts in that exact order with Cloudflare Workers AI `@cf/baai/bge-m3`. Place both raw rows in `audit.f32` as little-endian float32 and write `audit-receipt.json` containing `model`, ordered `texts`, `shape` equal to [2,1024], and `sha256` over the binary file. See [return receipt format](../../papers/data/rbf-field/grounded/counter-receipt.json). Pass the directory via `--returns DIR`. The audit loads the original Q16 anchors and reports raw, counterfactual and half-difference scores. An `agrees` value of false flags review. Do not replace the exact sign with a neural estimate.

## Reproduce offline

```sh
(cd "$data" && sha256sum -c SHA256SUMS)
python tools/rbf-field/test-grounded.py
python tools/rbf-field/grounded-score.py replay
python tools/rbf-field/grounded-reverse.py replay
python tools/rbf-field/grounded-roles.py check
```

Use `check` instead of `replay` to recompute scores from saved choices only. To regenerate primary outputs in scratch space, run `python tools/rbf-field/grounded-run.py /tmp/q40`. Its two JSON string arrays give request order. Archive construction commands that write into the study directory are for deliberate refreshes only. For a refresh, embed the arrays, preserve raw bytes and matching receipts, review soft generations again, then write scores. The follow-up uses `grounded-reverse.py sources FILE`, `generate FILE` and `write` with challenge and counter banks in order. Each bank must preserve positional duplicates. CI reads frozen artifacts and needs no Cloudflare credentials.
