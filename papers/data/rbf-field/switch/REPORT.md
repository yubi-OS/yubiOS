# Q31 · Which class changes should the reader accept?

**Keep the gate advisory.** It recognized some genuine repairs on one split, but the ranking did not hold up when the reference and evaluation families traded places. It also blocked genuine late recoveries. The extra Möbius feature gave no increase in final correct counts.

[Protocol](PLAN.md) · [Weight and geometry](../MATH.md#switch-trust) · [Run it locally](../../../../tools/rbf-field/SWITCH.md) · [Scores](results.json) · [Original votes](original.json) · [Reverse votes](reverse.json)

## Can the weight tell repair from harm?

We score the same changes of raw Q30 leader for every predictor, just after seeing the requested answer and before accepting a new class. Repair means only the new leader is correct. Harm means only the old leader is correct. The classifier cannot tell from the input whether either class is correct. Both-wrong changes remain in the sequential experiment. They are outside the conditional ranking and Brier tests.

| Priced split | Repair / harm / both wrong | Margins AUC | Full AUC (95% interval) | Full minus margins (95% interval) | Brier, margins → full |
|---|---:|---:|---:|---:|---:|
| Original | 110 / 82 / 158 | .596 | .672 [.583, .759] | +.075 [.002, .146] | .239 → .227 |
| Reverse | 111 / 87 / 156 | .482 | .547 [.468, .625] | +.065 [−.002, .139] | .249 → .247 |

AUC is the chance of ranking a repair above a harm with ties worth half. Both planned comparisons clear zero improvement on the original side. Neither clears it in reverse. Brier loss scores the probability assigned to the realized binary outcome. Smaller is better. These probabilities have no unconditional interpretation for the 314 both-wrong changes across the two runs.

| Priced conditional AUC | Full | Without disagreement | Without angles | Without stability | Full plus S4 |
|---|---:|---:|---:|---:|---:|
| Original | .672 | .656 | .665 | .628 | .657 |
| Reverse | .547 | .572 | .550 | .496 | .545 |

The stability block had the largest consistent point drop on removal. It includes title support as well as history. Only the reverse drop excluded zero. Removing disagreement actually raised reverse AUC. Individual block effects remain exploratory. The lens-minus-full intervals were [−.046, +.019] and [−.022, +.019].

## Does acting on it improve recognition?

Every row below uses exactly the same verified bits and stop points within each panel. Priced means .005 per check with a 22-answer cap. The separate pool uses Q30's zero-price global allocation. Intervals are for the paired difference in final accuracy, in percentage points.

| Panel | Checks | Initial | Q30 | Midpoint | Margins | Full | Full + S4 | Full vs Q30, 95% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original / 430 | 2,155 | 279 | 307 | 308 | 308 | 308 | 308 | +0.23 [0, +0.73] |
| Reverse / 442 | 2,419 | 247 | 271 | 271 | 266 | 267 | 267 | −0.90 [−2.34, +0.46] |
| Original / 430 | 705 | 279 | 308 | 308 | 307 | 308 | 308 | 0 [0, 0] |
| Reverse / 442 | 705 | 247 | 263 | 263 | 260 | 263 | 263 | 0 [−0.89, +0.93] |

On the original priced panel the gate kept all 49 terminal repairs and reduced harms from 21 to 20. It changed one final correctness outcome. In reverse, repairs fell from 44 to 38 and harms fell from 20 to 18. Three titles improved and seven regressed vs Q30. The full gate lost 13 transient repairs in each direction, counting titles initially wrong that visited the right class but finished wrong. Switching directly at probability .5 also yielded 308 and 267. At 705 checks reverse had two wins and two losses. The one-step Q29 comparator still reached 309 and 265 at that budget.

**The 419/430 figure is a hindsight result.** [Q28](../reachability/REPORT.md) used the recorded class to choose a favorable subset. [Q29](../adaptive/REPORT.md) also measured reachability with its paired law. Neither calculation establishes the ceiling for Q30's evolving profile forecast or Q31's retention rule. The table reports achieved correct counts.

## Why a hold can persist

The gate reduced accepted changes from 350 to 262 on the original priced panel and from 354 to 209 in reverse. Lower churn alone says little about correctness.

- **A useful hold.** On Medical and Clinical Laboratory Technologists (original index 192), the last check proposed moving from 29 to 31. A weight of .35 kept the correct 29.
- **A blocked repair.** For Animal Trainers (reverse index 183), the initial 45 had changed to 29. The raw proposal returned to the correct 39 at step eight and stayed there through step eleven. The gate kept 29 through the end.
- **Exploratory failure analysis.** Call a conflict stale if the retained class already differed from the raw leader before the current check. Original had 91 such conflicts across 55 titles. The gate rejected 2 of 25 potential repairs and 4 of 23 threats to a correct class. Reverse had 315 across 72 titles. It rejected 85 of 100 potential repairs and 62 of 78 threats. Repeated proposals on the same title count separately.

The training contrasts always start from the immediately preceding raw winner. In those examples the snapshot and one-step angles coincide, so ridge shares their coefficient and cannot learn what to do when they diverge. After a rejection the retained snapshot can be many answers old. The next study should generate retained states inside the reference folds, record time since last agreement, and compare holding against the expected terminal value of releasing the incumbent. Reserve fresh families or another ontology before selecting that rule.

## Where the maps belong

| Source | Operation and evidence | Dataflow use |
|---|---|---|
| [Paper I](../../../learned-latent-curves-2026-08-06.tex#L94-L99) | Six real degrees of freedom in a complex fractional linear chart. The proposed refinement re-solves ridge at each step. Cross-ratio preservation checks implementation. | Apply at S5 before S6 basis evaluation. Hold the chart fixed for a cycle. |
| [Paper II](../../../is-this-x-2026-08-12-Final.tex#L90-L98) and [overview F1](../../../README.md) | The reported early runs froze identity. The method description and the runs have different scopes. The [drift archive](../../drift-output/mobius-transform.json) separately records three nonidentity alignments with cross-ratio residuals below 4 × 10⁻¹⁵. | Use alignment for comparing charts across frames. No outcome prediction follows from the invariant. |
| [Paper III v2](../../../curved-corpus-unified-2026-08-22-v2.tex#L241-L258) | Gap D optimized the full map on PC1/2 with PC3 as a field. Degree-three ΔJ reached +126.1 vs a maximum +25.5 over ten reoptimized controls. The fit approached the conditioning cap and compressed the null SD. | S5 → S9 spectral experiment with S8 matched selection controls. A large spectral statistic gives no switch accuracy guarantee. |
| [Paper IV](../../../dimensional-focal-point-2026-11-10.tex#L166-L185) | One planar scale changes packing. The focal globe had 33, 61 and 64 separated points at .095 under max-radius, RMS and optimized powers. | S5 and S10 resolution diagnostic. |
| [Paper V](../../../conserved-occupancy-2026-11-25.tex#L73-L79) | The pole and chart RMS come from reference vectors in all 1,024 coordinates. Q31 fitted scales 2.39372 and 2.38879. | S4 → S11 supplies a second title vote. Only the shift in challenger support enters the lens ablation. |

Q31 uses a geodesic interpolation of **two class beliefs** at S12. The README's SLERP construction motivates interpolation. This operation neither changes the embedding chart nor runs the diffusion process. The plane-map optimization remains a separate experiment. Fitting a new map to the evaluation outcomes would compromise this test.

## Audit and reproducibility

The [plan](https://github.com/yubi-OS/yubiOS/commit/49af39f705e429019626d0197d4ad2fd782ab0a1), [implementation](https://github.com/yubi-OS/yubiOS/commit/437c63e444d73a5b1776f2aa409713ab2fff068d), [decision lock](https://github.com/yubi-OS/yubiOS/commit/244172adb6656657aaf5080d6243e26dd4af99e4) and [scoring](https://github.com/yubi-OS/yubiOS/commit/7e6b23e6c4275efc575b4660cfc06479da932b8d) are separate commits. The stale-conflict analysis came after scoring.

The original direction trains on 442 titles and evaluates on 430 in 211 families. Reverse trains on 430 and evaluates on 442 in 220 families. Sorted five-digit families rotate across four folds within each major group. They produced 119 repairs and 91 harms for the original fit, 94 and 78 for reverse. Each fit uses only reference-side out-of-fold changes. The 9,999 paired family resamples include entire trajectories and hold the fitted models fixed. Intervals reflect evaluation sampling only. These familiar O*NET splits share a corpus and do not establish external validity.

All four [Cloudflare repeats](refresh.json) of public occupational titles exceeded .999998 cosine against archived BGE-M3 CLS vectors. Their questions, proposed classes and accepted classes all matched. This small drift check leaves the frozen bank unchanged. Replay and the [reader](../../../../tools/rbf-field/SWITCH.md) require no network access. See [data terms](../reachability/LICENSE.md).
