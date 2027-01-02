# OMN-250 · Fitted without historical exposure

[Plan and input commitments](https://github.com/yubi-OS/yubiOS/commit/1de0168312318834391eba55e8de58f1de331414) · [Model before scoring](https://github.com/yubi-OS/yubiOS/commit/39464d74c049a563e5cba0f3ee89f43ca28cabe2) · [Predictions before label release](https://github.com/yubi-OS/yubiOS/commit/5257b31f3384fed27e301a643e832f14107dc6f5) · [Input release and results](https://github.com/yubi-OS/yubiOS/commit/f27709238b822b1cd294cdc4eeba69d4adce4723)

**The new fit passed the declared separation checks. Its reader delivered 13 of 18 exact facts.** All five errors were sender–recipient reversals on receipt clauses. The reader had access to a source string, used structural vectors for scoring and copied the names, item and predicate from that string. Q65e remains the default. This experiment qualifies a training pipeline for controlled use. It supplies no human confirmation, new default or claim of arbitrary prose recovery from a bare vector.

## What entered the model?

The [registered split](lock.json) commits to the [source assignments](manifest.json), [source links](sources.json), [machine answers](gold.json) and their order before fitting. Each split forms one conservative dependence group. All ten pairs of partitions have empty intersections for registered contributors, identities, unordered pairs, predicate lemmas, construction families, edit families, component IDs, normalized texts and record IDs. Counterfactual variants stay together. The [original checker](../PARTITIONS.md) also controls transitive development inputs. The [previous study](../partition/README.md) remains a historical exposure audit.

| Partition | Rows | Source | Allowed use |
|---|---:|---|---|
| Training | 320 | One controlled generator, eight dyads, five patterns, both signs and orders, two quantities | Fit all trainable components |
| Calibration | 1 | Sharpe, parenthetical with-complement | Choose one blend on a three-value grid |
| Test | 8 | Four works, double object | Score only |
| Preservation | 5 | Four works, recipient before source | Score only |
| Replication | 5 | Five works, forward prepositional | Score only |

These are disjoint **declared factors**. Function words and common item phrases can recur. In particular, the noun sword recurs across calibration and test, and letter across preservation and replication. No fitting or parameter selection was performed on the held-out reports. The challenge families were known at design time. Curators selected named, short passages on purpose and checked wording and contributor credits, including translation and revision. Author identity beyond the documented credits, including anonymous ancient sources, cannot be established from text alone. All held-out targets are affirmative and singular. Grammar and verb vary together. The effective number of independent trials is much smaller than the row count. No general negation, quantity, calibration or new-writer accuracy follows.

The [custodian runner](../../../../../tools/rbf-field/isolation_run.py) checks a constant digest of the pre-fit lock. It reconstructs training examples and 26 ordered stage permissions. Only training and calibration packets reach the [worker](../../../../../tools/rbf-field/isolation_reader.py). It runs in an empty temporary working directory with isolated Python imports, the two local codec files, NumPy and standard library code. The fit reads no historical checkpoint or remote service. Inference receives the saved arrays and text only. The process boundary permits auditing what this code actually reads. It is not an operating system sandbox.

The [receipt](receipt.json) checks code and model fingerprints, ordered development packets and the [worker's consumed IDs](fit.json). The 26 stage names record shared upstream dependencies. They do not represent 26 independently trained models. The switch, selector and returned decision depend on training and calibration. The remaining stages use training or fixed transforms of its outputs. See [the stage walk](../../DATAFLOW.md#omn-250-fit) and [equations](../../MATH.md#omn-250-fit).

## What survived?

| Partition | Offered | Selected | Returned correctly | Faithful to selection | Q65e wrong / abstained |
|---|---:|---:|---:|---:|---:|
| Test | 8/8 | 8 | 8 | 8 | 3 / 5 |
| Preservation | 5/5 | 0 | 0 | 5 | 2 / 3 |
| Replication | 5/5 | 5 | 5 | 5 | 0 / 5 |
| Total | 18/18 | 13 | 13 | 18 | 5 / 13 |

[Choices, offsets and readbacks](choices.json) · [Six-field scores](scores.json) · [Historical choices](cloud/control.json) · [Post-score signed comparisons](audit.json)

The structural reader admitted two literal participant spans, one item phrase, one amount and a predicate surface. It compared both directions, both signs and the observed amount versus one extra unit. It rendered one new clause, encoded it and selected again using only that new text. The scorer alone reduces observed predicate inflections to lemmas. Item descriptors and titles count. Every frame survived this return including the five incorrectly bound ones. The training count target always favors the observed amount, so it measures literal retention only.

For example, in the Erma report the source of the letter was Anita Appleton. The reader placed Erma in the sender slot. The correct direction was present in its eight choices. The calibrated score assigned 0.50362 mass to the first participant as sender. Its signed margin of +0.00724 won against the correct orientation. All five receipt reports share that same structural vector. They are one repeated geometric failure. On the rendered text the wrong margin increased to +0.77152.

The separate [Q65e control](../../../../../tools/rbf-field/isolation_control.py) receives only Cloudflare BGE-M3 CLS vectors. None of these 18 facts belongs to its fixed output vocabulary. It routed five reports, made five incorrect returns and abstained on 13. Support in the score file always refers to that historical alphabet. Different inputs and inventories preclude a matched reader comparison. No encoder pretraining or inherited weights entered the isolated fit.

## What caused the sign loss?

The blend selected occupancy alone for orientation and polarity. The stored ridge direction agreed with all 18 targets, including the five occupancy errors. A later [diagnostic](../../../../../tools/rbf-field/isolation_audit.py) embedded each selected caption and its participant reversal directly with Cloudflare. The target direction was closer to the query in 17/18 pairs including all five receipt clauses. It lost once on a forward clause. These are sign diagnostics on available candidates. The model, predictions and acceptance criteria remain frozen. Future validation should cross the same predicate with multiple orders and test sender disagreement on independent material before fitting a switch.

## Offline verification

Install the [research dependencies](../../../../../.github/lean/requirements-research.txt) and [pinned assets](../../SPLIT-ASSETS.md). From the checkout root run

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
d=papers/data/rbf-field/q66d/isolation
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python -B "$t/isolation_panel.py"
python -B "$t/isolation_run.py" verify
python -B "$t/isolation_audit.py" check
tmp=$(mktemp -d)
python -B "$t/ssm_weights.py" --install "$tmp/weights"
python -B "$t/isolation_control.py" "$tmp/weights" "$d/cloud" --verify
python -B -m pytest -q "$t/tests/test_isolation.py"
```

Each recorded Cloudflare batch has a UTF-8 JSON string list and an aligned little-endian float32 stream of width 1,024. There are 18 queries, 145 unique candidate keys, 44 new feedback keys and 36 later paired captions. Historical offsets are relative to the selected option. The structural reader records native and lensed reference cosines relative to the first training row and the two origins. The auxiliary audit records both cosines and their signed difference. The [checksums](SHA256SUMS) bind all 20 data and plan files. The offline checks need no new service call.
