# Q13. Wider decoder inputs

The frozen comparison tests 48, 96 and 192 principal coordinates, all nonzero reference principal coordinates, and all 1,024 original embedding channels after applying the lens. The transformer retains four width-48 prefix tokens, a 256-token generation budget and the Q12 loss. The increased input width changes the learned linear projection and the space used by the auxiliary semantic loss.

The original Q12 bank had 403 nonzero centered reference directions. The first 48 captured 65.4% of centered reference energy and 54.3% of held-out energy. The corresponding held-out fractions at 96, 192 and 403 were 67.9%, 81.0% and 91.8%. The full ambient representation retains 100% before the learned prefix projection. The [archived baseline](width/archived-48.json) preserves the original 254 Q12 predictions. Its reuse requires identical input bytes and held-out order. A fresh bank with a different hash triggers a fresh baseline fit.

## Replay

Run from the repository root with the Q12 Python dependencies and Workers AI credentials. The live runner validates the pinned source CSV. Fit each arm on that same bank, then independently embed the resulting strings in their original field order.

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
