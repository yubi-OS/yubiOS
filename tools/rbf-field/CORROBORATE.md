# Q42 local evidence reader

[Study and interpretation](../../papers/data/rbf-field/corroboration/REPORT.md) · [Evidence equations](../../papers/data/rbf-field/MATH.md#corroboration)

Run from the repository root using Node 24 and Python 3.11+ with NumPy. Use the existing PR data checkout. No network, API credentials or fresh embeddings are needed. The reader is advisory and has no hosted endpoint.

## Inspect one decision

```sh
work=$(mktemp -d)
node tools/rbf-field/adaptive-run.mjs example "$work/item.json"
node tools/rbf-field/corroborate-run.mjs request original "$work/item.json"
```

Provide a JSON object with a finite, nonzero 1,024-coordinate BGE-M3 CLS array named `vector` and optional `history`. If `next` is present, append its field code and a Boolean to history as an array pair, then run the same request again. True means Importance ≥ 3. For example, if asked for Systems Analysis and its verified rating is below 3, append `["2.B.4.g",false]`. Only the requested code is accepted. A null next field means stop. A proposed second question is conditional and can change. There is no label input.

The result contains the group, strongest competing group, retained fields, paid count and evidence audit. The two minimum subsets identify the shortest way to reproduce each class. An empty list uses just the title. Null means blocked under this model with the fields already purchased. Evidence terms use signed one-based field numbers, skills first, then activities. Negative denotes below threshold. Positive log odds favor the proposed class. A contrary block can be absent from the retained vote. Inspect it before accepting a proposal.

## Reproduce the studies

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
(cd papers/data/rbf-field/corroboration && sha256sum -c SHA256SUMS)
node tools/rbf-field/corroborate-tests.mjs
node tools/rbf-field/corroborate-score.mjs check
node tools/rbf-field/corroborate-verify-score.mjs check
for script in test-corroborate corroborate-links corroborate-link-score corroborate-discover corroborate-discovery-score; do
  python3 "tools/rbf-field/$script.py"
done
python3 tools/rbf-field/corroborate-review.py /tmp/PR342-Q42-review.html
```

To regenerate purchase and readout predictions in a clean checkout, run the block below before repeating the audits. These commands rewrite tracked predictions. The Q35 workflow separately rebuilds its reference fits.

```sh
set -eu
for split in original reverse; do
  node tools/rbf-field/attain-run.mjs freeze "$split"
  for mode in pair priced single marginal shift; do
    node tools/rbf-field/corroborate-run.mjs freeze "$split" "$mode"
  done
  node tools/rbf-field/corroborate-run.mjs verify "$split"
done
git diff --exit-code -- papers/data/rbf-field/attainment papers/data/rbf-field/corroboration
```

Each schedule row has the held-out index, signed field, predicted group index, retained signed fields, rival index, forecast gain, expected spend, two branch recommendations (false then true), and forecast mass requiring both answers. Branch recommendations use zero-based field indices or null. Actual cost is the row count. Verifier rows contain the plain and augmented predictions as class index, minimum subset and 22 probabilities. Group indices follow sorted major codes.

Simulated policies store eight tables per strategy, indexed by twice the quartile plus the initial actor bit. A three-character history records witness, registry and event, with a dash for each unknown. Entries give the next zero-based field (−1 to stop), actor bit and confidence if stopping. The reader accepts a callback and reads only the field it purchases. The first draw ledger saves the unverified ordered proposal and every paid bit. Replaying the fixed seeds reproduces all 32 draws. Keep the simulation separate from the O*NET schedules.
