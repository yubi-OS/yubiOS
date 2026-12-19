# Q36b · Direct switch prediction

[Study](../../papers/data/rbf-field/reliability/REPORT.md) · [Equations](../../papers/data/rbf-field/MATH.md#switch-reliability) · [Files](../../papers/data/rbf-field/reliability)

Use Node 24 in a clean PR checkout. The following commands overwrite generated fits and decisions. They use Q36's nested Q33 weights and the archived Q35 purchases. No new embeddings are required.

```bash
set -euo pipefail
node tools/rbf-field/rely-tests.mjs
for split in original reverse; do
  node tools/rbf-field/rely-run.mjs train "$split"
  node tools/rbf-field/rely-run.mjs freeze "$split"
done
git diff --exit-code -- papers/data/rbf-field/reliability
node tools/rbf-field/rely-score.mjs check
```

Use the scorer's save mode only to regenerate the outcome file after the decision lock. The training module uses reference labels, the proposal replay verifies Q35 without joining evaluation labels, and the scorer checks paid paths and attaches outcomes.

The fit files include the feature order, fold counts, weighted means, scales and three coefficient vectors with intercepts. The four models are evidence, context, combined and simple. The event outcome order is challenger correct, incumbent correct, neither. A title with multiple reference switches contributes unit weight in total. Weighted feature scales have a 0.1 floor. The multinomial ridge penalty is 2, including intercepts. Fits are rounded to nine decimals before replay.

Each of 705 records per split contains the zero-based panel row, signed one-based field, fixed comparisons and sequential decisions. The field sequence uses skills before activities. Negative means below threshold. Fixed comparisons are empty on unchanged Q35 votes. Otherwise each reader records the three probabilities and its binary decision. Sequential entries hold the retained group index, its signed supporting subset and the comparison probabilities or null when no change is proposed. Acceptance uses full precision before rounding the display. Group indices follow the [Q33 anchors](../../papers/data/rbf-field/allocation/anchors.json).

In the outcome file wins and losses are final row IDs relative to Q35. Case arrays include the title vote at step zero and then one two-digit group code per purchase on that title. The fixed AUC uses the rounded challenger minus incumbent probabilities, with half credit for ties. Family resampling keeps all changes from a title together. It does not retrain the gate.
