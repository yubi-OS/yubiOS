# Replaying the independent Q46 passive test

[Plan](../../papers/data/rbf-field/passive/PLAN.md) · [Results](../../papers/data/rbf-field/passive/REPORT.md) · [Stage map](../../papers/data/rbf-field/DATAFLOW.md#passive) · [Statistics](../../papers/data/rbf-field/MATH.md#passive)

Use the [Q46 environment](Q46.md) at the repository root. Keep assertions enabled. No network access is needed for replay.

## Public checks

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
d=papers/data/rbf-field/passive
(cd "$d" && sha256sum -c SHA256SUMS)
python "$t/test-passive.py"
python "$t/passive_audit.py"
```

These checks recreate the earlier 401/402 result directly from Q46 receipts and purchases, test balance and voice parsing, rederive the new paid rows from the recorded gaps, and verify the new scores and intervals from the ledgers. They trust the stored logits' rankings and receiver decisions. One optional test of the earlier vectors skips unless Q46_INPUTS points to the work directory extracted from the original ssm-q46-inputs.zip.

## Full validation replay

From the same shell use the separate ssm-passive-inputs.zip archive (SHA-256 d32cdec83c66b733544a5b84e6a5ad318416b5082d73829f8c9bc30a860d4753). Each raw matrix consists of little-endian float32 rows of width 1,024. The historical group input hashes must match the earlier Q46 lock. The receipt matrices are held in a separate directory throughout. Compare artifacts on the original numerical stack, since library changes can affect the last decimals of stored proposal gaps.

```bash
tmp=$(mktemp -d)
unzip -q ssm-passive-inputs.zip -d "$tmp"
out="$tmp/replay"
python "$t/passive_freeze.py" paid "$tmp/val" --out "$out"
cmp "$out/paid.json" "$d/paid.json"
# Pair the held-out matrices with the exact text lists used for acquisition.
for i in $(seq 0 23); do
  cp "$tmp/val/$i/returns.json" "$tmp/val/$i/alternate.json" "$tmp/heldout/$i/"
done
python "$t/passive_freeze.py" back "$tmp/val" --held "$tmp/heldout" --out "$out"
cmp "$out/back.json" "$d/back.json"
python "$t/passive_audit.py" --out "$out" --write
cmp "$out/results.json" "$d/results.json"
```

To recreate the lists, run passive_data.py with a fresh destination. The recorded run used one Cloudflare Workers AI @cf/baai/bge-m3 CLS request for each block and each of keys, queries, returns and alternate. Stored inputs preserve the returned float32 values. New provider calls may drift.

## Reading the files

* paid.json contains the ordered input hashes, directed proposals and gaps, charged triples (query row, directed ID, answer) and EV02 sizes for positives. Each block has its own ID space. Row numbers start at zero.
* back.json contains the raw return hashes and the single-vector results by wrapper and reader. For directed ID k use index 2k for active and 2k+1 for passive. The return wrapper called returns is the original Q46 form. The alternative is a separate sensitivity check.
* results.json separates paid occurrences, distinct purchased directions and all eligible directions. Each byBlock row gives total, active hits, passive hits, repairs and harms. The failure list includes eligible directions with no purchase. Its repetitions field gives the number of paid messages for that fact. The uncertainty rule applies to paid messages in the original wrapper only.
