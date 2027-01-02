# Q38 · Can the reference data teach us how to encode Importance and Level?

**The reference data produced usable field-specific rules. The accuracy test was inconclusive.** At 705 paired fields, adaptive resolution gained one correct vote in each direction over the matched fixed thresholds, with no losses. Continuous ratings gained the same number. Both lower confidence bounds were zero. Keep the current benchmark.

[Plan](PLAN.md) · [Prediction lock](https://github.com/yubi-OS/yubiOS/commit/01424c4b61d108f7bfe10eb97e32609fbbb6737f) · [Scores](results.json) · [Reference sensitivity](sensitivity.json) · [Equations](../MATH.md#rating-geometry) · [Replay](../../../../tools/rbf-field/ALPHABET.md) · [Source workbooks](../quaternary/SOURCES.md)

## What was held fixed

Q38 reuses Q37's 243 O*NET occupations with changed 30.3 ratings. The two panels contain 117 titles in 86 five-digit families and 126 in 104 families. The titles and outcomes were familiar from earlier studies. Each fit uses only the opposite reference families at release 27.0. No new embeddings or production calls were needed.

Q35 chooses the fields using thresholded Importance. Every reader sees the same purchases and can return only a class supported by a verified native Importance subset. Q38 varies how the coupled vector RBF reads the rating pairs. Each of seven matched readers refits a softmax using the same 13 base features and one vector score per candidate. The fixed control uses the Q37 cuts at Importance 3 and Level 4. All seven use reference-scaled bandwidths and omit Q37's six extra support and spectral features. Q37 therefore serves as a separate system comparison.

## Recognition at 705 paired fields per panel

Each pair costs two scalar requests, even if Level is missing. Each accuracy cell shows the unrestricted first choice followed by the final verified vote. Loss is mean negative log probability of the true group in natural units before verification, computed from archived logits rounded to millionths. Lower loss is better.

| Reader | Original /117, raw → final | Reverse /126, raw → final | Original loss | Reverse loss |
|---|---:|---:|---:|---:|
| Fixed thresholds | 91 → 91 | 85 → 81 | 0.8542 | 1.1749 |
| Continuous | 91 → 92 | 86 → 82 | 0.8529 | 1.1741 |
| Joint quartiles, Hamming | 90 → 91 | 86 → 82 | 0.8359 | 1.1861 |
| Joint quartiles, cyclic Lee | 92 → 92 | 87 → 82 | 0.8417 | 1.1834 |
| Joint quartiles, absolute gap | 91 → 91 | 86 → 82 | 0.8361 | 1.1848 |
| Learned projection, four bins | 91 → 91 | 88 → 84 | 0.8421 | 1.1796 |
| **Learned projection, 2/4/8 bins** | **92 → 92** | **86 → 82** | **0.8441** | **1.1772** |
| Prior Q35 | 92 → 92 | 86 → 81 | — | — |
| Prior Q37 | 91 → 92 | 87 → 84 | — | — |

The primary paired difference was +0.85 and +0.79 percentage points. The 9,999 family resamples gave percentile 95% intervals of [0, 2.59] and [0, 2.54]. Both needed a strictly positive lower bound. Continuous ratings reduced loss slightly on both panels, but their gains also had zero lower bounds. Fixing the learned projection to four bins gained three reverse votes, with one gain and one loss on the original panel. These secondary comparisons are descriptive. Choosing a different winner per panel would use the outcomes twice.

**Which decisions changed?** Relative to fixed thresholds, adaptive resolution corrected Non-Destructive Testing Specialists (17-3029.01). Continuous ratings instead corrected Historians (19-3093.00) after verification. Both corrected Jewelers and Precious Stone and Metal Workers (51-9071.00) on the reverse side. All three had 22 purchased fields. Neither approach improved the count among titles with unseen three-digit minor groups, which stayed at 19/23 and 9/27.

## Was the fourth state useful?

The original fixed symbols 00, 01, 10 and 11 occurred 284, 0, 244 and 131 times on the original panel and 250, 2, 260 and 148 times in reverse. Of 1,410 paired requests across panels, 91 lacked a usable Level. Joint quartiles populated all four bins with counts of 127, 164, 186, 182 and 124, 138, 193, 205 respectively. Filling the sparse state by changing its meaning produced no consistent advantage. Cyclic Lee makes bins 0 and 3 neighbors. It added one verified vote over ordinary ordinal distance on the original side and none in reverse.

| Reference fit | Two bins | Four bins | Eight bins | Level alone | Importance alone | Both |
|---|---:|---:|---:|---:|---:|---:|
| Original | 76 | 0 | 0 | 33 | 11 | 32 |
| Reverse | 75 | 1 | 0 | 35 | 7 | 34 |

All selected bins were occupied on their training references. On paid complete pairs, the two-bin counts were 307 and 352 on the original side and 277 and 375 in reverse. The remaining eight reverse pairs populated the one four-bin field with counts 2, 2, 1, 3. The four inner folds also chose two bins on 303/304 and 302/304 field fits.

**The objective affects the apparent resolution.** The equal-bin contrast has different spread at different alphabet sizes. As a reference-only sensitivity check after locking predictions, dividing by the pooled standard deviation of the weighted contrast changed 10 and 16 field resolutions. Counts for 2/4/8 became 66/7/3 and 59/17/0. This check produced no alternative test predictions. The primary 151/152 result cannot establish that two states are intrinsically sufficient. A binary split learned from Level or a mixture can differ substantially from the original Importance bit.

## Costs and remaining errors

| Evidence per panel | Fixed | Continuous | Adaptive | Q37 | Exact paid ceiling |
|---|---:|---:|---:|---:|---:|
| 705 scalar requests, 352 pairs plus one Importance | 92 / 79 | 92 / 80 | 93 / 80 | 92 / 82 | 100 / 88 |
| 705 paired fields, 1,410 scalar requests | 91 / 81 | 92 / 82 | 92 / 82 | 92 / 84 | 101 / 93 |
| All 76 pairs per title | 90 / 84 | 90 / 84 | 90 / 84 | 89 / 85 | Unmeasured |

Each cell gives original and reverse correct counts. Title alone scored 77 and 72. At 705 individual readings Q35 can instead buy 705 Importance ratings for 92 and 81. The adaptive reader gained one original and lost one reverse against that equal-cost option. Full profiles use the separate Q37 full-history menu. They do not preserve every prior prefix choice.

At 705 paired fields, the post-lock exact subset search leaves **9 and 11** attainable titles unresolved by adaptive ranking and menu selection. Another **16 and 33** titles have no winning subset among the paid fields. These are ceilings conditional on the purchase order and native voting rule. The older 421/430 figure concerns a different population and evidence search.

Four of the 33 reverse cases had the correct adaptive first choice but no native witness. The exact search ruled out every paid subset for Janitors and Cleaners (19 fields), Arbitrators, Mediators, and Conciliators (22), Lawyers (9), and Mental Health Counselors (22). A wider search of the same menu cannot recover these four. A useful follow-up would test whether a different purchase changes feasibility, with the native verification rule kept fixed.
