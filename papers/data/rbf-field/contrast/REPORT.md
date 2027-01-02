# Q34 · Which of the leading three groups should win?

**Keep Q33 as the baseline.** The new comparison repaired six original full-profile decisions and broke three. In reverse it repaired four and broke six. Neither the full-profile test nor the fixed-purchase transfer passed the [planned criterion](PLAN.md). The practical limit depends on what has been measured.

## What the reader could use

The 872 O*NET titles span 22 occupational groups. The original panel holds out 430 titles in 211 five-digit families, the reverse holds out 442 in 220. Both directions reuse a familiar ontology. Each reader sees a title vector and either all 76 binary ratings or only Q33's first 705 purchases across the panel. Each rating records whether importance reached 3. A negative answer can still describe a real task. No new embedding calls were made.

We kept the [Q33 anchors](../allocation/anchors.json), title features, answer model and vote. Within each training fold we estimated high and low prevalence, variable attributes, four-digit subgroups, and competing major groups. The nearest groups and six strongest log-odds contrasts are descriptive catalog entries. The fitted reader uses child support, rates, contradiction counts and the specific pair comparison. High prevalence means at least 90% in five or more reference examples. Low means at most 10% under the same condition. Everything else is optional or uncertain. These are empirical tendencies. A universal requirement or exclusion would need independent evidence.

For each of four folds, exclude the entire fold, rebuild the profiles and compare each excluded reference to its three strongest rivals under a fixed score. Use 0, 2, 5, 10 and 76 observed ratings. This yields 6,630 original and 6,450 reverse comparisons. Every fitted comparison is signed and reverses on swapping the groups. Project the three comparisons onto centered logits, blend equally with Q33 and take the highest. A proposed winner must have a verified subset that reproduces its native vote. Otherwise retain Q33. The search enumerates all subsets up to ten answers and uses a limited menu and directed search beyond that. A search failure alone cannot establish impossibility.

## Held-out decisions

| Panel and inputs | Q33 top 1 / 2 / 3 / 5 | Q34 first choice before vote | Q33 vote | Q34 vote | Repairs / harms / wrong to wrong | Net points [95% interval] |
|---|---|---:|---:|---:|---|---|
| Original, full | 323 / 375 / 399 / 417 | 325 | 323 | **326** | 6 / 3 / 4 | +0.70 [−0.67, +2.11] |
| Reverse, full | 314 / 375 / 406 / 428 | 314 | 312 | **310** | 4 / 6 / 1 | −0.45 [−1.89, +0.91] |
| Original, 705 | 324 / 376 / 398 / 415 | 318 | 323 | **322** | 0 / 1 / 0 | −0.23 [−0.74, 0.00] |
| Reverse, 705 | 300 / 371 / 394 / 424 | 300 | 282 | **284** | 2 / 0 / 0 | +0.45 [0.00, +1.18] |

Each interval resamples whole five-digit families 9,999 times, retaining within-title pairing. Both lower bounds had to exceed zero per budget. Estimates describe these panels and fixed fits. In the original full panel the vote fallback preserved one correct answer, which explains 326 correct votes with only 325 correct first choices. In reverse it blocked four correct first choices. The corresponding numbers of fallbacks were 1, 5, 21 and 34 in table order.

| Among titles with truth in Q33's first three | Q33 vote | Q34 vote | Q34 conditional accuracy |
|---|---:|---:|---:|
| Original, full | 323/399 | 326/399 | 81.70% |
| Reverse, full | 312/406 | 310/406 | 76.35% |
| Original, 705 | 323/398 | 322/398 | 80.90% |
| Reverse, 705 | 282/394 | 284/394 | 72.08% |

| Final vote with one change | Original full | Reverse full | Original 705 | Reverse 705 |
|---|---:|---:|---:|---:|
| Use the fitted pairs alone within Q33's three | 326 | 306 | 319 | 284 |
| Refit without the extra profile features | 326 | 309 | 323 | 282 |
| Refit without major-group pole, angle and Walsh term | 327 | 309 | 322 | 283 |

No added block shows a consistent incremental gain. Each ablation retains Q33's original information. Child title similarity remains in the last row. The pair-only rule changes many more decisions on the original full panel, with 14 repairs and 11 harms. The same net gain conceals different risks.

## Where the gap comes from

After locking decisions, intersect the shortlist with the target-dependent subset audit. For the original full panel use the [paired reachability record](../reachability/paired.json), including initially correct votes. For the paid panels search only within each actual purchase history using [bounded exhaustive search](../../../../tools/rbf-field/paid-audit.mjs). No score or route from this audit enters the comparator.

| Panel | Correct class in three | In three and attainable | In three but impossible | Attainable outside three | Total attainable in hindsight |
|---|---:|---:|---:|---:|---:|
| Original full | 399 | 396 | 3 | 25 | 421 |
| Original 705 | 398 | 338 | 60 | 4 | 342 |
| Reverse 705 | 394 | 302 | 92 | 3 | 305 |

The reverse full search found 393 witnesses among 406 covered cases. Its exhaustive uncapped ceiling was not computed here. The remaining 13 are unresolved.

* **Full original.** Of the 95 decisions between 326 and 421, 70 are attainable inside the shortlist and 25 require looking beyond it. Retaining Q33 on a failed proposal can in principle return a group outside the three. All correct final votes here were inside.
* **Paid original.** Of the 99 between 322 and 421, 79 require changing the available evidence or budget, four require a wider shortlist, and 16 are attainable inside the three. Q33 had already converted 323 of those 338 opportunities. A perfect three-way selector at the same purchases still leaves 83 to the uncapped result.
* **Next test.** For a challenger with high fitted support but no witness, compare asking a question that could make it attainable with spending the same check on another title. Keep the reader and the 705-check budget fixed. Use only forecasts at decision time. Score newly attainable correct groups, repairs and harms separately on fresh families.

## Which answers mattered?

Freeze the original top two and the third competitor. Remove each disclosed answer and then each pair among the six largest absolute effects. A reversal means the signed margin between the first two changed sides. The third can still win. Help and harm refer to **deleting** the evidence for this pair comparison. Repeated deletions on one title are dependent.

| Panel | Single flips / trials | Help / harm / neither | Pair flips / trials | Help / harm / neither | Flips only when removed together |
|---|---:|---|---:|---|---:|
| Original full | 171 / 32,680 | 61 / 45 / 65 | 217 / 6,450 | 57 / 81 / 79 | 66 on 28 titles |
| Reverse full | 136 / 33,592 | 39 / 67 / 30 | 244 / 6,630 | 74 / 123 / 47 | 69 on 30 titles |
| Original 705 | 40 / 705 | 14 / 16 / 10 | 134 / 880 | 39 / 60 / 35 | 52 on 21 titles |
| Reverse 705 | 31 / 705 | 11 / 11 / 9 | 80 / 827 | 31 / 26 / 23 | 28 on 17 titles |

Two original full-profile examples selected after scoring illustrate the distinction.

* **Adapted Physical Education Specialists, row 22.** Education beat community services by 0.285 log units, repairing Q33. Below-threshold negotiation supported education. Personnel management supported community services. Removing any one rating preserved the comparison. Withholding negotiation and handling or moving objects together moved the community-minus-education margin from −0.285 to +0.096. The interaction was only +0.0054. Two almost additive effects can cross a boundary together.
* **Avionics Technicians, row 159.** The new rule incorrectly preferred transportation to equipment maintenance by 0.055. Equipment selection and repairing supported maintenance. Removing the below-threshold installation rating alone moved the maintenance-minus-transportation margin to +0.190. The intervention diagnoses sensitivity after the fact. It gives no permission to remove that rating on the next unseen case.

[Equations](../MATH.md#pairwise-discrimination) · [Replay and record layout](../../../../tools/rbf-field/CONTRAST.md) · [Scores and changed row IDs](results.json) · [Original profiles and decisions](original.json) · [Reverse profiles and decisions](reverse.json)
