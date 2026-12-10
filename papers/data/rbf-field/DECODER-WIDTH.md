# Q13. Wider decoder inputs

The frozen comparison tests 48, 96 and 192 principal coordinates, all nonzero reference principal coordinates, and all 1,024 original embedding channels after applying the lens. The transformer retains four width-48 prefix tokens, a 256-token generation budget and the Q12 loss. The increased input width changes the learned linear projection and the space used by the auxiliary semantic loss.

The archived Q13 bank had 403 nonzero centered reference directions. The first 48 captured 65.4% of centered reference energy and 54.3% of held-out energy. The corresponding held-out fractions at 96, 192 and 403 were 67.9%, 81.0% and 91.8%. The full ambient representation retains 100% before the learned prefix projection. The [archived baseline](width/archived-48.json) preserves the original 254 Q12 predictions. Its reuse requires identical input bytes and held-out order. The new bank differed from Q12. All five models, including the control, were fitted on the same new bank (SHA-256 of the raw float32 input: `5b7b4f109c2b0cdf7ca75e94f137b83e4b12853d0fd97405baae64ac4f87639d`).

## Results

| Lensed decoder input | Held-out energy retained | Mean source cosine | Difference from 48 PCs (95% interval) | Correct returned family / 254 | Original pattern recovered / 254 |
|---|---:|---:|---:|---:|---:|
| 48 PCs (control) | 54.3% | 0.6603 | +0.0000 [+0.0000, +0.0000] | 126 | 56 |
| 96 PCs | 67.9% | 0.6376 | -0.0227 [-0.0350, -0.0103] | 108 | 47 |
| 192 PCs | 81.0% | 0.6051 | -0.0552 [-0.0690, -0.0415] | 106 | 41 |
| 403 PCs (reference rank) | 91.8% | 0.5582 | -0.1021 [-0.1158, -0.0888] | 70 | 20 |
| 1,024 ambient coordinates | 100.0% | 0.6448 | -0.0155 [-0.0283, -0.0028] | 116 | 46 |

The full ambient input retains all coordinates before the learned prefix map. The centered reference PCA has rank 403 from 404 training examples. The held-out vectors can have components outside that span. The three PCA comparisons beyond 48 are exploratory. The 95% percentile intervals resample terms and condition on this one fitted seed and ontology.

The 1,024-input projection has 196,800 weights and biases, versus 9,408 at 48. Both feed four width-48 tokens into the same transformer architecture. Increasing the width also changes the auxiliary embedding target, the number of learned projection weights, and the parameter initialization sequence. The run compares these complete input configurations. It does not identify an intrinsic optimum for BGE-M3.

The finite-distance packing count and per-term scores, including abstentions, are in the [summary](width/summary.json) and the [arm files](width/). A recovered pattern requires both frozen landmark IDs to agree. Returned family is scored against the original ontology label, with abstentions counted as incorrect. The 1,024 arm's [predictions](width/width-ambient.json) and [term-by-term measurements](width/score-ambient.json) are available independently.

## Replay

Run from the repository root with the Q12 Python dependencies and Workers AI credentials. The [recorded input bank](width/bge-m3-bank.zip) contains the exact reference and field vectors and the ordered source rows. Extract it into the work directory to replay the published fits offline. Alternatively, use the live acquisition command below. The live runner validates the pinned source CSV. Fit each arm on that same bank, then independently embed the resulting strings in their original field order.

```sh
work=/tmp/q13-bank
out=/tmp/q13-widths
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
node tools/rbf-field/full-circle.mjs "$work"
for width in 48 96 192 rank ambient; do
  python tools/rbf-field/decoder-width.py "$work" "$out" "$width"
  node tools/rbf-field/full-circle.mjs "$work" "$out" "$width"
done
```

After re-embedding each arm, run `python tools/rbf-field/decoder-width-score.py "$work" "$out" "$width"`. After all five arms run it once with `compare` as the final argument. Source cosine is measured in native BGE-M3 coordinates. The reference pattern and family endpoints use the frozen powered Q9 frame. Each score file includes the input and returned-vector digests, the generation filename's arm, and all term-level measurements.

For an exact score replay without model training or network access, use the [input archive](width/bge-m3-bank.zip) and [returned-vector archive](width/returned-vectors.zip). The ambient fit consumes all 1,024 standardized lensed channels, with PCA bypassed. Its prefix projection emits 192 scalars (four tokens of width 48). The 100% retained-energy figure refers to the input to that learned projection.

```sh
work=$(mktemp -d)
out=$(mktemp -d)
archive=papers/data/rbf-field/width
unzip -q "$archive/bge-m3-bank.zip" -d "$work"
unzip -q "$archive/returned-vectors.zip" -d "$work"
cp "$archive"/width-*.json "$out/"
export OPENBLAS_NUM_THREADS=1
for width in 48 96 192 rank ambient compare; do
  python tools/rbf-field/decoder-width-score.py "$work" "$out" "$width"
done
```

New acquisitions write a receipt beside each returned vector file. Keep the receipt with the vectors. It identifies the model, arm, source rows and vectors, the ordered term/text pairs sent for embedding, and the returned vector bytes. Exact historical replay uses the [retrospective archive manifest](width/archive-receipts.json). Its digests establish file consistency from commit 6735903 onward.
