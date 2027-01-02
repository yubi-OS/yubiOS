# Q18 · Can we predict when the lens will help?

**Use the native reading as a baseline and request evidence when needed. Keep automatic switching disabled.** On 220 fresh Cloudflare embeddings, even perfect selection between the two root-family predictions could repair just one native mistake. The full model found it but traded away ten correct classifications. Its review ranking was more useful than random order, with little advantage over a simple score gap.

[Protocol committed before scoring](PLAN.md) · [Measurements](results.json) · [Frozen model](model.json) · [Embedding receipt](receipt.json) · [Run the instrument](../../../../tools/rbf-field/SELECTION.md)

## What an individual decision can change

Write $N_i$ and $L_i$ for correct native and lensed predictions (zero or one). For any rule that switches on $S_i=1$, its gain in correct decisions is

$$
\sum_i S_i(L_i-N_i) = \text{repairs} - \text{harms}
\leq \sum_i (1-N_i)L_i.
$$

The right side counts every repair possible with these two fixed candidates. It says nothing about other lenses, scorers, deeper hierarchy levels or new evidence. A model can rank errors well even when it cannot choose a better answer.

| Root classification | Archived definitions | Fresh property sets |
|---|---:|---:|
| Observations | 254 | 220 |
| Native correct | 210 | 126 |
| Lensed correct | 207 | 107 |
| Different family predicted | 3 | 27 |
| Native alone correct | 3 | 20 |
| Lens alone correct | 0 | 1 |
| Both wrong, including disagreements | 44 | 93 |
| Best possible choice with access to truth | 210 | 127 |

On the fresh test, 6 of 27 disagreements were wrong in both charts. The other 87 shared errors occurred on agreements. In 25 of the 27 disagreements the lens favored Intangible. By family, native versus lensed correct counts were Action 32/35 vs 21/35, CreativeWork 48/89 vs 43/89, Intangible 41/42 vs 42/42, Organization 3/26 vs 0/26, Event 2/16 vs 1/16 and Place 0/12 in both. The sparse property view is particularly poor evidence for a place or an organization.

## How we trained the comparison

The only fitting data were the 404 reference definitions. SHA-256 of each term modulo five defined folds of 85, 85, 77, 73 and 84. We rebuilt the two Q17 normalized RBFs, pole, RMS lens, reference PCA and sign thresholds excluding each fold. The paired training predictions contained five possible repairs and two possible harms. Both charts missed 77. We therefore pooled correctness across charts. Each term supplied two related rows. We do not treat them as independent experimental units.

For feature vector $x$, fit a common support score $s=\sigma(b+\beta^T z)$ with standardized features $z$, summed logistic loss and penalty $5\lVert\beta\rVert^2$. The comparison on disagreement is the sign of $\beta^T(z_L-z_N)$. The panel breaks this sum down by feature. Keep native on agreement or tie. The review score is the larger of the two supports. Its fixed training 20th percentile was 0.687600. This is a heuristic cutoff derived from the same rows used to fit the logistic model. Support has no probability calibration guarantee.

- **Margin** uses only the difference of the two leading normalized RBF scores in each chart.
- **Geometry** adds top score, nearest cosine, fraction of the nine nearest references supporting the winner, chart height along the pole and local lens scale $2s/[1+h+s^2(1-h)]$ for native height $h$ and lens power $s$ (one in the native chart).
- **Full** adds signed class contrasts for Walsh degrees 1, 2 and 3 and spherical degree 3 on two PC spheres. For eight median-sign bits with query/reference inner product $u$, the mean mode products are $u/8$, $(u^2-8)/56$ and $(u^3-22u)/336$. The mode counts are 8, 28 and 56. On each normalized PC triple the kernel is $P_3(t)=(5t^3-3t)/2$ for directional cosine $t$. This sums the degree through the addition theorem. A vanishing triple contributes zero. For each kernel subtract the runner-up reference mean from the winning family's mean. This retains class alignment that an unsigned corpus spectrum discards.

The largest standardized slopes were the RBF gap (+1.257) and nine-neighbor share (+0.593). Walsh degree 3 had the largest spectral slope (+0.222). Coefficients describe a joint fit with correlated features. They do not isolate causal effects or show that a new switch helps.

## Forced choice and review are different tests

| Model | Field correct | Fresh correct | Fresh repairs | Fresh harms | Native errors found in first 51 field / 44 fresh |
|---|---:|---:|---:|---:|---:|
| Native, ranked by its own gap | 210 | 126 | — | — | 23 / 30 |
| Learned margin | 208 | 114 | 0 | 12 | 24 / 20 |
| Geometry | 208 | 118 | 1 | 9 | **29** / 29 |
| Geometry and spectra, primary | 209 | 117 | 1 | 10 | 26 / **31** |
| Random review, expectation | — | — | — | — | 8.83 / 18.80 |

The primary rule switched 13 fresh records. Two changes went from one wrong answer to another. The net change was −9/220, or −4.09 percentage points. The predeclared two-sided exact paired test for one repair versus ten harms gives p = 0.01172 in the adverse direction. The positive-gain requirement failed. Related property sets limit the independence assumption. The archived field had been seen in Q17 and provides a regression check. No thresholds or features were refit on either evaluation set.

For ranking native errors, the full model's AUC was 0.838 on definitions and 0.709 on properties. Native gap gave 0.808 and 0.699. Against the native-gap queue, the full model uniquely caught ten fresh errors and missed nine the gap caught. The one-error net edge provides weak evidence of added value. On the 27 fresh disagreements, the score difference ranked the only genuine repair above 16 of 26 alternatives (AUC 0.615). With no repair in the archived field the corresponding AUC is undefined.

| Frozen cutoff | Definitions | Property sets |
|---|---:|---:|
| Asked for evidence | 49 | 73 |
| Native errors among requests | 26 | 46 |
| Remaining coverage | 205/254 (80.7%) | 147/220 (66.8%) |
| Model correct on remainder | 187/205 | 97/147 |
| Native correct on identical remainder | 187/205 | 99/147 |
| Switches on remainder | 0 | 2 |

The cutoff asks for evidence at different rates across input types. Fixed-budget rankings instead sort all labeled cases and review the lowest fifth, rounded up. Neither analysis assumes that a reviewer resolves every error.

## Three records explain the failure

- **P195 · JobPosting.** “hiring organization name relevant occupation” led to Organization natively and Intangible under the lens. The second reading was right. The stronger support was only 0.511, so the threshold asked for evidence. The forced model's top-score and height contributions favored the lens while the degree-3 Walsh contrast favored native.
- **P056 · ExerciseAction.** “agent exercise type opponent” moved from Action to Intangible. The lensed RBF score and gap raised support to 0.724. The model accepted a harmful change.
- **P116 · Recipe.** Native CreativeWork was correct. A lensed local neighborhood favored Intangible, adding about 1.12 to the difference in model log odds. Support reached 0.836 and the second harmful change passed the cutoff.

The 93 shared misses define the next experiment. Obtain an independently supplied description of the subject for ambiguous property sets. Compare the original and enriched readings on the same records, including the cost of requests. Do not insert the known type into the evidence. This study measured requests and available corrections. It did not measure how well additional evidence resolves those requests.

## Source and scope

The [Schema.org 30.1 examples](https://github.com/schemaorg/schemaorg/blob/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-all-examples.txt) and [type table](https://github.com/schemaorg/schemaorg/blob/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-current-https-types.csv) supply the new test under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Of 462 matched JSON-LD blocks the extractor retained 220 unique qualifying property sets with no conflicting families. [Queries](queries.json) give 1-based block numbers. Only alphabetic top-level property names, sorted then split at lowercase-to-uppercase boundaries and lowercased, entered the embedding. Values, type fields, source IDs and paths were excluded. Some names still give strong lexical clues. Gold follows the first listed parent to the root family. The study covers six families in the same vocabulary and a new input format. Generalization to independently authored catalogs remains open.
