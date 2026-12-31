# Q35 · Can the next answer make the correct competing group attainable?

**The forecasts helped rank purchases. At the same 705 checks, the new schedules made six more correct groups attainable on the original panel and five more in reverse. Final recognition rose by two and five.** Only the reverse comparison cleared the planned positive lower bounds.

The [plan](PLAN.md) compared Q35 with Q33. Neither attainability nor recognition improved with a strictly positive lower bound on both panels. Q33 remains the comparator for this purchase test. [Q33’s own test](../allocation/REPORT.md) used Q29 greedy and missed its reverse bound. Later, [Q36](../memory/REPORT.md) and [Q36b](../reliability/REPORT.md) held Q35’s purchases fixed to isolate the effect of changing the final vote. [Q42](../corroboration/REPORT.md) compared a new schedule with Q35’s. Q35 remains a candidate for independent testing.

[Study plan](PLAN.md) · [Frozen decisions](https://github.com/yubi-OS/yubiOS/commit/a1fefb50f837fe006b9a5499cc8a4f404cef26f1) · [Scores](results.json) · [Equations](../MATH.md#forecasting-attainment) · [Offline replay](../../../../tools/rbf-field/ATTAIN.md)

## What changed

We held Q33's reader, native paired vote, archived Cloudflare vectors, authored descriptions, maximum of 22 checks per title and overall budget fixed. The original direction holds out 430 titles in 211 families. The reverse direction holds out 442 in 220. These familiar panels swap roles in one ontology.

For each field still available, simulate both answers. Which currently blocked competitors could win the native vote on a subset of the resulting history? Q34 compares the three leading groups, then Q35 estimates the chance of each answer given the proposed class, title and observed history. It adds a weighted opportunity to the existing Q33 priority. Closing part of a deficit earns smaller credit. Only then does the scheduler ask for the highest priority field across titles. A single Boolean costs one check even when later discarded.

The answer fit used four reference-family folds, rebuilding all rates and neighbors outside each query fold. The 125,528 and 122,120 training records are repeated field forecasts from 442 and 430 reference titles. They are dependent. Held-out codes, correct classes and undisclosed fields are absent from the decision interface. The final Q33 subset vote uses the learned Q33 ranking. Q34 affects scheduling only.

## Results at exactly 705 checks

| Panel | Schedule | Titles asked | Newly attainable | Total attainable | Repairs | Harms | Final correct |
|---|---|---:|---:|---:|---:|---:|---:|
| Original | Q33 | 173 | 63 | 342 | 58 | 14 | 323 |
| Original | Q35 | 176 | 69 | **348** | 61 | 15 | **325** |
| Original | Native answer rates | 177 | 69 | 348 | 59 | 14 | 324 |
| Original | Without Q34 pair update | 177 | 66 | 345 | 58 | 14 | 323 |
| Reverse | Q33 | 169 | 58 | 305 | 50 | 15 | 282 |
| Reverse | Q35 | 180 | 63 | **310** | 55 | 15 | **287** |
| Reverse | Native answer rates | 179 | 61 | 308 | 51 | 15 | 283 |
| Reverse | Without Q34 pair update | 179 | 64 | 311 | 55 | 15 | 287 |

Repairs and harms are relative to the original title-only vote, correct on 279 and 247 titles. Attainable means that at least one subset of the actual purchases, including the empty set, can produce the recorded class. The exact search uses the recorded class only after freezing decisions. Recognition counts the final votes chosen without that knowledge. The native-rate and no-pair controls run their own queues. Q35 shared 584 and 590 title-field purchases with Q33.

| Q35 versus Q33 | Gains / losses | Net | Percentage points [paired 95% interval] |
|---|---:|---:|---:|
| Original attainable | 7 / 1 | +6 | +1.40 [0.00, 2.88] |
| Reverse attainable | 5 / 0 | +5 | +1.13 [0.23, 2.20] |
| Original recognized | 3 / 1 | +2 | +0.47 [−0.44, 1.44] |
| Reverse recognized | 5 / 0 | +5 | +1.13 [0.23, 2.24] |

Both directions had to have a strictly positive lower bound for each claim. Neither claim passed. The 9,999 paired family resamples condition on the realized schedules. They do not repeat training or allocation. Native rates matched original attainability. Omitting the pair update matched reverse accuracy and added one attainable case. The result cannot be attributed entirely to either component.

## How well did the pre-purchase forecast work?

On the same 705 Q35 purchases, predict a first transition from impossible to attainable for the true group. The event is counted once per title, on the first paid prefix containing a winning subset. A check on an already attainable title counts as zero. The model can assign that check a positive probability because it does not know the label.

| Panel | Forecast | Expected / observed events | Brier score ↓ | ROC AUC ↑ | Events among 100 highest forecasts |
|---|---|---:|---:|---:|---:|
| Original | Learned | 59.35 / 69 | 0.06021 | 0.917 | 44 |
| Original | Native rates | 73.21 / 69 | 0.06255 | 0.901 | 42 |
| Reverse | Learned | 77.23 / 63 | 0.05887 | 0.925 | 45 |
| Reverse | Native rates | 101.31 / 63 | 0.06752 | 0.906 | 42 |

Ranking and mean squared probability error improved in both directions. The learned event totals undershot by 9.65 and overshot by 14.23. The true group appeared on the actual answer's predicted branch for 66 of 69 and 63 of 63 first openings. The forecast uses three groups and a bounded future subset search. The event audit allows all 22 groups and exact paid subsets. These scores describe selected purchases on adaptive trajectories. They cannot establish calibration across all possible questions.

In 99 post-score randomizations, keep each title's Q35 purchase count and draw fields uniformly without replacement. Original attainable totals averaged 303.01 with range 297–308. Reverse averaged 260.56 with range 253–266. None matched Q35. This measures the value of the chosen fields conditional on the allocation. Q33 is the stronger comparison.

## Following two decisions

These original examples were selected after scoring.

* **Audio and Video Technicians, row 162.** Before global check 348, Q35 assigned 0.149 probability to opening the correct class. A positive Thinking Creatively rating made group 27 attainable on the seventh local purchase. One valid subset combined it with below-threshold ratings for mechanical repairs, helping others, mathematics and operating equipment. The reader selected 27, switched several more times and finished correctly. Q33's purchases could never produce 27 on this title.
* **Robotics Technicians, row 228.** Mathematics and drafting together opened engineering at local check two. Q35 selected 17 and then moved to 49 on the next check. It finished there despite still possessing the two supporting ratings. Acquisition succeeded and the final selection failed.

## What remains

The original deficit to the uncapped paired-law hindsight result is **421 − 325 = 96**. The paid sets leave 73 unavailable. Another 23 consist of 15 harmed initial votes and eight missed repairs. Of those eight, three had been selected correctly during the trajectory and five were never selected. In reverse, the 23-case paid gap splits into 15 harms, six lost repairs and two never selected. No reverse uncapped ceiling is inferred.

Q33 left 79 unavailable and 19 unconverted on the original panel. Q35 reduced the former by six while increasing the latter by four. A useful next comparison would freeze these purchases and test a retention rule that compares the best previously supported vote with each new one. Count saved repairs and new harms separately. The post-score trajectory labels must stay outside that rule.
