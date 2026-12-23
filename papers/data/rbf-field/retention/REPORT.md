# Q32 · Can a reader learn which evidence to buy and keep?

**Keep Q29 one-step at the shared budget.** Q32 bought evidence capable of supporting three more correct classes in hindsight on the original split. It finished with three fewer correct titles. Reversing the split produced seven more attainable classes and four fewer correct titles. This separates a modest change in the evidence acquired from a failure to turn that change into better decisions.

[Plan](PLAN.md) · [Equations](../MATH.md#learning-which-evidence-to-keep) · [Local reader and replay](../../../../tools/rbf-field/RETAIN.md) · [Results](results.json) · [Gap audit](gap.json) · [Original](original.json) · [Reverse](reverse.json)

## The missing 115 titles

Start with Q29's uncapped hindsight calculation. The evaluator knows the class and every rating and can choose a different subset for every title. Q32 knows the title embedding and receives one verified answer at a time. It must pay for every question even when its final vote drops that field.

| Original 430 titles | Correct still possible or achieved | Loss at this step |
|---|---:|---:|
| Recorded solutions with no per-title cap | 421 | 9 of 430 have no solution |
| At most 22 checks per title | 419 | 2 need 23 or 25 |
| Recoverable errors that received no checks removed | 382 | 37 |
| Purchases below the title's minimum removed | 358 | 24 |
| Enough answers but no winning subset removed | 332 | 26 |
| Winning subset available but another class selected | 322 | 10 |
| Initially correct titles switched to wrong | **306** | 16 |

The [post-lock audit](../../../../tools/rbf-field/retain-gap.mjs) replayed all 142 positive [Q29 solutions](../reachability/paired.json). The recorded sets total **547 checks for 421 correct**, or **499 for 419** under the cap. Both totals fit inside the 705-check pool with room to leave answers unused by the vote. The earlier optimization supplies minimum lengths and infeasibility findings. This check verifies the witnesses and adds their costs. Discovering those sets without knowing the target is the problem. No extra label was available to Q32 at decision time.

The original **309-to-421 gap was 112 titles**. Q32 widened it to 115. Under this allocation, perfect selection could reach at most 332, including the 279 initially correct titles that can always be kept with an empty subset. Even perfect retention would leave 87 of the capped 419 out of reach. Among the 26 remaining selection losses, 10 were missed repairs and 16 were avoidable harms. All ten missed target classes were already in the menu, so expanding the subset search alone cannot fix them.

## Matched comparison

| At 705 answers | Original / 430 | Reverse / 442 |
|---|---:|---:|
| Title only, zero checks | 279 | 247 |
| Q29 purchases, Q29 all-field vote | **309** | **265** |
| Q29 purchases, Q32 selection | 305 | 263 |
| Q32 purchases, all-field vote | 305 | 261 |
| Q32 purchases, best learned prefix | 303 | 260 |
| Q32 purchases, title-only ranking of attainable classes | 292 | 256 |
| Q32 single-question planner and learned selection | 306 | 261 |
| Q32 single or pair planning and learned selection | **306** | **261** |
| Hindsight using Q29 purchases | 329 | 286 |
| Hindsight using Q32 purchases | 332 | 293 |

At fixed cost the original run gained 10 and lost 13 titles relative to Q29, a difference of −0.70 percentage points (95% paired interval −2.51 to +1.21). Reverse gained 18 and lost 22, or −0.90 points (−3.74 to +1.89). Neither cleared the planned improvement test. On the original side Q32 repaired 43 initial errors, harmed 16 and lost three transient repairs. Reverse repaired 32, harmed 18 and lost eleven. The two schedules share the same 76 fields and voter. The pooled budget induces competition among titles. The 9,999 resamples of whole five-digit families hold the realized allocation and models fixed.

The original policy asked on 186 titles versus 230 for greedy. In the [gap audit](gap.json), that trade moved the recoverable but untouched count from 23 to 37. Insufficient counts dropped from 31 to 24 and wrong field combinations from 36 to 26. On reverse, 46 repairs were possible from the purchased fields. The reader selected 32 and harmed 18 initially correct titles. All 14 missed targets were offered.

| Paid checks | 0 | 200 | 400 | 705 | 1,400 | 3,000 |
|---|---:|---:|---:|---:|---:|---:|
| Original | 279 | 298 | 304 | 306 | 307 | 310 |
| Reverse | 247 | 256 | 262 | 261 | 263 | 266 |

The 3,000-check run achieved 310 on the original panel using 2,295 more answers than the benchmark. Only the dedicated 705-check run tests the primary comparison. Other nonzero columns come from one extended schedule. The two reference directions share the same familiar O*NET corpus.

## What the interventions identify

**A retained subset explains how the last vote was computed. It can leave out information used to choose that vote.** [Mechanistic interpretability research](../SOURCES.md#mechanistic-interpretability-and-acquisition) motivated three distinct checks.

1. **Replay the selected subset.** Every recorded class recomputed exactly under Q29. Of 705 paid answers the original run retained 103 and reverse retained 104. Removing any one retained field from that fixed vote changed its class in every case. The selector deliberately prefers a short witness. This local deletion result does not establish global minimality or unique causation.
2. **Remove a field and let the reader choose again.** Only 34 of 103 retained-field deletions changed the original decision. Twenty harmed correctness and five helped. Even among the 602 excluded answers, four deletions changed a class and three cost a correct decision. Reverse changed 62 of 104 and 13 of 601 respectively. Removing all retained fields together and reselecting changed 11 of 15 multi-field decisions and 16 of 18 in reverse. These interventions hold the purchase sequence fixed. The same title can contribute several deletions.
3. **Break the link between title and answers.** Reassign complete held-out profiles across titles, preserving dependencies within a profile. Replan from scratch in each of 19 permutations per direction. Correct counts ranged from 253 to 275 and 228 to 247, below 306 and 261. The one-sided plus-one value was .05 on each side, the smallest possible with 19 permutations. This checks dependence on matched evidence. It cannot distinguish Q32 from another competent user of evidence.

Q32 used a non-prefix final subset on 22 original titles and 30 reverse. Fifteen and eighteen final class changes respectively required at least two of the bought fields. The original planner proposed 114 pair starts, and the next purchase on that title matched the suggested partner 33 times. Reverse did so 26 times out of 79. Single-only planning tied the full method on both final counts.

**Example, original index 31.** Tank Car, Truck, and Ship Loaders started in 51. Q29 greedy finished in 47. Voting on all five Q32 answers returned 51. Retaining only the affirmative ratings for operating vehicles or equipment and documenting information produced the recorded 53. Neither field alone supports that move. This is a successful case selected after scoring.

## What to test next

The next useful distinction is between an answer's value for **choosing questions**, its value for **ranking possible classes**, and its role in **reproducing a vote**. Q32 trains the ranking on reference histories, then forecasts purchases using paired rates. That forecast is an approximation to the learned reranking step. It can overvalue a long route while another title goes untouched.

A fresh test could train on the reader's own reference-side purchase histories. Predict the incremental terminal benefit of spending the next check on an untouched title versus returning to one already queried. Intervene by exchanging those checks, rerunning the affected histories and measuring both lost and newly attainable classes. Hold a new ontology back for that decision. Internal BGE mechanisms remain unobserved.

## Evidence trail

The [protocol](https://github.com/yubi-OS/yubiOS/commit/5422f7c07a3304c14bb5b24cb17d1a627bcef2b2), [policy](https://github.com/yubi-OS/yubiOS/commit/507c5a47fba5f057d23a126f97e147d1f7fe63b6), [decision archive](https://github.com/yubi-OS/yubiOS/commit/904131ce4c1f195137e860dfcddb58369504ac32), [scoring](https://github.com/yubi-OS/yubiOS/commit/9d6ef4720741ca2908f235d6db4f8c31c4e60190) and [additional gap diagnostic](https://github.com/yubi-OS/yubiOS/commit/36455a1b34a303acf6e9f4d51740f5901410afe1) are separate commits. The exact loss partition is exploratory. [Input terms](../reachability/LICENSE.md)
