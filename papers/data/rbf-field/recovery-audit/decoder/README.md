# Q11–Q13 decoder cosine differences

[The 2,286 paired differences](differences.json) cover the same 254 ordered Schema.org terms. Each row starts with the term and continues in the order given by `columns`. Each value compares the generated text's cosine to its source in one arm minus the corresponding cosine in that study's baseline. The comparisons stay within each experiment because the bank fingerprints differ.

| Comparison | Mean change | Gains | Exact ties | Losses |
|---|---:|---:|---:|---:|
| Q11 lensed minus native, seed 34210 | +0.004595 | 118 | 21 | 115 |
| Q11 lensed minus native, seed 34211 | +0.013734 | 127 | 21 | 106 |
| Q11 lensed minus native, seed 34212 | +0.001870 | 120 | 22 | 112 |
| Q12 PC1–3 minus 48 PCs | −0.089487 | 63 | 5 | 186 |
| Q12 PC4–6 minus 48 PCs | −0.110690 | 49 | 3 | 202 |
| Q13 96 minus 48 PCs | −0.022711 | 96 | 5 | 153 |
| Q13 192 minus 48 PCs | −0.055210 | 84 | 1 | 169 |
| Q13 full reference rank minus 48 PCs | −0.102096 | 50 | 0 | 204 |
| Q13 all coordinates minus 48 PCs | −0.015533 | 105 | 3 | 146 |

Only **29 terms improved across all three Q11 seeds**. Another 27 declined in all three. The original term-bootstrap interval for the mean gain still includes zero. Ties here mean identical stored cosine values. A cosine gain alone does not establish factual accuracy.

## Checks

From the repository root run the [recovery tool](../../../../../tools/rbf-field/recover_decoder.py) with NumPy. The first command uses only tracked score files. The second adds a raw-vector check after [restoring the pinned assets](../../SPLIT-ASSETS.md).

```sh
python tools/rbf-field/recover_decoder.py --check
python tools/rbf-field/recover_decoder.py --check --vectors
```

The tool verifies term alignment, input fingerprints and the original paired means and 95% intervals. It reproduces the 10,000 term resamples used in each study, including [Q11](../../decoder-ablation-summary.json) pilot and nonpilot subsets, [Q12](../../decoder-chart-scores.json) order statistics and [Q13](../../width/summary.json) paired widths. Omitting `--check` writes a new copy of the table.

The optional check verifies Q13's ordered text and vector receipts, matches every source text to its Q11 digest and recomputes all 1,270 width cosines within 1e−12. Q11 and Q12 use the published per-term scores. Q12's separate [return-to-sphere](../../returned-sphere.json) summary has aggregate cosines only. Its token-budget experiment measures token F1. Neither supplies additional per-term cosine pairs for this table.
