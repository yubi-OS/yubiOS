# Replaying the SSM entropy study

[Stage map](../../papers/data/rbf-field/DATAFLOW.md#entropy) · [Seven equations](../../papers/data/rbf-field/MATH.md#entropy) · [Q46 plan](../../papers/data/rbf-field/entropy/Q46.md)

This retrospective branch reads the Q45 freeze. No fitting or network access is needed for the public ledger. The vector replay reconstructs the frozen readers from historical reference rows. Use the [Q45 environment and original replay](Q45.md) at the repository root. Keep Python assertions enabled. The recorded stack was Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and CPU PyTorch 2.8.0.

## Public replay

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
d=papers/data/rbf-field/entropy
(cd "$d" && sha256sum -c SHA256SUMS)
python "$t/test-entropy.py"
python "$t/q45_audit.py"
python "$t/entropy_audit.py"
python "$t/test-entropy-flow.py"
```

The analytic suite checks chain terms, uniform and sparse Rényi laws, heat derivatives, both Gaussian derivatives, lossless reversal, collapse, side inputs, grammatical compression, a binary distortion curve and invalid inputs. The ledger recreates the test manifests, verifies the Q45 checksums, then reconstructs the two locked schedules at all four caps. It relies on the committed predictions. The flow tests cross-check the saved reports against Q45 and algebraic identities.

## Vector replay

Use the same ssm-q45-inputs.zip as Q45. Run in the shell above with the archive in the current directory. The input manifest covers the reference banks and all three splits. The entropy run reads the test outcomes for retrospective grouping and scoring. Never use these groups to fit a reader.

```bash
tmp=$(mktemp -d)
unzip -q ssm-q45-inputs.zip -d "$tmp"
python "$t/entropy_flow.py" "$tmp"
```

Both audit commands compare regenerated JSON by default. Append `--write` to each in ledger then flow order only when intentionally regenerating the reports. Regenerate the digest file with `(cd "$d" && sha256sum ledger.json flow.json Q46.md > SHA256SUMS)` after review. Records round floats to ten decimals. Different numerical stacks can change SVD choices or the last decimals. Investigate differences before updating a baseline.

## Reading the outputs

* [ledger.json](../../papers/data/rbf-field/entropy/ledger.json) counts unique directed receipts in balanced and visible, query rows in readers and schedules. The schedules' bits follow verified claim, text and receiver, including silence. Transcript gain conditions on the first proposal and includes both visit indicators and observed replies. Packet bytes count positive EV02 records with repeats.
* [flow.json](../../papers/data/rbf-field/entropy/flow.json) stores empirical partitions, reference nulls, Walsh concentration, field growth and the three precision sweeps. Terms are event, direction given event, voice given both and total in bits. Log loss uses the first three positions for score against truth. A null switch heat means no examples in that group. Transport paths follow query vector, proposal, text, return vector and final decision. Return terms use the same native Gibbs probe at precision 100, grouped by each reader’s correctness.
* The optional chart observer sees intermediate arrays from the existing chart. It cannot influence scoring in the supplied replay. Without an observer the historical trace remains unchanged.
