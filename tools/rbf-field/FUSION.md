# Q30 · Review an occupation one answer at a time

[Study](../../papers/data/rbf-field/fusion/REPORT.md) · [Equations](../../papers/data/rbf-field/MATH.md#conditional-fusion) · [Source and terms](../../papers/data/rbf-field/reachability/LICENSE.md)

Use Node 20+ from the repository root or the extracted **Q30-fusion** workflow archive. Open the archive's `review.html` for the two recorded splits, six policies, two budgets and title search. The trace displays the recorded class for evaluation. The reader takes a vector and ordered verified ratings only. This experiment concerns occupations, never employment decisions about individuals.

## Reader

```sh
test -f nannies.json || node tools/rbf-field/adaptive-run.mjs example nannies.json
node tools/rbf-field/fusion-run.mjs request nannies.json sphere
```

Supply one nonzero finite 1,024-coordinate Cloudflare BGE-M3 CLS title vector in `vector`. Leave `history` absent or empty to start. The archived Nannies example starts in group 29 and asks Writing (`2.A.1.c`). For a real response, append a pair of field ID and Boolean to `history`, then run the same command with the unchanged vector and mode. An O*NET importance rating at least 3 gives true. Below 3 gives false. Pause on unknown. The reader rejects unsolicited or out-of-order answers.

- `stop` returns the current group and a null question. The cap is 22 verified answers.
- `one` asks one field. `combination` starts or continues a plan of at most three checks. `continuing` marks a question from the chosen branch. `ifNoThenYes` gives the next field on each branch. Null there ends that plan and reopens the full menu. Only a null **question** ends the session.
- `maxSingleGain` is the best unpriced gain at a new decision. `net` and `expectedChecks` describe the selected plan through its leaf. Neither predicts the total cost of subsequent replanning.
- `sphere` is the experimental default here. `mean`, `paired` and `profile` use the same search. `sphereOne` disables combinations. `greedy` reproduces Q29 one-step, the recommended baseline. The CLI uses price .005. The zero-price shared queue is a separate batch experiment.

## Offline verification

```sh
node tools/rbf-field/fusion-tests.mjs
node tools/rbf-field/fusion-run.mjs check original
node tools/rbf-field/fusion-run.mjs check reverse
node tools/rbf-field/fusion-score.mjs check
node tools/rbf-field/fusion-diagnostic.mjs check
node tools/rbf-field/fusion-view.mjs new-review.html
```

To regenerate a split independently use `node tools/rbf-field/fusion-run.mjs freeze original new-original.json` with a fresh destination. The scoring command without `check` prints the summary of the committed traces. Neither command calls a service.

Each trace records the title-only baseline, sorted major groups and the priced and pooled decisions. A step is [signed field, depth, winner index]. Field magnitudes are one-based across 35 skills then 41 activities, positive for yes. Positive depth starts a plan. Negative depth continues it with that many levels left at most. Winner indices and queue row IDs are zero-based. The `zero` list records initial states where all immediate gains were at most 1e-12. The interactive view displays final paths at the actual pool cutoff. It never replans on a revealed label.

The portable archive contains the Q30 inputs and replay. Historical links and other studies are available in the full repository.
