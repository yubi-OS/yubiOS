# Q38 · Replay the rating geometry comparison

[Study](../../papers/data/rbf-field/alphabet/REPORT.md) · [Math](../../papers/data/rbf-field/MATH.md#rating-geometry) · [Inputs](../../papers/data/rbf-field/quaternary/SOURCES.md)

Use Node 24 in a clean checkout of PR 342. The train and freeze commands regenerate the versioned fits, rules and predictions. No network access or credentials are needed.

```bash
set -euo pipefail
node tools/rbf-field/alphabet-tests.mjs
for split in original reverse; do
  node tools/rbf-field/alphabet-run.mjs train "$split"
  node tools/rbf-field/alphabet-run.mjs freeze "$split"
done
git diff --exit-code -- papers/data/rbf-field/alphabet
node tools/rbf-field/alphabet-sensitivity.mjs check
node tools/rbf-field/alphabet-score.mjs check
```

The final check must exit successfully and print `Q38 primary criterion false`. This is the measured outcome. The two check commands also accept `save` to rewrite their own JSON. Review the diff before accepting any regenerated result.

## Trace one decision

1. In [the data directory](../../papers/data/rbf-field/alphabet/), choose original or reverse and strict, paired or full. The zero-based row in predictions indexes the same split's Q37 eligible array. Its value indexes the held-side ids returned by dataset. That id indexes the occupations table.
2. Each prediction contains the unrestricted class index, verified class index, signed one-based witness field IDs and all 22 logits relative to the maximum in millionths. Class indices use model.classes. Order is computed before rounding. For reverse paired row 78 the adaptive first choice is index 6 (SOC 23), while the verified choice is index 1 (SOC 13).
3. Check the signed witness against Q37 history. The score script independently reconstructs both budget ledgers, tests vote equality and runs exact feasibility on paid histories. In results, blockedRows records lost correct first choices. missedFeasible lists the subset where a winning paid witness existed. Full-profile feasibility is null.
4. Each comparison records zero-based wins and losses for the first method relative to the second, plus a paired family interval in percentage points. vsFixed subtracts fixed. adaptiveMinusArm subtracts the named reader. strictVs705IM compares the strict adaptive reader to 705 Importance readings.

## Boundaries

[Training](alphabet-fit.mjs) fits every reference transformation anew in four family folds. It uses 3,094 and 3,010 examples from seven prefixes per reference. [Freeze](alphabet-run.mjs) checks fixture hashes, replays Q35 menus and reads raw ratings only at the disclosed fields. Missing Level is −1 and unpaid Level is −2. The reverse strict last field and the original strict last field reveal only Importance. [Sensitivity](alphabet-sensitivity.mjs) rechecks each published partition and recomputes standardized reference scores without fitting alternative readers. [Scoring](alphabet-score.mjs) joins the evaluation labels after the prediction lock.
