# Q26 · What changed when we priced the risk of harm?

**The full model tied mutual information at 109 checks.** It repaired one more classification and introduced one more error. There was no demonstrated advantage from adding geometry and spectrum to the ordering. Separate forecasts exposed a calibration problem that a net score concealed.

[Protocol](PLAN.md) · [Derivation](../MATH.md#calibration) · [Source and license](LICENSE.md) · [Frozen model](model.json) · [First queues](queues.json) · [Results](results.json) · [Diagnostics](diagnostics.json) · [Replay](../../../../tools/rbf-field/REPAIR.md)

## Independent population

Q25's two views reused iD presets. This study changes the ontology, labels, questions and subjects. From the [O*NET 27.0 workbook](https://github.com/hannahgtsui/Project-Econ-326/blob/17b799c9fdaca78af212a673e9d1421a3b39fb85/Econ326_Data/db_27_0_excel/Work%20Activities.xlsx) we kept 872 occupation titles with 41 activity importance ratings. One occupation was excluded for a recommended suppression. A yes means a recorded importance of at least 3.0. A no means below threshold. These judgments concern an occupational taxonomy. No worker or job applicant is being evaluated.

Only the titles went to Cloudflare Workers AI. The [receipt](receipt.json) fixes 872 BGE-M3 CLS vectors, each with 1,024 coordinates. The two-digit occupation group is the gold class. The split holds out entire five-digit prefixes within each of 22 classes. There are 442 reference titles and 430 evaluation titles in 211 held-out groups. This is a fresh fit on an independent ontology. It tests the method's portability, with access to labeled references in the new domain.

The [plan](https://github.com/yubi-OS/yubiOS/commit/c278923c0a51b68afa9723d511b6df96e38adbc5) preceded inference. The [scoring code](https://github.com/yubi-OS/yubiOS/commit/798ea7439dc41bc50eaf0037f32d0594f320f020) and [model and queues](https://github.com/yubi-OS/yubiOS/commit/b600805facb899051d31ab0c99602a6001772735) preceded scoring. The [manifest](occupations.json) contains the answer key for replay. The fitting path decodes only the reference answer bits. The evaluator verifies the lock before decoding held-out answers.

## Instrument

1. Score a title using the native Q17 normalized RBF class means, then normalize their twentieth powers as in Q23. No primary answers are supplied. Fit each activity's class rates with one pseudo-yes and one pseudo-no. A response updates class mass by Bayes' rule.
2. Estimate Q24 gain for each field. Keep the highest positive offer per title for the primary comparison. The same field is offered to every policy for a given title. The information policy sorts these offers by descending mutual information in nats.
3. Use four grouped folds within the references to generate out-of-fold states. There were 240 eligible first and 160 second states, yielding 4,896 positive field offers. Each state has total weight one. Fit repair, harm and unchanged correctness jointly with a multinomial logit and slope penalty 10. A second training state follows the first Q24 purchase.
4. Rank the first offers by repair probability minus harm probability. The full fit uses 34 inputs. Twelve cover gain, information, step, modeled switch chance, class occupancy and Gibbs concentrations. Twelve describe geometry in the native and powered charts. Ten are Q19 spectral residuals, three Walsh degrees and two PC-sphere alignments per chart. The base model retains Gibbs summaries in both charts. It tests the additional blocks conditional on these summaries.

The free winner was right on 279 of 430 titles. Of those 430, 218 had a positive first offer in 131 groups. The remaining 212 retained their free class throughout. No claim about their recoverability follows from this eligibility screen.

## Primary comparison

Among the 218 eligible titles, 100 were initially correct. Each ordering could purchase 109 first checks. Harms are initially correct titles made incorrect. A changed but still incorrect label counts as zero net.

| Priority | Repairs | Harms | Net | Correct of 218 |
|---|---:|---:|---:|---:|
| Mutual information | 20 | 10 | +10 | 110 |
| Full repair minus harm | 21 | 11 | +10 | 110 |
| Repair alone | 24 | 11 | +13 | 113 |
| Lowest predicted harm first | 14 | 8 | +6 | 106 |
| Raw Q24 gain | 27 | 8 | +19 | 119 |
| Base event model | 26 | 9 | +17 | 117 |
| Without geometric block | 24 | 10 | +14 | 114 |
| Without spectral block | 25 | 10 | +15 | 115 |
| Native predictors only | 23 | 11 | +12 | 112 |

The full and information policies each finished at 289/430 across all titles. Their paired advantage was zero, with a 95% group bootstrap interval of −3.21 to +3.14 percentage points per eligible title. Six groups favored each order and 119 tied. The one-sided sign test gave $p=.6119$. This tie does not prove equivalence.

They bought 83 of the same checks, earning +9 there. The remaining 26 purchases on each side earned +1 each. Compared with repair-only ranking, subtracting predicted harm replaced 13 checks. Those displaced checks repaired four and harmed two. The replacements repaired one and harmed two. **Here the harm term lost three repairs without preventing additional errors.**

Random choice of 109 eligible records averaged +7.01 net ($p=.2428$ against full). Shuffling whole activity profiles within the eligible cohort averaged 92.58 correct versus 110 ($p=.0001$). Aligned evidence was useful. Both the paired and random-order gates failed. A geometric or spectral advantage also required beating the base fit, which reached 117.

Tests use 9,999 seeded draws with plus-one one-sided tails. Paired comparisons flip the sign of each five-digit group's summed difference under a symmetry assumption. The bootstrap resamples groups and computes a per-record contrast. Shuffled answers preserve within-profile correlations but assume exchangeable donors. Their null distribution tests the role of matching evidence to titles. Individual within-policy counts in results.json also carry an ungrouped sign test. Prefer the paired group comparisons for differences between policies.

## How a plausible net estimate concealed errors

All 218 first offers have observed retrospective outcomes, regardless of queue. This audit includes unpurchased questions. It does not estimate accuracy from the selected 109 alone.

| Method | Predicted repairs | Predicted harms | Predicted net | Repair Brier | Harm Brier |
|---|---:|---:|---:|---:|---:|
| Direct Q24 decomposition | 36.57 | 11.68 | +24.89 | .11664 | .08176 |
| Base event fit | 26.16 | 10.11 | +16.05 | .11916 | .08129 |
| Full event fit | 26.53 | 10.21 | +16.32 | .12032 | .08167 |
| Observed | 33 | 19 | +14 | — | — |

The full forecast put harm at 4.68% against 8.72% observed. Ranking AUC was .693 for repairs and .538 for harms. A random ordering averages .5. With only 19 observed harms, these estimates are descriptive. Both mean errors had the same sign and partially canceled. Lower Brier loss indicates lower mean squared event probability error.

**Post-plan diagnosis.** The [direct decomposition](../../../../tools/rbf-field/repair_diagnostics.py) sums the mass of the new winner on each answer branch that changes the class, then separately sums the displaced winner's mass. Their difference equals Q24 gain. We verified the identity for all 430 × 41 potential first queries. The direct event split, AUCs and queue-overlap breakdown were examined after scoring. They do not alter any locked decisions.

Of 79 winner changes, 33 were repairs, 19 were harms and 27 moved between two wrong classes. Three observed examples illustrate why switch probability alone cannot price an answer.

| Title | Verified activity below 3 | Free → revised | Gold | Effect |
|---|---|---|---|---|
| Foresters | Technical drafting and specification | 17 → 19 | 19 | Repair |
| Stonemasons | Controlling machines and processes | 47 → 39 | 47 | Harm |
| Bakers | Assisting and caring for others | 39 → 27 | 51 | Wrong to wrong |

## Secondary comparisons

With 218 purchases and repricing after each answer, at most two per title, full reached 297/430 (33 repairs, 15 harms) and information reached 296 (31 repairs, 14 harms). The paired group test gave $p=.4981$. The base fit reached 301, repair alone 300 and raw Q24 298. With 109 purchases and joint selection of field and record at step one, full reached 287 and information 288 ($p=.6778$). These are unadjusted secondary contrasts.

Raw gain led the first-check table. The base model led the sequential table. Neither exploratory lead selects a universal default. Keep decisions advisory. A further test should evaluate harm calibration in data with more observed displacements, compare the direct event split with learned corrections and count wrong-to-wrong switches separately. Fix the harm cost and comparison before scoring.
