# Q33 · Run the directed reader

Run from the PR root with Node 20 or later. Use the archived Cloudflare BGE-M3 CLS vectors. No API token, network access or live service is needed. This is a study of occupational groups and rating profiles, not an assessment of workers.

## Request a question

```sh
node tools/rbf-field/adaptive-run.mjs example nannies.json
node tools/rbf-field/allocate-run.mjs request original nannies.json
```

Supply a JSON object containing a finite nonzero 1,024-element `vector` and optional ordered `history` of [field ID, Boolean] pairs. The example initially reports group 29 and asks about Analyzing Data or Information. Add `"history": [["4.A.2.a.4", true]]` only for a verified rating of at least 3. A rating below 3 gives false. Leave an unknown rating unanswered. Never supply an evaluation label, a proposed answer to a different field or the rest of a profile.

Keep the title vector fixed. A local request follows the augmented policy for one observation, up to 22 fields. The shared queue determines which title gets the next check in the panel study. The caller may stop earlier. Use `reverse` for the other reference bank. The advisory response includes the group, the paid count, fields sufficient to reproduce the current vote, the next field, estimated immediate gain and total priority. Priority can include partial progress toward a different group. Neither gain nor priority is a calibrated probability of repair. All questions still count toward cost. No HTTP route or deployment was added.

## Test and reproduce

```sh
node tools/rbf-field/allocate-tests.mjs
node tools/rbf-field/allocate-run.mjs check original
node tools/rbf-field/allocate-run.mjs check reverse
node tools/rbf-field/allocate-score.mjs check
```

The runner uses Q32's verified panel and four family folds on the training side. It verifies that masking the held-out ratings leaves the model and title priors unchanged. It reads the 66 additional description vectors in [allocation](../../papers/data/rbf-field/allocation/), fits both rankers and replays all locked decisions. `freeze original NEW.json` and `freeze reverse NEW.json` write separate archives. `allocate-score.mjs score NEW.json` always reads the committed decisions. Both commands require unused output paths. The [shared feasibility check](paid-audit.mjs) is only imported by scoring programs.

## Inspect the archive

- [anchors.json](../../papers/data/rbf-field/allocation/anchors.json) lists the major group code followed by three authored texts. The files `view1.json`, `view2.json`, `view3.json` correspond to those text columns in order. Each stores 22 base64 little-endian float32 CLS vectors in row order from one Cloudflare Workers AI call per column using `@cf/baai/bge-m3`. Only those texts went to the embedding service in this experiment.
- [original.json](../../papers/data/rbf-field/allocation/original.json) and [reverse.json](../../papers/data/rbf-field/allocation/reverse.json) include the shared feature order and fitted coefficients. The plain fit omits the last three features. The first 705 events of `main` are the primary run. The full 3,000 events give the spending sensitivity. Each event records evaluation index, signed one-based field, selected class index, retained signed fields, partial credit flag and zero-immediate flag. The last two flags are absent on `rerank`, which reuses Q32 purchases. Use the 35 skills before the 41 activities, positive for yes. Evaluation indices and class indices are zero-based, as in Q30.
- `full` and `fullPlain` independently buy all 76 fields for every title. Rows store selected class, witness, class under the all-field vote and unconstrained learned leader. Only the first class counts for the reader. All other arms retain the 22-check cap.
- [results.json](../../papers/data/rbf-field/allocation/results.json) stores scores, family intervals, audit witnesses and examples. In comparisons, wins and losses refer to Q33 main against the named alternative. Audit examples list initial errors recovered by Q33 but missed by Q32, with index, full paid history and retained vote. Reverse has no previously solved full-menu ceiling. [Data terms](../../papers/data/rbf-field/reachability/LICENSE.md)
