# Q60 diagnostic follow-up after the primary scores

The nine-caption reader missed its improvement gate on both fresh panels. Keep the primary results and Q56 default fixed. Use two interventions to locate the failure. These are explanatory experiments on previously scored families. They are ineligible for a replication claim.

1. **Sentence selection.** Isolate the unique sentence containing two known participants and a known transfer predicate. Discard no words inside it. Pay for one additional CLS vector per report and rerank the original menus with both readers. Regenerate proposals to test coverage separately. No target, actor order, amount or polarity may choose the sentence. This requires source access.
2. **Matched supervision.** Use event block index modulo eight for folds within each dataset, holding out an entire 16-row dyad and its context edits. Refit the same predictor using 1,536 earlier references plus the other seven eighths of the original panel. Compare the ordinary fit, a twice-weighted paired role half-difference penalty on the added examples and a fit with original and background-edited training views each weighted one half. Also test training on the other primary construction family. Do not tune. Fold predictions share training data, so treat resampling as descriptive. Report what changes when the style is represented in training.

## Additional comparisons after the adaptation results

We added two controls after seeing the within-grammar gains. Both use the same held-dyad splits and report menus. They cannot count toward the primary decision.

3. **Matched Q56 supervision.** Refit Q56's role axes around its original prior on the same original training reports as Q60. For the two-view variant give each view half weight in the row loss and its within-view reversal loss. Preserve the voice head at inference. The available examples match. The fitting objectives differ.
4. **Mixed selection.** Use the background-balanced Q56 refit for the participant order and Q60's background-balanced field scorer for the rest. Compare both parent readers on the same nine and thirteen keys. Require that all nine-key controls match the earlier fold predictions, and that ordered participants always match the corresponding Q56 control. Score each menu independently.

The mixed intervention preserves an already chosen direction. Any further claim of better direction would require changing the role estimator and testing independently. See [full results](../DATAFLOW.md#q60).
