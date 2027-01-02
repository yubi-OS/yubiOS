# Q36 · Retention replay

[Study](../../papers/data/rbf-field/memory/REPORT.md) · [Math](../../papers/data/rbf-field/MATH.md#preserving-earlier-votes) · [Records](../../papers/data/rbf-field/memory)

Use Node 24 from a clean PR checkout. These commands overwrite the generated fit and decision files. No network or additional embeddings are required.

```bash
set -euo pipefail
node tools/rbf-field/allocate-tests.mjs
node tools/rbf-field/memory-tests.mjs
for split in original reverse; do
  for phase in nested train freeze; do
    node tools/rbf-field/memory-run.mjs "$phase" "$split"
  done
done
git diff --exit-code -- papers/data/rbf-field/memory
node tools/rbf-field/memory-score.mjs check
```

The nested phase refits Q33 inside four partitions of the reference families, with any singleton family retained as reference only in the inner fit. Train uses these nested weights to simulate histories and fit the conditional readers. Freeze replays only the signed fields of Q35's main schedule, checking its decisions and witnesses. To replay from the committed nested fits, omit the nested phase. Use the scorer's save mode only when regenerating post-lock outcomes.

The tracker accepts a Q33 title item and Q33 weights. Call reveal with each freshly verified signed field and decisions with the fitted Q36 weights. The training-only question getter uses Q33's directed offers. The evaluation interface takes purchases in Q35 order. No decision is fed back to the scheduler.

Each split's decision array follows the 705 global purchases. Entries contain the zero-based panel row, signed one-based field ID and a dictionary of choices. Each choice is a zero-based major-group index and a winning subset of paid fields. Negative IDs mean below the importance threshold. Field order is skills then activities. The empty subset selects the title vote.

| Choice | Eligible groups |
|---|---|
| main | Q35 winners from the empty vote through this step |
| without | Same candidates with a refit omitting history features |
| frequent | Same candidates ordered by number of Q35 wins |
| broad | All archived groups with verified witnesses discovered by Q33 |

The wider menu can be incomplete after ten purchases. The independent scorer searches the full paid history for the true group. In the fit files counts list bank size, query size, cumulative main examples and cumulative wider examples per fold. In the outcome file each case history includes the initial vote at step zero. Outcome positions refer to panel rows, while case labels use actual two-digit group codes. Transition counts include repeated changes. Wins and losses compare one final vote per title.
