# Q31 local switch review

Run `node tools/rbf-field/switch-run.mjs request original ITEM.json` from the repository root. The alternate reference direction is `reverse`. Supply the same 1,024-value CLS vector and ordered `[fieldId, boolean]` history as Q30. A true bit means a verified rating of at least 3. The Q30 proposal in `current` controls the next question and stopping. The separate `accepted` class records the Q31 decision after the last answer. `decision` is `initial`, `agree`, `switch` or `hold`. On conflict, `weight` interpolates the two classes using their previous and proposed margins. Otherwise it is null. A hold can be reconsidered after the next verified bit. The weight is conditional on one of the two classes being correct. Keep this local diagnostic advisory. No new HTTP endpoint, inference call or binding is required. [Study and replay](../../papers/data/rbf-field/switch/REPORT.md)

## Try it from the repository root with Node 20 or later

```sh
node tools/rbf-field/adaptive-run.mjs example nannies.json
node tools/rbf-field/switch-run.mjs request original nannies.json
```

The archived example asks about Writing first. Put `"history": [["2.A.1.c", true]]` alongside the vector only if the answer is verified yes. Use false for verified no. Keep the title vector fixed and append answers in order until the requested question is null. Omit any outcome, future field or class label. See the [Q30 reader](FUSION.md) for how the verified fields are defined.

## Refit and verify

```sh
node tools/rbf-field/switch-tests.mjs
node tools/rbf-field/switch-run.mjs check original
node tools/rbf-field/switch-run.mjs check reverse
node tools/rbf-field/switch-score.mjs check
```

The runner checks input hashes via Q30, reconstructs the four reference folds, refits both title priors and the logistic models, and independently verifies the Q30 traces. It checks the frozen Q31 decisions before the scorer reads evaluation labels. All replays work offline. To produce separate files use `switch-run.mjs freeze original NEW.json` or `switch-score.mjs score RESULTS.json`. Both require unused output paths. The scorer always reads the committed split archives.

## Trace format

The [original](../../papers/data/rbf-field/switch/original.json) and [reverse](../../papers/data/rbf-field/switch/reverse.json) files include the scale, feature names, coefficient vectors (intercept first), reference fold counts, centering and scale parameters. We store floating point values to nine decimal places. For each of `priced` and `pool` use the corresponding Q30 sphere paths for the ordered signed answers and initial votes.

- `events` holds the zero-based evaluation index, one-based step, previous and next raw class indices and conditional scores in order margin, full, noD, noA, noS, lens.
- `leaders[i][step-1]` holds one letter per arm in the listed order. Subtract 65 from the character code to index the Q30 classes. An empty path retains the initial vote.
- `actions[i]` lists every sequential full-model conflict as step, conditional weight and accept bit. A skipped step means agreement. The raw and accepted leaders can differ following a hold.
- The original refresh check records each title's first class, then triples of field index, proposed class and accepted class. Indices here are zero-based. See [data terms](../../papers/data/rbf-field/reachability/LICENSE.md).
