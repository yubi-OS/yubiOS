# Q43 · Where does semantic information become usable?

**A stable decision can still be wrong. A signal available in memory can be harder to read after the decoder transforms it.** The strongest practical result is a reason to preserve explicit roles through rendering. The added recurrent reader loses to a direct read.

[Plan](PLAN.md) · [Replay instructions](../../../../tools/rbf-field/FORMATION.md) · [Dataflow](../DATAFLOW.md#formation) · [Derivation](../MATH.md#formation) · [Interactive review](review.html) · [Pilot report](pilot/PR342-Ambrogioni.html) · [29 readings](pilot/reading.tsv)

## Evidence boundary

The pilot predates Q43. It used the Q13 bank, Q39D and E returns, Q41 and Q42 fixtures and two occupation panels from c804007f. Its discussion of a future study and unchanged PR describes that earlier point in time. This directory incorporates the pilot and extends it. Every previously examined panel is exploratory, even when observations were held out during fitting.

The new [48 authored forms](forms.tsv) use twelve familiar verbs, both directions, four new names and 24 active/passive comparisons. The input bank includes 96 source sentences, 96 distinct rewrites using two neutral markers, and all 144 ordered active statements over the roster. Cloudflare returned 336 BGE-M3 CLS vectors with 1,024 coordinates. The [receipt](fresh-receipt.json) pins text order, shape and digest. Rewrites of a sentence and its embedding share a source. We charge a bundle once per queried item and count no additional independent witnesses. Only the new synthetic relations are fresh. The code has no access to internal BGE-M3 layers.

The [plan](https://github.com/yubi-OS/yubiOS/commit/c518a29300df5beb70b120e572eebd0605906152) and [forms](https://github.com/yubi-OS/yubiOS/commit/ee587abdb45252f2d6cdc7616146206653860acb) preceded new embeddings. [Timing forecasts](https://github.com/yubi-OS/yubiOS/commit/56be5c4b36abbaf57097f6c3095246c30b8be93c) and [decoder outputs](https://github.com/yubi-OS/yubiOS/commit/be783ddeb25c53e3240bdac9c3fe492cb9fdfbe2) preceded their respective scoring steps. The resolution sweep already described this same fresh panel before decoder analysis. The analyst could see the authored templates. This is a prospective choice of primary comparisons with programmatic outcome separation, without independent blinding.

## A · Resolution, lens and curve

[Full sweeps and chart scores](formation.json) · [Schema trace](trace-schema-native-source.json) · [Fresh trace](trace-fresh-native-source.json)

Use the median squared reference distance ratio to compare the two charts. In the pilot the mean absolute family entropy difference across 21 noisy levels fell from 0.2241 to 0.0089 bits after matching on Schema. Here we sweep clean query precision, with equal weight per reference. The endpoint below uses native-equivalent precision 512. The pulse study ends at 256. These are different readouts. No parameters were chosen by the peak observed score.

| Input and target | Rows | Native centroid | Native RBF | Matched lens RBF | Native RBF, shuffled |
|---|---:|---:|---:|---:|---:|
| Schema family | 254 | 205 | 216 | 221 | 50 |
| Occupation major group, original | 430 | 274 | 215 | 217 | 22 |
| Occupation major group, reverse | 442 | 249 | 208 | 216 | 25 |
| Fresh unordered names | 96 | 96 | 96 | 96 | 21 |
| Fresh action | 96 | 93 | 93 | 92 | 9 |
| Fresh complete triple | 96 | 58 | 58 | 57 | 2 |

The sharp occupation vote lost to its native centroid on both splits. This is a static one-vector comparison. It cannot replace the 705-check benchmark. One shared size-preserving shuffle per bank is a sanity check. The pilot supplies 999 permutations for a separate graph statistic.

With reference-centered PCA coordinates the native Schema family centroid scored 105 at two axes, 168 at six, 190 at 48 and 194 at 403. The bare native centroid scored 205. The normalized two-axis stereographic display gave 116. An eight-harmonic ridge curve from PC1 gave 67 and mean query cosine 0.728 versus 0.730 under a single linear axis. PC1 and PC2 accounted for 12.0% of reference variance, below the existing 40% curve gate. We ran this diagnostic explicitly below that gate. It provides no reason to route recognition through that display. Centering also changes the origin of a cosine comparison.

## B · Response, spectral necessity and interactions

[Signed growth and finite gain](spectrum.json) · [Pilot graph controls](pilot/graph.json) · [Constructed instability](pilot/cube.json)

The Jacobian acts on the evolving state. At a selected step, launch a unit perturbation along the leading local covariance eigenvector and propagate it through the remaining discrete updates. Each column below counts descriptions out of 254. The direction is chosen independently at each listed start.

| Start index | Native instantaneous growth | Native final gain above one | Matched instantaneous growth | Matched final gain above one |
|---|---:|---:|---:|---:|
| 0 | 0 | 25 | 0 | 79 |
| 6 | 0 | 61 | 0 | 163 |
| 12 | 47 | 119 | 241 | 229 |
| 18 | 241 | 164 | 253 | 242 |
| 23 | 0 | 0 | 69 | 69 |

At native step 12 the leading direction had 48.5% of aggregate directional variance between families, versus 67.8% for the leading pair contrast. Isotropic directions amplified in just 5 cases. The local eigenvalue, accumulated response and projection onto the semantic partition answer different questions. These growth counts use an added deterministic flow. They cannot establish an instability inside the deployed encoder.

Removing the first eight nonconstant graph components reduced a separate, broad-band family-balanced vote from 159 to 79 natively and 169 to 95 after lensing. Adding back the exact block recovered 159 and 169. Permuting that block among queries before subtraction preserved its energy and singular values. Over 999 permutations the means were 124.61 and 132.64, both one-sided permutation tails 0.001. This transductive perturbation control uses other query responses with no outcome labels. Restoration checks the decomposition algebra. It does not establish that a neural network learns these modes.

Reflect the first two reference PCA coordinates across their medians, keep the initial pair of families fixed and compare their signed log odds at precision 32 in each chart. Joint edits reversed the pair where neither single edit did so in 10 native and 8 lensed cases. The additive estimate got the final sign wrong 15 and 14 times. These are finite coordinate interventions with a fixed per-chart scale, distinct from acquiring two independent facts.

## C · Hierarchy and support

For the first two Schema levels the native parent settled before the child on 115 rows, at the same grid point on 82 and later on 57. **Even among the 156 where both final answers were correct, 32 settled the child first.** The matched counts are 118, 81 and 55 respectively. At level three only 85 of 254 targets had any matching reference path. Native recognized 51 and matched lens 52. A short path remains at its terminal node. No true parent is supplied to the reader.

For occupations the original minor groups had 360 supported targets out of 430 and reverse had 364 of 442. Native recognized 125 and 114. Among those correct at both levels, the major group settled later on 69 and 49 rows. At the broad-group prefix the two panels had **zero** shared target groups. At maximum precision 381 and 405 native predictions still assigned at least 80% of their mass to a single wrong group. A closed reference bank has no way to assign mass to a missing class.

All three nested fresh winners were stable at the first native grid point for every query. Median first sustained mass of at least 0.8 among those crossing was at precision 22.63 for names, 64 for names and action, and 256 for the ordered triple. For triples, 22 never crossed and 28 of the 74 crossing were wrong. A single anchor per ordered triple makes its clean argmax invariant to positive precision. Sharpening alone cannot fix the ordering.

## D · Predicting useful intervention times and costs

[Predictions and counterfactual times](windows.json) · [Timing scores](timing.json) · [Fresh purchases](predictions.json)

We selected the step of greatest predicted response of the final unassisted leading pair using the trajectory derivative before reading the original source. At that step we added 0.05 times the unit source once. The source is extra information for returned text. Controls retain dose. Random timing averages all 24 positions exactly. All counts are out of 254.

| Chart, return | None | Uniform | Midpoint | Reference softening | Entropy drop | Predicted | Shifted | Random direction | Predicted at 48 | Direct |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Native D | 103 | 108.04 | 112 | 112 | 110 | 111 | 109 | 106 | 112 | 181 |
| Native E | 108 | 114.08 | 118 | 118 | 116 | 118 | 109 | 108 | 118 | 183 |
| Matched D | 145 | 158.04 | 164 | 164 | 152 | 168 | 141 | 144 | 168 | 193 |
| Matched E | 146 | 160.13 | 170 | 170 | 157 | 170 | 152 | 146 | 169 | 185 |

The matched E primary comparison gained 9.875 over uniform timing, paired 95% interval +5.17 to +15.04. It repaired 24 with no harms against no pulse. It tied the fixed midpoint and the pilot reference rule. It lost 15 against direct, interval −28 to −2. **Keep direct recognition.** The previously measured 170 came from the reference schedule. The new per-item predictor matches its aggregate score. These intervals use 9,999 resamples of terms, ignore ontology dependence and have no multiple-testing adjustment.

On 96 new relations, pooled inference scored 69. Always buying the source gave 90. At 48 bundles the smallest cosine gaps gave 81 (12 repairs and zero harms), the Q41 gain ranking gave 82 (14 repairs and one harm), uniform expected 79.5. Geometry minus learned gain had a paired action-block interval of −8 to +6. At 0.05 per bundle, utilities were 78.6, 79.6 and 77.1 respectively. Always buying had utility 85.2. This simulation reads all potential outcomes for comparison and charges only selected bundles. It fixes the two global rankings when resampling, conditional on this panel.

## E · Which component carries the ordered relation?

[Reader outputs](predictions.json) · [All ablations](roles.json)

The reference fit uses 72 unique marker patterns. Each probe learns a ridge direction from differences of marker activations. It shares Q41's source action reader and copies two sorted source names into ordered slots. No companion query or supplied verb enters the prediction. Only the first two rows below lack source access. Every arm uses the same 96 evaluation statements.

| Readout | Exact | Both orders / 48 | Both active and passive / 24 |
|---|---:|---:|---:|
| Cosine | 58 | 23 | 7 |
| Q41 pooled | 69 | 24 | 18 |
| Q41 marker | 88 | 44 | 24 |
| Q41 combined | 90 | 45 | 24 |
| D memory | 90 | 45 | 24 |
| D second layer, primary | 82 | 41 | 22 |
| C second layer, E verifier | 84 | 42 | 20 |
| D primary text read back by Q41 pooled | 75 | 35 | 20 |

The primary comparison lost six to the marker baseline, paired 95% interval −12 to 0 over 9,999 resamples of twelve verbs. The D memory score was secondary. D memory and Q41 combined repaired two of each other's errors apiece. A separately fitted probe on D layer one got 84. Layer two lost eight correct cases relative to memory with no offsetting repairs. Probe differences measure accessibility. They do not prove irreversible destruction of information.

Every candidate pair collided under the old vocabulary. With typed roles, erasing the difference of the two memory assignments caused all 96 to abstain. Exchanging the two gave 10 exact. Restoring their original difference recovered 82. Keeping only the first or second write gave 64 and 74. A matched-length random difference gave 44 in one draw. Restoring the odd component in the native, lensed, landmark, mass, signed and Walsh slots individually gave 74, 56, 70, 38, 70 and 26. These interventions measure the new readout. They do not show that the unmodified generator writes names correctly. Fixed unknown-token prefixes test sensitivity, without modeling a freely generated continuation.

For “Otis expressed gratitude to Dara for the lift” the D memory probe correctly chose Otis. The second layer probe chose Dara. For “Otis helped Nico with the luggage” both correctly produced “Otis helps Nico.” The Q41 pooled reader reversed that rendered statement when reading its vector. S15 used cached Cloudflare vectors for every possible rendering, with one exact-string lookup per prediction. Compared with the primary proposal the return repaired one and damaged eight. Reference overlap makes this a consistency check. A copied name preserves identity, but an independent source is still needed for verification.

## What carries over from Ambrogioni?

[Ambrogioni v6, §§3–8 and Appendices B, F, G](https://arxiv.org/html/2603.20092v6) motivates measuring a spectrum and separately testing intervention timing. The worked patch example selects the uniform mode. Its slow-passage scaling for initial correlations under specific assumptions does not predict a semantic cluster size here. [Handke et al.](https://proceedings.mlr.press/v306/handke26a.html) motivates tracking partitions separately. [Achilli et al.](https://arxiv.org/abs/2602.04404) motivates testing information beyond centroids. [Li, Karan and Chen](https://proceedings.mlr.press/v267/li25at.html) connects localization to autoregressive models. That motivates separate clocks for precision, evidence and token position. YubiOS uses a static bank, discrete constraints and local neural decoders. Only the pilot cube's deliberately supplied operator passes the diffusion-driven test. No measured PR result demonstrates spontaneous Turing pattern formation.

Schema.org 30.1 definitions are under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Occupation groups derive from the [O*NET 27.0 database](https://www.onetcenter.org/database.html), National Center for O*NET Development, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The new role sentences are synthetic.
