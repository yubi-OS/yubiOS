# Q30 · Do two views of the next answer improve stopping?

Protocol before Q30 scoring, following [Q29](../adaptive/REPORT.md) and the [paired hindsight audit](../reachability/PAIRED.md). Those results are known. This is a new policy on previously studied observations. Retain the original grouped O*NET split (442 references, 430 held out) and reverse it for sensitivity. Use the same native title prior, all 1,024 coordinates, 35 skills and 41 activities, threshold 3, one purchase per field, cap 22 and price .005. [Source and license](../reachability/LICENSE.md).

## Two forecasts

Use Q29's disjoint paired conditional rates as one view. The second is a mixture over complete reference profiles within each class. Give profiles equal initial mass within class. A profile predicts a bit with probability .8 times its bit plus .2 times the class smoothed marginal rate. Reweight profiles within each class after each answer by their own likelihood. The coefficients are fixed design choices.

Map each Bernoulli forecast to the positive unit circle by taking square roots of no and yes probabilities. Normalize the sum of the two vectors and square the yes coordinate. Use this rate both for planning and class updates. This tests an adaptation of the [fusion references](../SOURCES.md#hyperspherical-fusion), without imputing unobserved ratings. Compare identical search with arithmetic averaging, profiles alone and pairs alone. Include a spherical one-step ablation.

## Frozen actions

First try the best single-field expected accuracy gain across every remaining field. If none pays for itself, search contingent plans up to three questions among the eight highest mutual-information fields, restricted by remaining budget. Optimize terminal model accuracy less expected cost by backward induction, allowing early stopping in each branch. Execute a selected contingent plan one verified bit at a time. Reconsider the full menu at each leaf. Keep the current result on ties with stopping. This priority protects single offers and limits the search. It does not solve the full 22-step problem.

Lock paths and predictions for each arm on both splits before the scoring program joins gold or Q28 minima. Verify single-step reproduction against Q29, small exhaustive cases, missing and invalid histories, held-out answer masking, no repeats and limits. Verify the Q29 one-, two- and long-step references against archived primary traces. Preserve the archived Q28 and paired hindsight bounds separately. They apply to their own class updates. Do not give the policy access to either.

## Comparisons

- Primary endpoint is paired utility (correct minus .005 times purchases) for spherical planning over Q29 one-step and over arithmetic planning on the original split. Require both lower bounds of paired 95% percentile intervals above zero for an improvement claim. Use 9,999 bootstrap draws of whole five-digit families, with the same resampled titles across arms, scaled to the split size. Report the reverse split separately.
- Report correct, spend, repairs, harms, wrong switches, lost repairs, unanswered titles and initial interventions with no positive immediate gain. Distinguish chosen plan depths from actual purchases. Check the original 14 mixed-only cases after locking.
- Compare pooled execution at 705 checks on both splits. With zero price, prioritize model gain per expected answer, recompute priority at the next branch, allow interruption at the pool limit and never pad exhausted queues. Compare at the smallest realized spend if necessary. Include Q29 greedy. Report previously measured Q29 two and long controls at their original common spend separately.
- These tests condition on familiar titles and fitted reference data. Do not choose a new threshold or promote the best observed arm after scoring. Archive the offline reader, traces, scores, mathematics and limits on PR #342.
