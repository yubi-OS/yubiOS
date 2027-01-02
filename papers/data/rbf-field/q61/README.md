# Q61 · Event boundaries and assertion scope

[DATAFLOW](../DATAFLOW.md#q61) · [MATH](../MATH.md#q61) · [Primary plan](PLAN.md) · [Modifier follow-up](modifier/PLAN.md)

**The primary detector failed its comparison.** On 512 dual reports the separator recovered both complete facts in 388 cases, the learned reader in 372 and the annotated-boundary control in 496. One internal word accounted for the discrepancy in coverage. After retraining the boundary head with other adverbs, the follow-up recovered 120/128 versus 85/128 on a new, targeted panel. This result applies to explicit assertions with familiar vocabulary. Both detectors make unsupported proposals when the source describes an unconfirmed action.

## Run from the repository root

Use Python 3.12, NumPy 2.3.5 and PyTorch 2.10.0 CPU. No encoder access is needed for replay.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q61_replay.py
python -B -m pytest -q tools/rbf-field/test_q61*.py
```

The [public replay](../../../../tools/rbf-field/q61_replay.py) regenerates both panels and source fits, verifies their manifests, scores locked candidate choices and repeats the paired tests. It checks the scope panels and the return path from stored indices. It does not reconstruct embeddings from hashes.

The private archive `ssm-q61-inputs.zip` has SHA-256 `e097f6b91bfc4455b6b594cd547fa721c4a99aad0445390263fdcfb8529b0101`. Extract it outside the checkout. The archive includes the prior source arrays needed to refit the two-slot control, the original checkpoints, the new numerical batches and a small working CLI example.

```sh
raw=/absolute/path/to/unpacked
(cd "$raw" && sha256sum -c SHA256SUMS)
python -B tools/rbf-field/q61_replay.py --private "$raw"
python -B tools/rbf-field/ssm.py events "$raw/report.txt" --weights "$raw/weights" --cache "$raw/example.json"
```

The numerical replay refits the slot map, reproduces source packets and caption lists, repeats all choices, checks geometry and runs both source variants through the [event decoder](../../../../tools/rbf-field/q61_events.py). The short example cache only contains reads for the supplied primary example. A new report requires its own cache or explicit `--cloudflare` in place of `--cache`. Live requests send wrapped slices and candidate captions. They can yield different numerical bytes.

**Reading an answer.** Each event carries a half-open character interval into the original text, the literal slice, options and the selected index and frame. A non-event route retains the interval with no choice. An empty list does not prove that no event occurred. The CLI accepts up to 4,096 characters and proposes at most two events. `events --modifiers` selects the second boundary fit. Both keep Q56 for selection. The flags do not alter `decode`, `judge` or the source ledger. All proposals have `verified` set to false.

## Audit trail

| Stage | Evidence | PR checkpoint |
|---|---|---|
| Protocol, training and positional labels | [Reports](panel.json) · [Offsets](cuts.json) · [Audit](audit.json) | `045314b3` |
| Primary lists before feedback | [Lists](menu.json) · [Receipts](lists.json) | `253000e5` |
| Assertion challenge and additional filters | [Challenge](challenge.json) · [Counts](challenge-results.json) · [Fit](scope-fit.json) | `c3b220b9` |
| Primary choices before scoring | [Indices](selected.json) · [Receipt](choices.json) · [Receiver lists](return.json) | `449ca951` |
| Primary outcomes and follow-up freeze | [Primary](results.json) · [Runtime](runtime.json) · [New reports](modifier/panel.json) · [Audit](modifier/audit.json) · [Cuts](modifier/cuts.json) | `9c4b621d` |
| Receiver and new lists | [Readback](received.json) · [Stability](transport.json) · [Options](modifier/menu.json) · [Receipts](modifier/lists.json) | `0a74e8a8` |
| Follow-up choices before scoring | [Indices](modifier/selected.json) · [Receipt](modifier/choices.json) | `383139f6` |

A menu key is the SHA-256 digest of the exact UTF-8 text, including the [carrier](../../../../tools/rbf-field/q61_sources.py) for a source slice. Append `/0` or `/1` to a full report key for the two predicted vectors. Indices are zero-based. Identical inputs share a numerical read while distinct mentions retain separate positions. Gold fields enter scoring only. The annotated control uses true boundaries. The primary `learned` arm uses the frozen detector. In [follow-up results](modifier/results.json) `learned` identifies the augmented detector and `original` identifies the unchanged primary fit.

[Order geometry](geometry.json) and [paired bias](bias.json) compare the predicted differences against standalone vectors after inference. The [supplemental scope evaluation](scope.json) uses [56 fresh reports](../../../../tools/rbf-field/q61_holdout.json) after the first challenge. The [boundary regression check](modifier/diagnostic.json) counts unmatched predicted intervals, including wrong cuts with the same number of outputs. These diagnostics do not replace primary outcomes.

[Targeted verification](checks.json) · [Full equation catalogue checks](equations.json)
