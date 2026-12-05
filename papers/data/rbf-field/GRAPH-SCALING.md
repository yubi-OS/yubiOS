# Graph scaling follow-up

This is a label-free, exploratory sensitivity check on the same 404 reference types from the pinned 658-type Schema.org 30.1 bank. It does not replace the original question 7, select an ontology endpoint, or use the field split for fitting. The original Q7 graph used a degree-dependent combinatorial Laplacian together with a uniform-neighbor walk. On an irregular graph these are different dynamics; retain its numbers as historical diagnostics, not a matched diffusion test.

## Method

- Use two charts (unit native vectors and reference-fitted lens), two undirected neighbor rules (union and mutual), and fixed degrees of selection k = 2, 4, 8, 16. Keep the largest component only when it contains at least 90% of references. Report the grid, including failures; ties in geometric ranking use the frozen row order.
- Compute exact component diameter and mean graph-ball size by all-source BFS. On radii starting at 2, retain the pre-half-mass prefix. Walk MSD uses four seeded trajectories per vertex at times 2, 3, 4, 6, 9, 13, 20, 30, 45, 68, stopping the window before half the exact diameter in RMS or a nonincreasing MSD. Report stationary degree-weighted MSD separately; the diameter rule does not establish non-mixing. A fit needs four points, fourfold scale span, positive effective slope, and R² at least 0.98. No best sub-window is chosen.
- For eligible graphs, repeat the walk in continuous time at a rate of one jump per unit time. Its generator is minus the random-walk normalized Laplacian, which is similar to the symmetric normalized Laplacian. Fit the heat trace above four times the stationary floor using **the same times** as the continuous-walk fit. Reject poor spectral residuals; compare the effective spectral exponent to twice the ball exponent divided by the continuous-walk exponent, using the original absolute tolerance 0.10. These are finite-range effective exponents, not an asymptotic proof or a p-value.

The full reported acquisition consists of pin-checked input text, live BGE-M3 vectors used in memory, and a digest of the emitted analysis payload. The separate offline ring and clique checks exercise the instrument and are not part of the live data.

## Result

[Cloudflare live receipt](live-schema-scaling-review-2026-11-30.json): the lensed union-8 baseline retained all 404 references and had exact diameter 6, versus the older sampled estimate of 5 on a separate acquisition. Only lensed union-2 passed both initial fit screens. It retained 394/404 references (97.5%), had diameter 20, and gave a mass exponent of 2.040 over radii 2–8. The matched rate-one walk gave 2.160; the normalized heat trace gave 1.711, versus 1.889 predicted by the Einstein relation. The absolute discrepancy (0.178) exceeds the 0.10 tolerance. The last fitted walk MSD was 57.50 versus stationary MSD 92.06; the diagnostic does not establish absence of finite-size influence.

**Decision:** widening the graph’s window was possible, but this data does not meet the matched Einstein gate. Keep graph exponents out of the hierarchy endpoint. The positive ontology results from the separate kernel and packing tests are not claims about fractal scaling.

The [source recheck](live-source-review-2026-11-30.json) separately reran the 96-definition pinned PR #340 manifest and all 165 Onto-Explorer terms using real embeddings, verifying the manifest digest and both bank sizes after hardening the input readers.

## Next steps

1. Do not tune k, time windows, or tolerance to obtain a passing statistic on this bank. If exploring larger banks, freeze the window and test the same construction across corpus sizes and an independent source before making a scaling claim. Use exact walk probabilities or repeated-seed uncertainty, matched stationary diagnostics, and a matched-size geometric control.
2. For held-out ontology prediction, freeze an embedding-only stopping rule and compare normalized RBF class means with centroid cosine and flat nearest reference, reporting coverage and wrong-depth errors. Use a new held-out source rather than selecting a new scorer on these 254 field items. Open English WordNet is a candidate independent vocabulary, not yet measured here.
3. The deployed mapped-corpus oracle remains a separate endpoint. This follow-up makes no claim about its runtime behavior or about physical/geometric hierarchy beyond the supplied bank.
