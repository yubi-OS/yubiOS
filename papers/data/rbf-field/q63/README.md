# Q63 · Reproduce the predicate and identity experiments

[Dataflow](../DATAFLOW.md#q63) · [Equations](../MATH.md#q63) · [Primary plan](PLAN.md) · [Passive intervention](ORDER.md)

The original Q62b replication passed on interruption and failed on focus. The new Q63 vector selector did not qualify. Widened Q62b had the largest observed counts. Q63 source identity qualified for further study and still deferred on most determinate links. Q56 remains the default.

## Replay from the repository root

The run used Python 3.12.16, NumPy 2.3.5 and PyTorch 2.10.0 CPU. Use a single numerical thread for reproducibility. The public path needs the research archives in this branch and no private weights. It reconstructs the reports and source classifiers, rescores the stored menus and decisions, independently counts block tails and verifies the return and passive diagnostics.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q63_replay.py
python -B -m pytest -q tools/rbf-field/test_q63*.py
```

Extract the separately retained `ssm-q63-inputs.zip` outside Git. Its SHA-256 is `fe11b6c1675a2d8f717b89b602d21a8f541d416e3c0a140076c684a2926d66aa`. The kit includes 1,024-component Cloudflare BGE-M3 CLS observations, inherited weights, the additional Q63 proposal readout and two CLI examples. Set `raw` to the directory containing `SHA256SUMS`.

```bash
raw=/absolute/path/to/unpacked
(cd "$raw" && sha256sum -c SHA256SUMS)
python -B tools/rbf-field/q63_replay.py --private "$raw"
```

The numerical path also refits the background readout from Q62 training batches, checks weight hashes, regenerates the menus and every choice, verifies lossless packets and SSM parity, and repeats the source, return and phrase-order paths. It uses saved vectors. Neither path queries a live encoder.

## Opt-in inference

```bash
python -B tools/rbf-field/ssm.py decode "$raw/example-vector.f32" --selector q62b-wide --weights "$raw/weights" --cache "$raw/example.json"
python -B tools/rbf-field/ssm.py decode "$raw/example-vector.f32" --selector q63 --weights "$raw/weights" --cache "$raw/example.json"
python -B tools/rbf-field/ssm.py events "$raw/report.txt" --scoped-q63 --weights "$raw/weights" --cache "$raw/example.json"
```

The two vector modes share the Q63 kit. The wide Q62b score does not use the proposal penalty. The source mode requires text and preserves individual mentions, possible event groupings and unverified status. Each mode is limited to the known vocabulary. The example cache only covers these inputs.

## Audit trail

| Stage | Evidence |
|---|---|
| Corpus and references | [Reports](panel.json), [overlap](audit.json), [fit](fit.json) |
| Fixed alternatives | [Captions](captions.json), [menu indices](menu.json), [list receipts](lists.json) |
| Selections | [Arm indices](picks.json), [receipts](choices.json), [selected captions](selected.json) |
| Primary comparisons | [Results](results.json), [independent recount](recount.json) |
| Source identity | [Development](development.json), [new challenge](../../../../tools/rbf-field/q63_links.json), [predictions](identity.json) |
| Source and receiver | [Additional requests](supplement.json), [returned frames](received.json), [scores](delivery.json) |
| Follow-up | [Edited texts](order.json), [choices](order-picks.json), [paired scores](order-results.json), [exploratory decomposition](diagnostics.json) |

Arm suffixes indicate the number of available captions. `matched` is Q56 with its role axes refitted. `plain` drops only the Q63 penalty. `reanchor` searches the wider list for direction and polarity before Q63 verb selection. Inspect competing and clean counts separately. The same situations recur across panels, so the pooled counts are descriptive.
