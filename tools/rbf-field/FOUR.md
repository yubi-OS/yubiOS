# Q37 · Offline release-delta replay

[Study](../../papers/data/rbf-field/quaternary/REPORT.md) · [Math](../../papers/data/rbf-field/MATH.md#quaternary-ratings) · [Workbook provenance](../../papers/data/rbf-field/quaternary/SOURCES.md)

Use Node 24 in a clean PR checkout. The following commands regenerate the weights and decisions before testing the label join and post-score sensitivity check. No new inference or downloads are needed. The optional source rebuild uses Python 3, openpyxl and the five pinned workbooks in source order.

```bash
set -euo pipefail
node tools/rbf-field/four-tests.mjs
for split in original reverse; do
  node tools/rbf-field/four-run.mjs train "$split"
  node tools/rbf-field/four-run.mjs freeze "$split"
done
git diff --exit-code -- papers/data/rbf-field/quaternary
node tools/rbf-field/four-score.mjs check
node tools/rbf-field/four-shuffle.mjs check
```

Only use save mode on the last two commands to regenerate post-lock outputs. The main lock preceded evaluation. The shuffle analysis was added after the primary comparison.

## Reading the records

The eligible array indexes Q26's held-out rows within each direction. Order entries are local eligible-panel indices and signed field IDs. The IDs are one-based, first skills then activities. A positive ID means Importance at least 3. Each history entry adds Level at least 4 as 0 or 1, with −1 for unavailable and −2 for unpaid. Strict uses the first 353 Importance answers with 352 Level requests. Paired uses all 705. Full uses 76 pairs per title. Each decision is a free first choice, the selected group and a retained signed subset. Group IDs use the zero-based [anchor order](../../papers/data/rbf-field/allocation/anchors.json).

The four reference-family folds rebuild Q33 features, support tables, class coupling and kernel coefficients. Training histories of length 0, 1, 3, 7, 15, 22 and 76 use greedy Importance questions and seeded random fill. The original and reverse fits have 3,094 and 3,010 prefix examples. The refit uses the 13 Q33 features. Append four normalized support counts, two spectral alignments and a centered kernel score. The binary control substitutes two-symbol features. For the two ablations that remove only cells or degrees the other block is retained. Multiply spectral and kernel features by ten before the same ridge softmax fit.

The comparator is Q35's acquisition and decision code with archived training weights on the updated panel. Each variant shares the discovered menu and applies a different ranking. For full profiles the Q33 large-history shortcut can limit this menu. All outcome IDs in wins and losses are local eligible-panel positions. Shuffle trials are triples of changed Level bits, changed decisions and final correct votes.
