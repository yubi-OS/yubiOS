# Q35 · Forecasting the next attainable group

[Study](../../papers/data/rbf-field/attainment/REPORT.md) · [Equations](../../papers/data/rbf-field/MATH.md#forecasting-attainment) · [Locked inputs and results](../../papers/data/rbf-field/attainment)

Use Node 24 and the PR checkout from the repository root. The reader uses archived vectors, Q33 weights and Q34 contrasts. There is no network dependency.

## Ask for one field

```bash
work=$(mktemp -d)
node tools/rbf-field/adaptive-run.mjs example "$work/example.json"
node tools/rbf-field/attain-run.mjs request original "$work/example.json"
```

Supply a JSON object with a finite 1,024-coordinate BGE-M3 CLS array named `vector` and, optionally, a `history` of pairs of field ID and Boolean. Start with an empty history. Append only the requested ID and its verified answer, true for importance at least 3, then submit again. Unknown keys, non-Boolean answers and histories that depart from the reader's chosen field order are rejected. Use the same split and vector throughout.

The result includes the group selected now, its retained answers, the next field and queue priority. The two branch lists show blocked competitors for which that answer admits a winning subset. The forecast is the estimated chance of opening the correct class. Priority additionally rewards Q33's existing objective and partial progress. A null next field marks the per-title limit. A single-title request provides advice only. A panel scheduler compares priorities across titles and enforces the shared 705 budget.

## Reproduce the study

In a clean worktree the following commands regenerate the fitted weights and all three schedules per direction before reading the outcome audit.

```bash
set -euo pipefail
node tools/rbf-field/attain-tests.mjs
for split in original reverse; do
  node tools/rbf-field/attain-run.mjs train "$split"
  node tools/rbf-field/attain-run.mjs freeze "$split"
done
git diff --exit-code -- papers/data/rbf-field/attainment
node tools/rbf-field/attain-score.mjs check
```

Use `attain-score.mjs save` to deliberately regenerate the post-lock summary. The freeze command first verifies Q33's archived 705 calls exactly. The reference fit uses histories of 0, 2, 6 and 12 greedily chosen ratings with seeded random fill when greedy has no offer. The same four family folds as Q34 exclude the query family from the training features. Native rates remain unchanged in the vote.

## Record layout

Each decision file contains `main`, `rates` and `noPair`. The second replaces the learned forecast with conditional native rates in the scheduler. The third removes the Q34 redistribution. Each array is in global purchase order.

| Position | Value |
|---|---|
| 0 | Zero-based title index within the panel |
| 1 | Signed one-based field, skills followed by activities. Negative means below threshold. |
| 2–3 | Group index after purchase and retained signed fields in purchase order |
| 4–5 | Learned and native-rate probabilities of immediate attainment before purchase |
| 6 | Expected fractional progress before purchase, prior to discount |
| 7–8 | Competitor indices with prospective winning subsets for false and true |

Group indices are zero based in [anchor order](../../papers/data/rbf-field/allocation/anchors.json). Forecasts are stored to eight decimals. Decisions use full precision. The score file stores each first opening as title index, one-based global check, local check, signed answer and one verified winning subset. The subset need not be shortest. The lost and never arrays separate subsequent reversals from unselected recoveries. The matched random ceilings and family intervals are conditional diagnostics. They never enter the acquisition policy.
