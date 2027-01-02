# Q17 · Review Schema.org families from description embeddings

**Use the original embedding for a first family assignment and preserve the source.** A reviewer can inspect the competing family, the closest definitions, the landmark pair and the effect of the lens. The tool also follows a vector through two decoders, embeds the generated texts and measures what changed. That completes the measurement loop. Replacing the source from the returned measurement would lose information.

[Fixed plan](PLAN.md) · [Examples](examples.json) · [Machine results](results.json) · [Run the tool](../../../../tools/rbf-field/ROUTING.md) · [Q1–17 evidence](../QUESTION-AUDIT.md)

## What the five papers let an editor do

| Evidence on PR #342 | Consequence for the tool |
|---|---|
| The fitted curve needs an address. Eight focal bits survived the half-bit rule here. Zero retained bits put everything in one cell. The fitted Fourier curves preserved the nearest reference for only 5/254 terms in each chart. | Keep all 1,024 coordinates for scoring. Draw the PC spheres in a shared frame for inspection. |
| Angular and spectral measurements describe structure. Q7 had too little scaling range and the family spectral spread gave p = 0.93. Q8 found hierarchy signal through depth 3 in the packing ladder. | Neither a lobe, a packing count nor a raster verdict supplies a class name. Test labels separately. |
| The atomic ledger measures a defined perturbation. The Gibbs allocation conserves one unit of resemblance per item. | Show weights by family. The editor sees the RBF decision and the allocation separately. They can disagree. |
| With true stopping depth supplied, Q6's normalized lensed RBF got 159/254 entire paths, the native centroid 150/254 and the unnormalized lensed RBF 80/254. | Start at one root family. Unknown depth and multiple parents need independent evaluation. |
| Q12's fixed-chord packing on returned text rose from 11 to 188. Recalibrating the ruler separately gave 11 to 4. Votes fell from 129 to 127 correct, with 60/254 exact lensed patterns retained. | Keep the ruler visible. Gains in separation can coexist with losses in identity. |
| Q11's decoding similarity interval included zero. Q13's full input reduced copies but did not deliver a complete defining proposition on the blinded 24-term check. | Use the generative path to expose failures. Retrieve the stored record by ID for exact recovery. |
| Q14's numerical balance recovered 70/70 withheld signs. Q15–16 tested language. The best of eight return combinations recovered 5/6 signs and two complete swaps. The selection-aware tail was 2/8. Zero of 28 generated strings stated the comparison or equality. | Store ordered quantities, units and source evidence explicitly when they matter. The reciprocal identity alone gives no guarantee about language. |

The [question audit](../QUESTION-AUDIT.md) links each measurement. Earlier Q12 counts refer to that acquisition and its landmark votes. The Q17 tests below reuse the Q13 archive and measure normalized RBF winners.

## Decision fixed before the new examples were scored

Use the 404 reference definitions to fit the pole, RMS lens (power 2.42423), native PC axes, landmarks, centroid directions and bandwidths. Keep all evaluation labels outside the fit. In each chart let $d^2$ denote squared chord distance and set $\gamma=2/\operatorname{median}_{i<j}d^2(r_i,r_j)$ on references. For a family $c$ score

$$
s_c(x)=\frac{\operatorname{mean}_{i\in c} e^{-\gamma d^2(x,r_i)}}
{\sqrt{\operatorname{mean}_{i,j\in c} e^{-\gamma d^2(r_i,r_j)}}}.
$$

The denominator includes self-pairs. This is the normalized Q6 kernel mean. The runner-up gap is a difference of scores. The separate Paper V display normalizes per-class mean Boltzmann weights with uniform family priors, native temperature 0.05 and the reference median-energy temperature adjustment on the powered chart. Each row sums to one. Neither quantity is calibrated confidence.

Offer a suggestion only when the native centroid, native RBF and powered RBF agree and the largest native reference cosine reaches 0.6413513, the fifth percentile of leave-one-out best reference cosines. Other cases show the reason for review. This exploratory threshold was fixed in the [plan](PLAN.md). Every row still warrants inspection.

## Original descriptions

| Dataset | Centroid | Native RBF | Lensed RBF | Suggestions / labeled | Correct among suggestions |
|---|---:|---:|---:|---:|---:|
| Previously studied field | 205/254 | **210/254** | 207/254 | 238/254 | 196/238 |
| New authored cases | 8/12 | 9/12 | **10/12** | 7/12 | 6/7 |

The archived field was held out from fitting and has been examined in earlier experiments. Coverage was 93.7%. Of 16 cases sent for review, the native RBF was already correct on 14. The rule still suggested the wrong family in 42 cases. Its 82.4% accuracy on suggestions gives no observed precision gain over the native RBF's 82.7% across all 254. The native chart alone was right on three terms where the lensed chart missed. The reverse count was zero. A two-sided exact paired sign test on the three discordances gives 0.25.

On the 12 authored cases the single improvement was C02, a digital map of a park. The native chart favored Place and the lens favored CreativeWork. A02, the act of translating an article, fooled all three readings into choosing CreativeWork. The inputs cover only two authored examples per family. They supply a functional test, with little power to compare methods.

For each labeled set, none of 999 seeded shuffles of all evaluation labels reached the observed count of correct fixed suggestions (add-one p = 0.001, seed 34217). This checks a label association under exchangeability. It cannot establish superiority over another classifier, guarantee factual accuracy or account for shared vocabulary and related definitions.

The three unscored stress cases are separate. X01 (a numeric contrast) and X02 (noise) fell below the similarity cutoff. X03 combined a gallery, a recital and a charity and still received Organization. The tool cannot reliably detect out-of-scope or multi-topic inputs.

## What came back through text?

Cloudflare Workers AI produced 15 new BGE-M3 CLS vectors. The two published 1,024-coordinate prefix decoders each generated 15 strings with a 256-token limit. Cloudflare embedded both sets again. The same two charts scored each of the 45 vectors. The next table uses only the 12 labeled cases. Each retention count compares a return with its original in the same readout chart, even when the original prediction was wrong.

| Input to scorer | Native correct | Lensed correct | Native family retained | Lensed family retained | Exact native pattern retained | Exact lensed pattern retained |
|---|---:|---:|---:|---:|---:|---:|
| Original | 9 | 10 | — | — | — | — |
| Native decoder return | 6 | 7 | 6 | 8 | 1 | 2 |
| Lensed decoder return | 5 | 4 | 5 | 4 | 1 | 2 |

For P01 the lensed decoder kept “waterfall” and introduced a commercial train. Both readouts returned Place. A correct family can hide a false detail. For P02 the native return kept Place while the lensed return changed it to Organization. The failure is visible because the source survives alongside both outputs.

Across **all 15** inputs, greedy packing at a shared native reference median chord of 0.999775 rose from 6 to 15 centers. Distinct 16/64 landmark pairs fell from 13 to 11. On either set of returns packing rose from 4 to 14. Packing is order- and threshold-dependent. The original 254-term archive yielded 13 to 188 centers and 120 to 114 patterns. A greater number of separated points does not imply more named classes, correct descriptions or recoverable IDs.

## Operating boundary

Use this instrument for supervised catalog review in the six supported families. Preserve IDs, source text, structured quantities and labels. Use the native RBF as the starting comparison, the lens as a second reading and the decoder as an audit. Deployment for automatic decisions would require independently labeled catalog data, unknown-family examples, a fresh split by source or ontology branch and a reviewed error budget. Evaluate coverage and errors against native-only routing before promoting any gate.

Reproduction uses [source](source-receipt.json), [native return](native-receipt.json) and [lensed return](powered-receipt.json) receipts, each paired with little-endian float32 rows. The checksum binds the ordered vectors. The replay verifies ordered input strings, checkpoint digests and output texts. The provider can change live embeddings. The local checks use saved vectors and make no network calls.
