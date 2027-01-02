# Q34 · Offline comparison replay

Use Node 24 from the repository root. All inputs are already in the PR. The [study](../../papers/data/rbf-field/contrast/REPORT.md) records the comparison with [Q33](ALLOCATE.md). The reader reuses the archived Cloudflare vectors and the corresponding Q33 purchases and frozen weights. It cannot request another field.

```bash
set -euo pipefail
node tools/rbf-field/contrast-tests.mjs
for split in original reverse; do
  node tools/rbf-field/contrast-run.mjs train "$split"
  node tools/rbf-field/contrast-run.mjs freeze "$split"
done
git diff --exit-code -- papers/data/rbf-field/contrast
node tools/rbf-field/contrast-score.mjs check
node tools/rbf-field/contrast-run.mjs inspect original full 22
node tools/rbf-field/contrast-run.mjs inspect original paid 196
```

Train and freeze overwrite the corresponding generated JSON in the checkout. Use a clean worktree. To recreate the outcome join after the lock, replace `check` with `save`. No scoring module is imported by training or prediction. The panel loader uses codes to construct the reference side and evaluation split. The comparator receives the title vector, prior and signed history. It never receives a held-out occupational code.

## Records

Each split has a fitted weight file with named columns and a decision file with the catalog and two arrays, paid and full. Index rows from zero within the panel. Major-group indices are zero based in [anchor order](../../papers/data/rbf-field/allocation/anchors.json). Each child code is the first four digits of a reference occupation. Field IDs start at one in the concatenated [skills](../../papers/data/rbf-field/transitions/skills.json) and [activities](../../papers/data/rbf-field/repair/occupations.json) tables. Negative IDs mean below threshold. Catalog entries carry parent and child counts, high, optional and low attributes, six signed log-odds contrasts against the other groups and nearest title-centroid rivals.

| Row index | Meaning |
|---|---|
| 0 | Q33's five leading groups before enforcing a vote |
| 1 | Q33's final group, also the fallback |
| 2 | Three witness arrays in Q33 rank order. An empty array selects the original title vote. Null means search found no witness. |
| 3 | Proposed group indices for blend, pair alone, no extra profile and no new angular or spectral terms |
| 4 | Centered blended scores in Q33 rank order |
| 5 | Single deletions, single reversals, pair deletions, pair reversals, pair-only reversals and largest absolute interaction |
| 6–7 | Strongest supporting and opposing signed field and effect on the first versus second margin, or null |
| 8 | Largest absolute joint effect with both signed fields and interaction, or null |
| 9 | One if the blended margin for Q33 first versus second is nonnegative, zero otherwise |

A proposed group with a null witness returns index 1 of the row. Decisions use unrounded margins. The saved displays round to seven decimals. Inspect recomputes the named effects for any row, holding the trio and purchases fixed. Positive effects favor Q33's first group. The interaction is the full margin minus the two singly withheld margins plus the doubly withheld margin. The score file lists changed row IDs and family bootstrap intervals in percentage points. The additional availability breakdown is a post-score diagnostic.
