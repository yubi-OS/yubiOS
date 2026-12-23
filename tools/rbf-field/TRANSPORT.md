# Run Q44 · Selective transport through text

[Report](../../papers/data/rbf-field/transport/REPORT.md) · [Plan](../../papers/data/rbf-field/transport/PLAN.md) · [Mathematics](../../papers/data/rbf-field/MATH.md#transport) · [Offline review](../../papers/data/rbf-field/transport/review.html)

Use the full PR checkout, including Q39 weights, Q41 training banks, Q43 forms and the Schema.org frame. CPU replay used Python 3.12.16, PyTorch 2.8.0+cpu, NumPy 2.3.5 and SciPy 1.17.0. Run from the repository root with assertions enabled. No credentials, inference calls or model downloads are required for the replay. Open the downloaded review.html directly to inspect individual failures and layer changes.

## Quick check

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
t=tools/rbf-field
d=papers/data/rbf-field/transport
(cd "$d" && sha256sum -c SHA256SUMS)
python "$t/test-transport.py"
python "$t/test-formation.py"
python "$t/test-relations.py"
python "$t/transport_review.py" new 30
python "$t/transport_review.py" new 30 --retry
```

With Playwright and Chromium available, run `python "$t/test-transport-review.py"`. Set CHROMIUM to an installed Chromium path if needed. It checks the two panels, all outcome filters and navigation at widths 375 and 1250. [Run log](../../papers/data/rbf-field/transport/tests.txt).

## Recompute in a clean copy

The commands overwrite tracked derived results in that copy. Use the same variables and environment as above. Numerical library differences may change last digits or break near ties. Inspect differences before changing any receipt.

```sh
set -e
work=$(mktemp -d)
python "$t/transport_data.py" prepare "$work"
python "$t/transport_free.py" prepare "$work"
python "$t/transport_free.py" predict "$work"
python "$t/transport_roles.py" "$work"
python "$t/transport_score.py"
python "$t/transport_audit.py"
for phase in prepare predict score
do
  python "$t/transport_retry.py" "$phase" "$work"
done
python "$t/transport_review.py" build
(cd "$d" && sha256sum -c SHA256SUMS)
```

Each request file in the temporary directory is a JSON string array. The pinned banks already supply its responses. **For a new measurement** use a separate output copy, remove only the banks to be regenerated there and record the new provenance. At each boundary embed the ordered strings with Cloudflare @cf/baai/bge-m3, pooling cls, in batches of at most 48. Save the concatenated rows in the temporary directory as NAME.f32 (little-endian float32, 1024 columns). Before the next command use `python "$t/transport_data.py" archive "$work" NAME`. The archive command checks shapes and rejects replacement of changed pinned bytes. Keep each final pass independent of the earlier candidate encodings.

| After | New request arrays | Purpose |
|---|---|---|
| data prepare | new, styles, priorstyles | Queries, marker assignments, anchors and alternative wording |
| free prepare | open | Unique newly generated outputs |
| free predict | echo | Locked free selections |
| roles | readback | Locked role texts across all arms |
| retry prepare | retry | Additional expressions only for observed conflicts |
| retry predict | recheck | Newly selected expressions |

## Apply to one statement

With tools/rbf-field on the Python import path, supply an ordered batch callback returning a finite matrix, one nonzero 1024-vector per input string. Split requests internally if necessary. For repeated trials cache the fixed roster anchors. The final single-text request must actually encode the emitted string again.

```python
from transport_review import one
from transport_roles import Transport

reader = Transport()
result = one(reader, "Cleo was employed as a technician by Ilan.",
             ["Bryn", "Cleo", "Ilan", "Nora"], encode, retry=False)
```

The callback receives the source, two rewrites and the roster anchors, then four candidate strings, then the chosen text alone. With retry enabled a disagreement permits one extra batch of eight alternatives and at most one extra read. An unresolved case retains the original conflict for review. Invalid inputs raise ValueError. A tied decision abstains. Both review and return_conflict are unverified. This is a closed twelve-action experiment for simple affirmative statements with exactly two roster names. It has no authority to publish claims. The arbitrary-text decoder is exercised separately by transport_free.py.

The single-query replay uses the same computation as batch inference for the main arm. The half-budget rank and shifted donor are study controls only. A single row cannot evaluate those controls. The scoring script uses the known grammar to identify which triple the emitted text expresses. Only the embedding and fixed roster bank reach the return classifier.

## Prior and stability scope

New Field and Transport instances assign equal mass per class before kernel conditioning. A positive class prior vector is also accepted. The historical regeneration and replay commands explicitly select empirical class frequencies to preserve the original Q44 endpoints. This choice affects both occupancy and the covariance in the stability calculation. It leaves the trained Q39 feature transforms unchanged. The scalar control measures a reference field at a fixed query. At precision 32 times the median chord ratio, all 96 fresh and all 96 prior role queries had positive leading growth. The contracting exception in protect received no role observations. Its unit control is separate from empirical evidence.
