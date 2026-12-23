# Q33 · Can the reader close the gap to the uncapped hindsight result?

**The new reader closed 17 of Q32's 115 missing classifications at 705 checks.** It reached 323/430 (75.12%), up from 306. That leaves 98 to the paired-law hindsight result of 421. Reverse rose from 261 to 282 out of 442. Q33 uses additional, fixed descriptions of each occupation group. With the archived inputs alone it reached 303 and 272.

[Protocol](PLAN.md) · [Math](../MATH.md#directed-allocation) · [Run the reader](../../../../tools/rbf-field/ALLOCATE.md) · [Scores](results.json) · [Original decisions](original.json) · [Reverse decisions](reverse.json)

## A question can contribute before it changes the winner

For **Cement Masons and Concrete Finishers** (original index 187) the native vote was 51, production. An affirmative answer on operating equipment alone kept 51. A negative answer on working with computers alone also kept 51. Together they gave the recorded group 47, construction and extraction. The first question received zero estimated immediate gain. It reduced the distance to a plausible alternative, which justified asking it. This example was selected after scoring.

The reader still has to produce a winning subset under the original Q29 rule. Its learned scores rank the possible groups and direct the next check. A large score alone cannot replace the current group. The [66 descriptions](anchors.json) encode the meaning of each of the 22 groups through a short group description, roles and tasks. We authored them with knowledge of the project and its prior results, using the [2018 SOC major groups](https://www.bls.gov/soc/2018/major_groups.htm) as the framework. They are extra domain knowledge, frozen before this study's fits and scores. We used no individual title-to-code lookup for the reader. These panels have been studied before.

## What changed at 705 checks?

| Reader | Original / 430 | Reverse / 442 |
|---|---:|---:|
| Q29 greedy | 309 | 265 |
| Q32 | 306 | 261 |
| New ranking on Q32 purchases | 308 | 270 |
| Q33 without group descriptions | 303 | 272 |
| Q33 with descriptions shifted by one group at inference | 299 | 242 |
| Q33 with group descriptions, immediate gain only | 315 | 265 |
| **Q33 with group descriptions and partial progress** | **323** | **282** |

Changing the final selection on Q32's original purchases added two correct classifications. Changing the purchases as well added another 15. Q33 repaired 58 of the original 151 errors and harmed 14 initially correct titles. Q32 repaired 43 and harmed 16. In reverse Q33 repaired 50 and harmed 15. It asked on 173 original titles and 169 reverse, fewer than Q32's 186 and 187. The gain came from how it used the checks, despite reaching fewer titles.

| Q33 minus comparator | Original wins / losses | Difference in points, 95% interval | Reverse wins / losses | Difference in points, 95% interval |
|---|---:|---:|---:|---:|
| Q32 | 29 / 12 | +3.95 [+1.35, +6.56] | 34 / 13 | +4.75 [+1.46, +7.99] |
| Q29 greedy | 28 / 14 | +3.26 [+0.47, +6.11] | 39 / 22 | +3.85 [0, +7.81] |
| Immediate gain only | 12 / 4 | +1.86 [0, +3.76] | 24 / 7 | +3.85 [+1.33, +6.45] |

There were 9,999 paired resamples of 211 original or 220 reverse five-digit families. These intervals condition on fitted models and the actual allocation. Families compete for a shared budget and the two directions use the same corpus. Both comparisons against Q32 cleared zero. The predeclared criterion for superiority to greedy in both directions **was not met** because the reverse lower bound equals zero. The shifting control measures reliance on the mapping. It is one fixed rotation, not a randomization test.

## Where the 98 remaining errors come from

The [Q32 audit](../retention/REPORT.md) replayed 142 successful target-aware solutions. Those subsets cost 547 checks in total and can take 279 correct to 421. They use the target and all ratings to decide which answers to count. The other nine titles have no winning subset under that law.

| Loss from 421 at 705 checks | Q32 | Q33 |
|---|---:|---:|
| Minimum exceeds 22 answers | 2 | 2 |
| Recoverable but untouched | 37 | 34 |
| Asked, below the minimum count | 24 | 20 |
| Sufficient count, no winning subset | 26 | 23 |
| Winning subset purchased, correct class missed | 10 | 5 |
| Initially correct, finally wrong | 16 | 14 |
| **Total shortfall** | **115** | **98** |

Q33 raised the purchased-set hindsight result from 332 to 342 and reduced the gap between that result and actual decisions from 26 to 19. The remaining gap breaks down as 2 from the cap, 77 from where and what to ask, and 19 from selecting the vote. In reverse the purchased evidence could support 305 correct, with eight missed repairs and 15 harms. We have no corresponding uncapped reverse bound.

Of 705 original purchases, 122 had zero estimated immediate gain and positive partial credit. Among 32 titles that began this way, eight were repaired and two harmed. Reverse had 127 such purchases and 38 such starts, with eleven repairs and four harms. In the primary runs, 25 and 42 reported class changes could not have been made with any single purchased answer on those titles. These subgroup counts are descriptive.

## Does buying more evidence close the rest?

| Spend | Original achieved | Original hindsight on purchases | Reverse achieved | Reverse hindsight on purchases |
|---|---:|---:|---:|---:|
| 705 | 323 | 342 | 282 | 305 |
| 3,000 | 322 | 362 | 300 | 343 |
| Every answer, 32,680 or 33,592 checks | 323 | 421 | 312 | Unmeasured |

At 3,000 checks there were 21 missed repairs and 19 harms on the original split. More attainable classes gave the ranker more ways to lose a correct result. Buying all fields removes the 22-check cap and the acquisition problem. It changed 38 original classifications relative to 705 checks, gaining ten correct and losing ten. In reverse it gained 35 and lost five. Voting with every answer indiscriminately scored 292 and 256.

**The most useful diagnostic is the full-information ranking.** On all 430 original titles the learned leader could be made to win the Q29 vote. The unconstrained leader itself was correct only 323 times. Even a perfect subset search for that leader cannot recover any of the 98 missing correct titles. The 421 result identifies what could be justified by some subset after seeing the target. It gives no procedure for identifying the target.

The next test should separate learning the target from finding supporting evidence. First compare a stronger class model against the fully observed 323 and 312 on fresh held-out families. Test whether it can identify a correct group among several plausible alternatives before changing acquisition. Then measure how much of any improvement survives at 705 checks. Keep the new group descriptions and the original inputs separate in both comparisons.

## Audit trail

The [plan and descriptions](https://github.com/yubi-OS/yubiOS/commit/7ea143f53e691449b128f4616b0ca6ad36304eaa), [Cloudflare vectors](https://github.com/yubi-OS/yubiOS/commit/88c84ee3e37d22042c81406624b1e7e726521c17), [reader](https://github.com/yubi-OS/yubiOS/commit/d1564b13b3c43532beb1f6b941e82f9a554b190a), [decision lock](https://github.com/yubi-OS/yubiOS/commit/375cc6347493e72638c0f1536c4e13ef00370255) and [scores](https://github.com/yubi-OS/yubiOS/commit/8af904a58fdad3067f9de60ed781d3a563d9de3f) are separate commits. [Data terms](../reachability/LICENSE.md)
