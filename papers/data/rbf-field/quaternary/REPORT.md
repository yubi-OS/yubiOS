# Q37 · Does O*NET Level improve recognition beyond Importance?

**The additional channel produced a small one-sided gain. Keep Q35 as the working comparator.** At 705 paired fields Q37 tied Q35 on 117 updated original titles and added three correct votes on 126 reverse titles. The reverse advantage shrank to one when each scalar rating incurred a separate charge. No primary comparison passed the planned two-direction test.

[Study plan](PLAN.md) · [Prediction lock](https://github.com/yubi-OS/yubiOS/commit/73bfe7e0309ddea966821ad343b51920a6537f8c) · [Sources](SOURCES.md) · [Equations](../MATH.md#quaternary-ratings) · [Replay](../../../../tools/rbf-field/FOUR.md) · [Scores](results.json)

## What changed

The December 19 review proposed recovering discarded Level ratings, distinguishing the four ways two candidates can share evidence, and feeding a coupled vector kernel into a multinomial reader. We kept the trained Q35 acquisition policy, its Importance-based vote, the original family boundary and archived title embeddings. We did not add a post-switch veto, triangle curl or synthetic second bit. The four rating symbols are measured binary pairs. The four support cells describe two groups' responses to those symbols. They answer different questions.

The rebuild matched all 66,272 archived Importance bits in O*NET 27.0. Restore both ratings at hundredth precision for the references. For evaluation take only the 243 matching titles with a changed, comparable O*NET 30.3 rating. That leaves 117 titles in 86 families and 126 in 104 families. There were 629 unchanged titles. Changed ratings are new to the fits. The titles, labels and ontology have been studied before. This is a release transfer with familiar titles, and its denominator differs from Q35's 430 and 442. The historical 421 cannot serve as this subset's ceiling.

## The cost matters

Run Q35 afresh on each eligible panel with 30.3 Importance only. The order, 22-field cap and every retained subset match across readers at a given checkpoint. A Level request counts even when the value is unavailable. The strict schedule stops after 352 pairs and one additional Importance response. The 705-Importance comparator continues the same queue. Both spend 705 scalar requests.

| Conditions per panel | Original correct | Reverse correct |
|---|---:|---:|
| Title only | 77/117 | 72/126 |
| Q35, 705 Importance ratings | 92/117 | 81/126 |
| Q37, 705 scalar requests | 92/117 | 82/126 |
| Q37, 705 paired fields, 1,410 scalar requests | 92/117 | 84/126 |
| Q35 with all 76 Importance ratings per title | 89/117 | 84/126 |
| Q37 with all 76 pairs per title | 89/117 | 85/126 |

With 705 scalar requests the paired differences versus Q35 were one gain and one loss on the original side and four gains and three losses in reverse. The 95% intervals in percentage points were [−2.48, 2.50] and [−3.28, 4.92]. A binary extension on the same 353 fields also reached 92 and 82. The scalar-budget gain does not isolate Level.

The exact paid-subset ceilings were 101 and 93 at 705 fields, and 100 and 88 at 353. These use the correct group only in the post-lock audit. All readers rank the same discovered groups that can produce a verified native Importance vote. Q35's bounded menu may omit feasible subsets at long histories. No exhaustive full-profile ceiling was computed.

## Which features helped?

Each cell gives unconstrained first choices followed by accepted native votes, at 705 paired fields. The last seven readers share cross-fitted histories and a multinomial loss.

| Reader | Original raw / final | Reverse raw / final |
|---|---:|---:|
| Frozen Q35 | 92 / 92 | 86 / 81 |
| Refit 13 features | 91 / 91 | 85 / 81 |
| Binary extension | 93 / 92 | 86 / 82 |
| Q37 anisotropic | 91 / 92 | 87 / 84 |
| Isotropic Hamming | 91 / 92 | 87 / 84 |
| Remove coupled kernel | 91 / 92 | 86 / 84 |
| Remove four support counts | 91 / 91 | 87 / 84 |
| Remove both spectral degrees | 91 / 92 | 87 / 83 |

Q37 corrected Historians and lost Non-Destructive Testing Specialists in the original direction. It corrected Transportation Inspectors, Solar Energy Installation Managers and Jewelers and Precious Stone and Metal Workers in reverse. These are comparisons with Q35. The kernel ablation tied the main final totals on both sides. The data give no clear advantage to a particular metric or to the coupled feature.

| Q37 minus comparator | Original wins / losses, 95% interval in points | Reverse wins / losses, 95% interval in points |
|---|---|---|
| Q35 | 1 / 1 [−2.48, 2.50] | 3 / 0 [0.00, 5.56] |
| Binary extension | 1 / 1 [−2.52, 2.42] | 2 / 0 [0.00, 4.10] |

The criterion required strictly positive lower bounds in all four comparisons. Each interval resamples five-digit families 9,999 times with both votes paired, conditional on the schedules. No model or threshold was chosen from these results.

## What information did the second bit carry?

| Paid source symbol | Original | Reverse |
|---|---:|---:|
| 00 · low Importance, low Level | 284 | 250 |
| 01 · low Importance, high Level | 0 | 2 |
| 10 · high Importance, low Level | 244 | 260 |
| 11 · high Importance, high Level | 131 | 148 |
| Unavailable Level | 46 | 45 |

At cutoffs 3 and 4, only **2 of 1,319** usable paid pairs occupied 01. Across all fields, 28 of 17,080 did. Level mostly subdivided the high-Importance cases. This imbalance limits what a symmetric four-symbol distance can express about the observed sample. It does not invalidate the spectrum of the full alphabet.

**Exploratory after scoring.** Shuffle only valid paid Level bits within panel, field and Importance bit. Preserve masks, the binary witness menu, all fits and purchases. There were 279 and 329 bits in groups with both Level values. Of 99 shuffles, 85 and 46 respectively matched or exceeded the observed final totals. The shuffled averages were 91.86 and 83.48. This is a sensitivity check with limited variation, not an independent test. [All 198 trials](shuffle.json)

## Reference coverage

| Stratum | Original Q35 → Q37 | Reverse Q35 → Q37 |
|---|---:|---:|
| Minor group present in references | 73 → 73 / 94 | 72 → 74 / 99 |
| Minor group absent | 19 → 19 / 23 | 9 → 10 / 27 |
| SOC 53 | 2 → 2 / 4 | 4 → 5 / 6 |
| SOC 13 | 4 → 4 / 4 | 7 → 7 / 11 |

The SOC strata overlap the coverage strata. Small counts limit interpretation. A follow-up should compare the stored continuous ratings or reference-only ordinal bins with these fixed cuts on another held-out source. The current buyer was trained to select useful Importance measurements. It has never been optimized to buy Level separately.
