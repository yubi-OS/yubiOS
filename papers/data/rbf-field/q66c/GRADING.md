# Which Q66 errors came from the grader?

[Recount and document IDs](grading.json) · [Audit code](../../../../tools/rbf-field/q66_grading_audit.py) · [Adversarial tests](../../../../tools/rbf-field/test_q66_grading_audit.py) · [Clock decisions](../q66b/clock-holdout-results.json) · [Prose annotation limits](../q66b/adjudication.md)

**All 24 assertions on the 48 broad clock reports had the correct bindings under a narrow item-inflection rule.** The original seven-field comparison matched zero because the labels used singular heads. The other 16 targets received no assertion. Both frozen readers had this pattern. The same rule added zero matches on the separate receipt challenge and historical correspondence.

## Scoring contract

Treat each document as a multiset of asserted events. Strict comparison requires equality of actor, recipient, verb, count, item, polarity and day. The secondary comparison changes just the item key on both sides for integer counts greater than one. It maps `books`, `boxes`, `cards`, `crates`, `files`, `maps`, `packages`, `parcels` and `tickets` to their singular heads. It never strips an arbitrary suffix, expands a participant alias, converts a missing day to an unknown day or transfers a quantity between events.

Each event can match once in its own document. A repeated proposal beyond the target multiplicity remains an extra. Day-only errors count additional possible matches under a separate six-field projection. Neither seven-field score credits those matches. An empty document contributes no recovered fact, and this audit does not change how the original trials score deferral or conflict.

The controlled list is a retrospective check of the [existing secondary analysis](../../../../tools/rbf-field/q66b_clock_holdout.py). [BenchIE](https://aclanthology.org/2022.acl-long.307/) motivates grouping expressions for the same fact. This check covers nine inflections only. For a future independent panel, freeze permissible equivalents before scoring, preserve literal labels and have human annotators adjudicate disputed readings.

## Results

All counts are facts except the document column. Extras and misses use the secondary score. A wrong day can generate both a missed target and an extra assertion.

| Panel and reader | Documents | Targets | Outputs | Strict | Normalized | Misses | Extras | Day only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Broad clock, each of two readers | 48 | 40 | 24 | 0 | 24 | 16 | 0 | 0 |
| Receipt stress, registered | 24 | 33 | 23 | 7 | 7 | 26 | 16 | 11 |
| Receipt stress, diagnostic | 24 | 33 | 19 | 18 | 18 | 15 | 1 | 0 |
| Lincoln and Austen, original | 36 | 36 | 2 | 1 | 1 | 35 | 1 | 1 |
| Lincoln and Austen, revision | 36 | 36 | 9 | 9 | 9 | 27 | 0 | 0 |
| Additional letters, original | 16 | 28 | 6 | 2 | 2 | 26 | 4 | 3 |
| Additional letters, revision | 16 | 28 | 8 | 4 | 4 | 24 | 4 | 3 |
| Presidential and Clemens, Q66b | 40 | 33 | 1 | 0 | 0 | 33 | 1 | 1 |
| Presidential and Clemens, Q66c | 40 | 33 | 1 | 0 | 0 | 33 | 1 | 1 |

On the broad clock panel, the 24 recovered labels belong to 12 paired scenarios. Eight reports had no asserted targets. A correct item lemma cannot rescue a dropped second object or a wrong calendar day. On the receipt challenge, the separate clock intervention improved the match count by 11 and eliminated four assertions on empty reports. Fifteen targets remained unmatched even without time.

On the last two rows, only `pg3199-39` received an assertion. The predicted receipt used the header day of September 28, 1860. The annotation reads “yesterday” as September 27. Thirty targets were in documents with no output and two more had no six-field match in the emitting document. The remaining bottleneck is finding and binding events in prose.

## Replay

Run from the repository root using the [research dependencies](../../../../.github/lean/requirements-research.txt).

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q66_grading_audit.py
python -B -m pytest -q tools/rbf-field/test_q66_grading_audit.py
```

The audit uses archived clock assertions, [Q66 follow-up frames](../q66/followup-picks.json) and [Q66b delivered frames](../q66b/prose-results.json). The [Q66c trial](trial/source-results.json) saves correspondence aggregates only. The audit reruns that source reader with the published metadata, compares the full original aggregate and separately recounts the returned facts. The input digests and document differences travel with the result. No new human judgments, embeddings or training entered this recount. All original decisions and acceptance criteria stand.
