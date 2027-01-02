# Q38 · Learn the rating alphabet on reference families

At PR #342 head 2ff9310 replay the same Q37 release delta, archived Q35 orders, 22-field cap, native Importance witnesses and budgets. The 117 and 126 updated titles are now reused. This is a controlled follow-up on familiar data. No new inference calls, purchases or evaluation-driven model selection.

## Change only the kernel input

Use Q37's four reference-family folds, prefix lengths, centered class coupling, ridge and multinomial loss. For each arm add just one coupled vector score per candidate to Q33's 13 features. Use a matched fixed-threshold kernel as the primary control. Keep Q37's complete reader as a separate comparator. Exclude the six Q37 support and spectral summary features from all matched fits so they cannot convey threshold information into the new kernel comparison. Preserve the legacy Importance bit in the buyer, base features and witness rule.

1. Continuous Importance and Level, using squared distance on standardized ratings.
2. Four reference quantiles of a joint standardized score, with Hamming distance.
3. The same four ordered levels with cyclic Lee distance. Compare with ordinary absolute ordinal distance to check the endpoint wrap.
4. Joint partitions selected field by field for class discrimination and degree-two spectral alignment. Optimize among 2, 4 and 8 quantile bins on fixed projections of the standardized pair. Compare with the same optimization restricted to four bins.

Fit centers, scales, cut points, spectral choices and kernel bandwidth using the training side of each fold only. Keep missing and unpaid Level distinct, and preserve observed Importance when Level is missing. Normalize each kernel by its reference mean distance. Report state use, not just nominal capacity.

## Decision

Freeze fitted choices and votes before scoring. The primary arm is adaptive joint resolution against the matched fixed-threshold kernel at 705 paired fields. Require strictly positive lower 95% bounds for net final accuracy in both directions using 9,999 paired five-digit family resamples. Report raw first choices, verified votes, gains, harms, title-level log loss and the unchanged attainable ceilings. Keep 705 scalar readings (352 pairs plus one Importance) and full profiles separate. Report the continuous comparison and remaining controls descriptively. The test addresses discarded information in the coupled score, not a redesign of the question buyer or of admissible votes.
