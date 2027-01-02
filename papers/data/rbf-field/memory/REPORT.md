# Q36 · Can a learned rule preserve earlier correct decisions?

**Keep Q35.** Across the same purchases Q36 finished three votes behind on the original panel and tied in reverse. None of the nine known temporary repairs survived to the end. The rule sometimes protected a correct vote for one more step, but also delayed or blocked genuine recoveries.

[Study plan](PLAN.md) · [Decision lock](https://github.com/yubi-OS/yubiOS/commit/6127f36970737009939695ca15f35be0e5af50bd) · [Results and trajectories](results.json) · [Equations](../MATH.md#preserving-earlier-votes) · [Replay](../../../../tools/rbf-field/MEMORY.md)

## What was held fixed

Replay Q35's 705 main purchases in each direction, keeping the title, field, order, answer, Q33 reader and paired vote fixed. Each candidate needs a winning subset of already purchased ratings. Earlier subsets remain valid after another purchase. Q36 retains the original vote and every subsequent Q35 winner, compares them after each answer, and has no influence on the buyer. All 1,410 Q35 decisions and their supporting subsets matched at replay. No new calls or purchases were made.

Four five-digit family folds generate reference histories. Inside each fold, refit the underlying Q33 model and use its directed questions to simulate ten purchases per excluded title. An inner split that omitted the only remaining family in a major group would lose that group. Keep such singleton families as references only in that inner fit. The outer query families remain excluded. The main fit used 777 original and 811 reverse ambiguous prefixes, with 1,350 and 1,309 in the wider comparison. These are repeated measurements. Q35 evaluation histories can reach 22 purchases and follow a different buyer. Performance beyond ten steps is an extrapolation.

## Final votes

| Reader on identical purchases | Original correct / 430 | Repairs / harms | Reverse correct / 442 | Repairs / harms |
|---|---:|---:|---:|---:|
| Title only | 279 | 0 / 0 | 247 | 0 / 0 |
| Q35 | **325** | 61 / 15 | **287** | 55 / 15 |
| Q36 learned retention | 322 | 58 / 15 | 287 | 55 / 15 |
| Refit without history features | 324 | 60 / 15 | 287 | 54 / 14 |
| Most frequent Q35 winner | 316 | 49 / 12 | 269 | 31 / 9 |
| Wider learned comparison | 325 | 61 / 15 | 287 | 55 / 15 |

Repairs and harms start from the title vote. Against Q35, Q36 gained zero correct titles and lost three in the original direction. All three were genuine Q35 repairs, on panel rows 152, 162 and 231. In reverse it changed three wrong votes to other wrong votes. The 95% paired intervals for net accuracy change were [−1.566, 0.000] and [0.000, 0.000] percentage points from 9,999 family resamples conditional on the fixed schedules. Neither lower bound exceeded zero. The reverse interval reflects identical per-title correctness on this panel. It cannot establish equivalence on new data.

## At the moment of a switch

| Q35 event | Original | Reverse |
|---|---:|---:|
| Correct to wrong | 33 | 32 |
| Q36 correct immediately after the same purchase | 6 | 3 |
| Q36 continuously correct from before that event through the end | 4 | 2 |
| Wrong to correct | 79 | 72 |
| Q36 correct immediately after the same purchase | 68 | 67 |

The rows count events, including repeated switches on a single title. Across both panels Q36 was correct at 9 of 65 Q35 destructive changes and missed 16 of 151 genuine changes at that same step. The nine event-level successes are distinct from the nine titles below. Q35 could repair a mistake later, explaining why short-term protection yielded no additional final successes. Counting each reader's own transitions, Q35 made 151 repairs and 65 harmful changes. Q36 made 138 repairs and 55 harmful changes.

## All nine previously lost repairs

Each title began wrong, became correct under Q35, then finished wrong. The first correct step counts purchases for that title. The final two columns give major-group codes. The study used the cases only for a post-lock audit.

| Panel and row | Title | First correct step | True group | Q35 and Q36 final group |
|---|---|---:|---:|---:|
| Original 68 | Slaughterers and Meat Packers | 2 | 51 | 45 |
| Original 228 | Robotics Technicians | 2 | 17 | 49 |
| Original 408 | Postal Service Mail Sorters, Processors, and Processing Machine Operators | 1 | 43 | 51 |
| Reverse 26 | Geodetic Surveyors | 11 | 17 | 19 |
| Reverse 38 | Online Merchants | 2 | 13 | 41 |
| Reverse 67 | Transportation Inspectors | 2 | 53 | 33 |
| Reverse 130 | Refuse and Recyclable Material Collectors | 1 | 53 | 47 |
| Reverse 186 | Demonstrators and Product Promoters | 6 | 41 | 27 |
| Reverse 396 | Bridge and Lock Tenders | 1 | 53 | 47 |

For Robotics Technicians both rules selected engineering at check two, switched away at check three and stayed wrong. For postal sorters Q36 held the correct group through check five, one check longer than Q35. It switched away at check six. For Transportation Inspectors Q36 missed several later returns to the correct group. No control rescued any of the nine at the end.

## How much could memory recover?

| Retrospective ceiling | Original | Reverse |
|---|---:|---:|
| Best group ever chosen by Q35, including the initial vote | 343 | 308 |
| Any winning subset of purchased ratings | 348 | 310 |

A perfect choice among earlier votes could add 18 original successes, comprising 15 initial votes and three lost repairs. In reverse the corresponding headroom is 21, comprising 15 initial votes and six lost repairs. Five and two more correct groups were attainable without ever being selected. These are hindsight counts.

A useful next test would train directly on pairs of proposed switches, weighting a title once regardless of how often it flips. Measure support from independently acquired evidence for the incumbent and challenger. Evaluate the decision to change on fresh families and report the cost of rejected true repairs alongside prevented errors.
