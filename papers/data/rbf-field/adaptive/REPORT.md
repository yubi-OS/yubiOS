# Q29 · When should we stop asking?

**One-step stopping gave the best cost-adjusted result among the three prespecified search depths on both splits.** On 430 evaluation titles, planning a second answer produced one extra correct final prediction for 841 extra answers. Looking further lost seven correct predictions relative to one step while buying 1,626 more answers. Q29 compares utility at the chosen price. It gives no guarantee that a stopped vote is correct or that more answers would leave it unchanged.

[Plan](PLAN.md) · [Mathematics](../MATH.md#adaptive-stopping) · [Results](results.json) · [Reader](../../../../tools/rbf-field/ADAPTIVE.md) · [Interactive paths](review.html) · [Source](../reachability/LICENSE.md)

Download review.html and open it in a browser. Choose a split, truncate the recorded paths or inspect the selected questions for any title. Truncation does not replan.

## Cost and recognition

We retained the Q28 prior, 35 skills, 41 work activities and a 22-question cap. A verified answer is true when its O*NET importance rating is at least 3. These are occupational records. The experiment makes no inference about individuals. The frozen price of .005 values 200 answers like one additional correct classification. It is an experimental cost assumption. Utility is the number correct minus price times total answers.

| Original split | Correct / 430 | Answers | Untouched | Repairs | Harms | Wrong to different wrong | Utility |
|---|---:|---:|---:|---:|---:|---:|---:|
| Stop now | 279 | 0 | 430 | 0 | 0 | 0 | 279.000 |
| One step | 307 | 603 | 212 | 42 | 14 | 30 | 303.985 |
| Two steps | 308 | 1,444 | 134 | 48 | 19 | 40 | 300.780 |
| Long search | 300 | 2,229 | 118 | 46 | 25 | 53 | 288.855 |

The primary long-minus-one contrast was **−15.130** correct-equivalent units, paired 95% interval **[−27.553, −2.972]**. Of the 312 titles where long search began, 56 used one answer, 125 used at least seven, 228 used both panels and 15 reached the cap. It selected a longer candidate chain on 937 of its 2,229 purchases. It replans after every rating.

Reversing train and test and refitting on 430 references gave 247/442 initially, 265 with 660 answers for one step, 266 with 1,628 for two steps and 265 with 2,684 for long search. The same primary contrast was **−10.120 [−24.512, +3.859]**. The reversal does not establish a difference on its own. These are familiar titles from the same O*NET 27.0 corpus. The 9,999 paired percentile bootstrap draws resample whole five-digit groups (211 original, 220 reverse), scaling to the evaluation size. Intervals condition on the fitted reference model.

Where one step asked nothing, the [original votes](original-primary.json) were wrong on 30 of 212 titles. Long search spent 373 answers on 94 of those 212, repairing three errors and causing six. In [reverse](reverse-primary.json), 53 of 195 untouched votes were wrong. Long search intervened on 88 of the 195, repairing seven and causing five errors.

## Zero immediate value

The first question selected by long search had zero expected immediate improvement on 123 original titles, yielding six repairs and seven harms. Other questions could still have had immediate value. A stricter secondary audit checks whether **all 76** individual gains were zero within numerical tolerance before any purchase.

| Split and rule | All-zero titles | Intervention | Answers | Repairs | Harms |
|---|---:|---:|---:|---:|---:|
| Original two steps | 200 | 66 | 116 | 1 | 1 |
| Original long | 200 | 82 | 298 | 2 | 4 |
| Reverse two steps | 185 | 65 | 130 | 0 | 1 |
| Reverse long | 185 | 78 | 383 | 6 | 4 |

For **Bioinformatics Scientists** no single rating offered immediate expected improvement. The first two observations were Science at or above 3 and Programming below 3. The group stayed at 15. Mathematics at or above 3 changed it to the recorded group 19. It stayed there through question 11. For **Park Naturalists** the title already predicted 19 correctly. Continued search ended at 39. Conditional reachability can be real while value across the full set remains uncertain.

## A repair can be lost

A secondary audit checks every prefix on each chosen path. Count only initially wrong titles. A lost repair visits the correct group at least once and finishes wrong. It is distinct from a harm, which starts correct.

| Rule | Ever repaired | Lost before stopping | Final repairs | Reverse ever / lost / final |
|---|---:|---:|---:|---:|
| One step | 47 | 5 | 42 | 35 / 4 / 31 |
| Two steps | 60 | 12 | 48 | 48 / 12 / 36 |
| Long search | 63 | 17 | 46 | 67 / 23 / 44 |

**Nannies** starts in 29. Long search reached the recorded 39 after two answers, left it at four, regained it at eight, lost it again at 17 and stopped at 27 after 21 answers. The two-step rule ended at 39 after eight. A real reader cannot use the gold label to choose which intermediate decision to keep.

## The 14 mixed-only Q28 cases

Q28 found 14 errors needing both panels, with minima of 7–22 under the independent likelihood. **None of the three primary paths visited the correct group for any of the 14, even temporarily.** Long search used 102 answers on these titles. Only four received as many answers as the independent minimum. Independent long search spent 96, met the minimum count on three and recovered none. Even the low-price run recovered none. The Q28 comparison is descriptive for the dependent model since its likelihood differs. The 419/430 ceiling allows hindsight selection of arbitrary subsets and cannot be interpreted as expected policy performance.

## Controls and sensitivity

| Rule | Original correct / spend | Reverse correct / spend |
|---|---:|---:|
| Independent one step | 307 / 607 | 268 / 659 |
| Independent two steps | 307 / 1,417 | 267 / 1,589 |
| Independent long | 300 / 2,212 | 271 / 2,677 |
| Paired long at .001 | 294 / 3,433 | 263 / 4,032 |
| Paired long at .020 | 308 / 985 | 266 / 1,067 |
| Shared pool one step | 309 / 705 | 264 / 773 |
| Shared pool two steps | 303 / 860 | 267 / 860 |
| Shared pool long | 308 / 860 | 262 / 860 |
| Forced best pair | 301 / 860 | 254 / 884 |

The shared pool charges zero and ranks current plans by improvement. One step exhausted positive offers early. Truncating the three queues at the common spend gives **309, 306, 309** at 705 answers and **264, 264, 262** at 773. The forced baseline locks both fields per title. Its reversed run costs 884 and falls outside the 860 cap. These controls give no stable advantage for longer planning or the partial dependence correction.

## Reproducibility and limits

The [primary decision archive](https://github.com/yubi-OS/yubiOS/commit/66311006ef6ffb88d7c3c4554eebc7a485c7ff85) records [original](original-primary.json) and [reverse](reverse-primary.json) traces. The simulator exposes one requested bit at a time. Both traces replayed exactly. Masking held-out answer profiles left priors and the fitted law unchanged. The small exhaustive tests check one- and two-step values, a three-way synthetic recovery and the stop and continue branches. The long candidate set is restricted. Neither full dynamic programming to 22 steps nor global optimality was tested.

For a repeatability check we sent the 14 mixed-only title strings and Nannies directly to Cloudflare Workers AI using @cf/baai/bge-m3, CLS pooling. The [archived repeat](refresh.json) holds 15 × 1,024 little-endian float32 values. Cosines against the archived titles ranged from .99999819 to 1. All 15 retained the same initial prediction, selected path and final prediction. This targeted repeat measures stability on known inputs. It is not independent validation or a lens comparison.

Use the one-step reader as an advisory baseline. The next test should freeze a rule for retaining or revisiting a previous prediction using only evidence available at the time, then compare final repairs, lost repairs, harms and cost on independent data. The mixed-only cases also require better search because the measured paths never reached their correct group.
