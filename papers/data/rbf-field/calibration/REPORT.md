# Q25 · Can we predict when a useful answer will change recognition?

**We can separate promising checks from risky ones in this replay. The experiment did not establish that geometry, spectral residuals and occupancy improve on the original ranking.** The full forecast reduced squared error by 5.95% and bought eight more correct decisions at the same cost. Both primary comparisons with Q24 fell short of the planned threshold. The strongest lead for the next experiment is a simpler rule that ranks the available checks by mutual information.

[Plan](PLAN.md) · [Math through Q24](../MATH.md) · [Tool and replay](../../../../tools/rbf-field/CALIBRATION.md) · [Model](model.json) · [Queues](queues.json) · [Results](results.json) · [Additional controls](controls.json)

## The mathematical advancement

A change in uncertainty is measured in nats. A change in correctness is measured in net correct decisions. To estimate a discrepancy we need both terms in the same units.

Let $p$ be the Q23 class distribution after the primary panel and $r_{cj}$ the fitted chance of a yes for field $j$ in family $c$. For binary entropy $h$ with natural logs and a unit-cost lookup, compute

$$
I_j=h(\sum_c p_c r_{cj})-\sum_c p_c h(r_{cj}),\qquad
g_j=\max_c p_c r_{cj}+\max_c p_c(1-r_{cj})-\max_c p_c.
$$

$I_j$ is model mutual information. $g_j$ is the [Q24](../recovery/REPORT.md) expected increase in top-one correctness. For instance, with $p=(.9,.1)$ and yes rates $(.6,.4)$, the first class wins after either answer. $I_j>0$ while $g_j=.54+.36-.9=0$. Neither estimate observes the true label.

For the best remaining positive $g_j$, let $a$ be the current free winner, $b$ the winner after observing the field and $C$ the gold family. Write

$$
Y=\mathbf{1}_{b=C}-\mathbf{1}_{a=C},\qquad
D=Y-g_j,\qquad \widehat D=f(X)-g_j.
$$

$Y$ is +1 for a repair, −1 for a newly introduced error and zero otherwise. $X$ contains only information available before purchase. This makes the calibration problem testable. For any forecast $f$,

$$
(D-\widehat D)^2=(Y-f)^2,\qquad
(Y-g_j)^2-(Y-f)^2=2D\widehat D-\widehat D^2.
$$

The correction earns its cost in squared error only if it aligns sufficiently with the observed residual. Conditional on $X$, the best squared-error correction is $\mathbb E[Y\mid X]-g_j$. Its first term is the conditional probability of a repair **minus** that of a harm. An error-risk model alone cannot supply this quantity. Under an exact joint model given all of $X$, $g_j$ already equals the conditional mean and a systematic correction cannot help. Field dependence, approximate priors or a shift of population can break that premise. A negative fitted value is allowed even though $g_j\ge0$ in the fitted decision model.

The fitted function is a linear prediction of $Y$ with standardized inputs, training-mean intercept, slope penalty 50 and output clipped to $[-1,1]$. The first and second steps share parameters. Its 33 inputs comprise $g_j$, step, $I_j$, eight occupancy measures, twelve geometric measurements and ten spectral residuals. See the [exact feature order](../../../../tools/rbf-field/calibration.py). The occupancy block includes $\sum_c\sqrt{p_c}/\sqrt{7}$, the height of $\sqrt p$ toward the uniform pole, and native and powered Gibbs concentration summaries. Both charts supply class margins, local agreement, pole height, dilation and signed-class alignment residuals at Walsh degrees 1–3 and two PC spheres. The full 1,024-vector enters both charts. The feature blocks share information.

## Data and timing

- Reuse Q22–24's seven-family [iD taxonomy](https://github.com/openstreetmap/id-tagging-schema/tree/3a72fdcfdaa1fab572a4c750f0ef902bd9ee45f8), [license](../expansion/LICENSE.md), 56 references, 42 development examples and fixed answer model. A check verifies a group of compiled editor options, not a fact about an individual map feature.
- Repurpose 257 of the previous 306 evaluation presets for calibration training. Exclude 49 paths that parent a nested test preset. Only this calibration split has that exclusion. There were 259 positive offers, 159 first and 100 second, with 30 repairs and 16 harms.
- From the 350 Q24 nested presets, retain 299 distinct [English search-term strings](terms.json) after the [locked exclusions](../../../../tools/rbf-field/calibration_input.py). Only these strings went to Cloudflare Workers AI [BGE-M3 CLS](receipt.json). The [archive](vectors.f32) contains 299 × 1,024 little-endian floats. Terms can be highly descriptive. The original names are a correlated sensitivity analysis. Both views share subjects, answer metadata and labels. Q24 aggregate outcomes were known.
- Freeze the [protocol](https://github.com/yubi-OS/yubiOS/commit/951ef3d) and [model and first queues](https://github.com/yubi-OS/yubiOS/commit/938925d) before scoring. The order can change which record gets a check. Q24 still chooses each record's field. A first check is compared with free seven-family reconsideration after the primary panel. That free change earns no credit. Equal budgets cover only reserve checks.

## Primary test · one check per eligible record

222 of the 299 observations in 51 parent groups had a positive offer. Across those 222, buying every first check repaired 30 and harmed 16. The average realized gain was 0.0631 per check. The calibration model underestimated that mean by 0.0375, a larger absolute bias than Q24's overestimate of 0.0326.

| Forecast | Mean forecast | Mean squared error | Correct at 74 checks | Repairs | Harms |
|---|---:|---:|---:|---:|---:|
| Free decision | — | — | 82 / 222 | 0 | 0 |
| Zero | 0 | .20721 | — | — | — |
| Training mean | .0541 | .20331 | — | — | — |
| Raw Q24 | .0957 | .20051 | 92 | 13 | 3 |
| Gain and step | .0473 | .20017 | 92 | 13 | 3 |
| Information only | .0634 | .19677 | 95 | 14 | 1 |
| Full | .0255 | .18858 | 100 | 21 | 3 |

**Forecast test failed.** Raw minus full loss was .01194 (95% parent bootstrap interval −.00315 to .03173, one-sided parent sign $p=.1001$). Scalar minus full was .01160 (.00053 to .02319, $p=.0281$). The plan required both. Removing geometry, spectral residuals or occupancy increased loss to .18920, .19200 or .19032 respectively. None individually demonstrated an improvement at .05. These removals test incremental information within this model, with other chart features still present.

**Ranking test failed.** The full and raw queues shared 40 of 74 purchases. Six parents favored full and one favored raw. The other 44 tied on net change. The paired parent test gave $p=.1058$. The full queue beat a random 74 eligible records (mean +4.60 versus +18, $p=.0002$) and whole-row shuffled answers (mean 87.99 correct versus 100, $p=.0001$). All three tests had to pass. A shuffle tests evidence alignment under exchangeability. It cannot establish superiority over a competing queue.

**Where the error lies.** Grouping by decreasing full forecast gives the following empirical calibration table. Each row uses all eligible first offers in its bin, independent of the 74-check cutoff.

| Forecast group | Count | Predicted net per check | Observed net per check |
|---|---:|---:|---:|
| Highest | 45 | +.129 | +.356 |
| Second | 45 | +.060 | +.067 |
| Middle | 44 | +.022 | .000 |
| Fourth | 44 | −.015 | −.068 |
| Lowest | 44 | −.072 | −.045 |

The highest group earned 16 net repairs. The bottom two together lost five. This separation motivates another test. A threshold chosen from this table would need new validation.

## Secondary test · reprice after each answer

All 299 observations count here. The budget is twice the number flagged by Q23. Each subject can receive at most two distinct reserve checks. Future priorities can depend on earlier purchased answers. Positive raw eligibility is fixed even if a corrected score falls below zero, so comparisons match spend.

| Rule | Checks | Correct / 299 | Repairs | Harms | Net |
|---|---:|---:|---:|---:|---:|
| Free | 0 | 134 | — | — | 0 |
| Q24 | 234 | 148 | 28 | 14 | +14 |
| Gain and step | 234 | 149 | 26 | 11 | +15 |
| Full | 234 | 158 | 28 | 4 | +24 |
| Information only, exploratory | 234 | 163 | 32 | 3 | +29 |

The raw policy projected +27.24 and realized +14. The full policy projected +16.56 and realized +24. Each repaired 28 cases. The full policy introduced ten fewer errors. It beat raw in this secondary comparison ($p=.0377$ by parent) and random scheduling among eligible records (149.20 correct on average, $p=.0072$). The advantage over raw was weaker for the original names. With 252 checks, full reached 192/350 versus 186 ($p=.1031$). Neither primary test passed on names either.

### Additional diagnostics after scoring

[Exact sign counts and sequential controls](controls.json) enumerate parent sign sums by convolution and recompute second choices under whole-row shuffled reserve answers. Exact primary and secondary $p$ values against raw are .1016 and .0369 for the terms. The full sequential scheduler averaged 139.48 correct after shuffling, with all trials spending 234 checks ($p=.0001$). Across sequential ablations, removing spectral residuals gave 161, removing geometry 153 and removing occupancy 155.

The information-only fit has a positive slope. It ranks the Q24 offers by their mutual information. It reached 163/299 and 197/350, five more than full on each view. Exact paired parent comparisons against full gave $p=.2212$ and $.1406$. Against raw they gave $.0273$ and $.0020$. This additional sequential comparator was examined after scoring. These one-sided values are unadjusted for the alternatives inspected. The views cannot count as two independent replications.

The primary tests use 9,999 seeded draws and a plus-one correction. The loss interval resamples parent groups. Paired sign tests assume symmetric differences under the null at parent level. Random allocation and answer controls use records as exchangeable units. Their intervals in the JSON are null ranges, not effect confidence intervals. Within-policy repair versus harm tests in the JSON also use individual records. Use the grouped comparisons above for policy contrasts.

## Decision

Keep the tool advisory and show the free class beside the suggested class. For a fresh ontology, freeze an information-only priority as the comparator before examining labels. Compare its paired net gain with the full correction at the same spend and report repairs and harms separately. Hold out whole parent families across all fitting stages where possible. This experiment does not establish a transferable benefit specific to the powered lens, a reliable per-item probability or a safe automatic override.
