# Q32 · Inspect a paid evidence history

Use Node 20 or later at the repository root. No network, Python or credentials are needed for this replay. The research fixture contains public O*NET occupational descriptions and ratings. The experiment classifies titles, never individual workers. [Study](../../papers/data/rbf-field/retention/REPORT.md) · [Data terms](../../papers/data/rbf-field/reachability/LICENSE.md)

## Request one field

```sh
node tools/rbf-field/adaptive-run.mjs example nannies.json
node tools/rbf-field/retain-run.mjs request original nannies.json
```

The example starts in group 29 and asks for Writing. The JSON takes a finite, nonzero 1,024-value BGE-M3 CLS `vector` and optional `history` of ordered [field ID, Boolean] pairs. Use `["2.A.1.c", true]` as the first entry only if Writing has a verified rating of at least 3. Unknown is never false. Keep the vector fixed. Supply only the exact next field, then run again. The partner is hypothetical and may change. No class or unrevealed answer belongs in the request. Use `reverse` to switch reference banks.

`group` wins the frozen Q29 vote on `retained`. Every field in `history` counts toward `paid`, including those omitted from the vote. The reader can put a field back later. The local request returns a proposal until the 22-field cap. The caller controls its budget. In the batch study, a common queue decides when a title gets another answer. Gain is a planning estimate. Zero-gain moves can still be proposed to use a fixed budget. This reader is advisory and adds no HTTP endpoint.

## Verify the commits offline

```sh
node tools/rbf-field/retain-tests.mjs
node tools/rbf-field/retain-run.mjs check original
node tools/rbf-field/retain-run.mjs check reverse
node tools/rbf-field/retain-score.mjs check
node tools/rbf-field/retain-gap.mjs check
```

The runner verifies Q30 inputs and reproduces Q29 greedy before cross-testing the two selectors. Refits are CPU intensive. To write a separate trace, use `retain-run.mjs freeze original NEW.json`. The two evaluation scripts accept `score NEW.json` and always read the committed inputs. Outputs require unused paths. The gap audit verifies positive solutions from the [prior optimization](../../papers/data/rbf-field/reachability/PAIRED.md), relying on that earlier integer program for infeasibility and minimum costs.

## Trace format

In [original.json](../../papers/data/rbf-field/retention/original.json) and [reverse.json](../../papers/data/rbf-field/retention/reverse.json), each ordered event holds the following entries.

| Index | Contents |
|---|---|
| 0 | Evaluation index, zero-based within direction |
| 1 | Signed one-based field number, positive for yes |
| 2 | One-based possible partner or zero |
| 3–4 | Selected class index and signed retained fields |
| 5–7 | Votes using all fields, best prefix and title-only ranking |

The field order is 35 skills then 41 activities. Class indices use the sorted 22 major groups. An untouched title keeps its native prior winner. `main` and `single` spend 705. `cross` applies the new selector to Q29 purchases. `extended` is a separate 3,000-step trace. The last available check cannot initiate a pair, so the main run has its own end step. The sensitivity readings at 200, 400 and 1,400 are intermediate snapshots. Each shuffled string concatenates two-digit final group codes. Refits reproduce the permutations from the seed.

[Results](../../papers/data/rbf-field/retention/results.json) store family intervals for main minus each comparator, paid-subset witnesses and interventions. Each retained example contains evaluation index, target, native, greedy, all-paid and selected class indices, paid history and selected fields. [Gap](../../papers/data/rbf-field/retention/gap.json) records missed targets by index, number paid and whether the actual decision menu offered the target. The scoring code alone uses target labels to judge candidates.
