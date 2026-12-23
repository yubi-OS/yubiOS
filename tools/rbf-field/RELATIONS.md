# Q41 · Review an inferred semantic relationship

[Study](../../papers/data/rbf-field/relations/REPORT.md) · [Equations](../../papers/data/rbf-field/MATH.md#semantic-roles) · [Q40 verified evidence](GROUNDED.md)

This local reader proposes an actor, action and patient. Use it for a single affirmative statement with exactly two distinct roster names and one of the twelve [known relations](../../papers/data/rbf-field/relations/patterns.tsv). Only an independent reviewer can confirm a proposal. The inference result always carries `verified: false`.

## Run an example

From the repository root use Python 3.12, NumPy and the [Q40 dependencies](GROUNDED.md) for rendering. No service credentials are needed to replay the archives.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/relation-run.py demo q40 0
python tools/rbf-field/relation-run.py demo q40 0 --source
python tools/rbf-field/relation-run.py demo transfer 2 --source
python tools/rbf-field/relation-review.py /tmp/PR342-Q41-review.html
```

Open the generated HTML locally to compare all three panels, inspect both directions and replay the source cost. The first example starts with one vector and the roster bank. The second permits the original sentence. The third shows a shared mistake on an invoice. The browser displays frozen decisions and joins the outcome key only for evaluation.

## A new statement

Create a JSON request with a list of candidate names and either `text` or a 1,024-number `vector`. For example, save the following as `/tmp/request.json`.

```json
{"names":["Leah","Mateo","Dina"],"text":"Mateo received a call from Leah."}
```

Run the two-marker path to keep name binding local.

```sh
mkdir -p /tmp/roles
python tools/rbf-field/relation-run.py prepare /tmp/request.json --markers-only > /tmp/roles/texts.json
```

Embed that ordered JSON array with Cloudflare Workers AI `@cf/baai/bge-m3` through your authorized ingestion process. The CLI is offline. Preserve every position, including duplicates. The two strings replace the roster names with Robin and Taylor in opposite assignments. Other sentence information remains visible to the embedding provider. Use approved sources only.

Write the raw vectors to `/tmp/roles/input.f32` as little-endian float32 in row order. Write a receipt alongside them. The following packages an existing raw bank.

```sh
python - <<'PY'
from pathlib import Path
import hashlib, json
root = Path("/tmp/roles")
raw = (root / "input.f32").read_bytes()
texts = json.loads((root / "texts.json").read_text())
assert len(raw) == 4096 * len(texts)
receipt = dict(model="@cf/baai/bge-m3", texts=texts, shape=[len(texts),1024],
               sha256=hashlib.sha256(raw).hexdigest())
(root / "input-receipt.json").write_text(json.dumps(receipt))
PY
python tools/rbf-field/relation-run.py infer /tmp/request.json /tmp/roles --markers-only
```

Omit `--markers-only` from both commands for the full comparison. With text, this also embeds the original statement and an active-voice bank of 12 × n × (n−1) roster hypotheses. With a vector request only the roster hypotheses need embedding. The ordered bank can be reused for that roster. Ensure a fixed model and roster order. A receipt checks bytes and ordering, never truth.

## Decision contract

* `request_source` means the expected improvement exceeds the fixed cost. Supply the corresponding statement through the source path. The pooled vote stays visible in `prior`.
* `needs_review` is a proposed relationship. The signed margin is relative to the alphabetically earlier name and is not a calibrated probability. Top verb scores are ridge scores. The source-only path has no pooled prior.
* `defer` withholds a sentence when the two source methods disagree or tie. Both raw guesses are available for inspection. `abstain` or a rejected request indicates missing or invalid support. Treat either as requiring review.
* Input names are simple title-case alphabetic tokens, 2–40 characters each, 2–32 names, excluding the reserved markers. The source parser expects a single period-terminated clause. It screens some uncertainty, negation and ambiguous mentions. It is not a general language validator. Unsupported predicates can be assigned to a known verb. Repeated mentions, pronouns, omitted names, negation, unseen verbs and arbitrary entities are outside the benchmark.
* The example output uses Q40's active-voice grammar. No inferred triple updates a verified ledger. Check against the original source before any use of Q40's verified fields. The source-request experiment scores the selected raw arm before the separate reviewer deferral rule.

## Offline reproduction

```sh
(cd papers/data/rbf-field/relations && sha256sum -c SHA256SUMS)
python tools/rbf-field/test-relations.py
python tools/rbf-field/relation-score.py replay
python tools/rbf-field/relation-run.py freeze /tmp/q41-locked.json
```

Replay refits from archived train and development data, checks all predictions and recomputes scores. The fit uses no external checkpoint. The optional freeze writes the primary and historical decisions without joining their answers. To reconstruct the ordered embedding arrays, use `relation-data.py prepare /tmp/q41` and `relation-transfer.py prepare /tmp/q41`. The paired archive, transfer freeze and score write modes modify study artifacts and are only for a deliberate new run. The two test binary pieces concatenate in numeric order. The training and development splits have separate files. Q40 reuses the archived challenge rows. No endpoint or hosted service is modified.
