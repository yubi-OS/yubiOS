# Q29 · Ask one question at a time

[Findings](../../papers/data/rbf-field/adaptive/REPORT.md) · [Derivation](../../papers/data/rbf-field/MATH.md#adaptive-stopping) · [Plan](../../papers/data/rbf-field/adaptive/PLAN.md) · [Source and terms](../../papers/data/rbf-field/reachability/LICENSE.md)

This offline reader estimates an O*NET major occupation group from a Cloudflare BGE-M3 title vector and verified occupational ratings. It is for taxonomy research. Do not use it for employment decisions about individuals.

The RBF replay workflow publishes **Q29-adaptive-stopping** after the isolated check passes. Extract the archive and open **review.html** locally to inspect all 872 trajectories across the two splits. The kit includes the archived Nannies input. Earlier experiments linked from the mathematics and data flow are in the full repository.

## Compare the same starting point

Run from the repository or extracted package with Node 20 or newer. No package install, API credentials or network calls are needed.

```sh
test -f nannies.json || node tools/rbf-field/adaptive-run.mjs example nannies.json
node tools/rbf-field/adaptive-run.mjs request nannies.json greedy
node tools/rbf-field/adaptive-run.mjs request nannies.json two
node tools/rbf-field/adaptive-run.mjs request nannies.json long
```

The example command writes a new file. For a new occupation supply `{"vector":[...]}` with 1,024 finite Cloudflare BGE-M3 CLS coordinates, nonzero norm. No answer bits or labels are required. Choose one rule and use it throughout the session. The CLI defaults to `greedy` as a practical choice after this replay. This default is distinct from the prespecified long-search challenger.

1. Read `current` and `question`. A null question means stop. Otherwise use the first element of the question as the O*NET field ID.
2. Verify the occupation's importance rating. True means at least 3.0, false means below 3.0. Pause on unknown. A missing answer must never be coded as false.
3. Append `[fieldID,boolean]` to the input's `history` array and run the same command. Keep the vector unchanged. The reader reconstructs all choices and rejects unsolicited, repeated or out-of-order answers.
4. Stop when the reader stops or when evidence is unavailable. Each question costs .005 units of correct classification in this experiment. The hard cap is 22.

`immediate` measures model gain in expected correctness from the proposed first question alone before charging. `net` measures improvement over stopping after pricing the candidate plan. `contingent` lists possible second questions in false, true order. `candidate` describes a hypothetical continuation that favors one competitor. Never copy these hypothetical bits into history. The policy replans after each verified answer. A positive model gain can still produce an incorrect change.

## Replay and verify

```sh
node tools/rbf-field/adaptive-run.mjs check
node tools/rbf-field/adaptive-run.mjs replay replay29
```

The check validates both primary traces, the grouped reversal, labels and rating joins, Q28 witnesses, a fresh Cloudflare repeat, masked-answer invariance, small exhaustive examples and the saved statistics. Replay also exports every secondary path and results. Original and reverse refer to the two sides of the same 872-title corpus. The response simulator reveals one field at a time.

Each trace contains paths in evaluation-row order. The magnitude of the signed field index is one-based across the 35 skills followed by 41 activities. Positive indicates true. The second entry gives the plan type. The third is 0 for no immediate gain, 1 for a positive gain at or below price and 2 for gain above price. Null marks the forced second field of the fixed baseline. Pool order uses zero-based row indices. The primary files were locked before the evaluation join. All other comparisons are secondary.

For the original split, the long policy on Nannies reaches the correct class at check 2, later leaves it, returns, then finishes incorrectly at check 21. The two-step policy finishes correctly after 8 checks. This example shows why a historical hit cannot be counted as a successful final decision.
