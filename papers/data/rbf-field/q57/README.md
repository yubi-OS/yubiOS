# Q57 · Event identity, selective gain and conditional exclusion

[Data flow](../DATAFLOW.md#q57) · [Math](../MATH.md#q57) · [Design](PLAN.md) · [Frozen protocol](protocol.json) · [Implementation](../../../../tools/rbf-field/q57_runtime.py)

This is an experimental reader. Q56 remains the default. The first and replication panels each contain 640 mentions. Their reports, wording and distractors differ. Compare methods within a wave. Each wave has its own complete-fact and link denominators.

| Stage | Saved evidence |
| --- | --- |
| S0–S1 | [Design hashes](design.json), [pilot votes](pilot-review.json), [historical overlap and shortcuts](audit.json), [generation](../../../../tools/rbf-field/q57_data.py) |
| S2–S11 | [Probes](test-probes.json), [replication](replica-probes.json), [link comparison](compare.json), [clock stress](clock.json) |
| S12–S13 | [Calibration](calibration.json), [partition](../../../../tools/rbf-field/q57_partition.py), [gain](../../../../tools/rbf-field/q57_gain.py), [link audit](test-links.json), [replication](replica-links.json) |
| S14–S15 | [Original choices](test-results.json), [replication](replica-results.json), [changed cases](switches.json), [regenerated lists](regenerated.json), [runtime](runtime.json) |
| Reasoning | [Source control](ledger.json), [linked intervention](bridge.json), [claim semantics](../../../../tools/rbf-field/q57_ledger.py) |
| Integrity | [Original proposals](lists.json), [first return](rank.json), [blind decisions](seal.json), [experimental expansion](more.json), [second return](reread-plan.json), [case files](trace-hashes.json), [offline checks](tests.txt) |

### Run the research interface

From the repository root set `PYTHONPATH=tools/rbf-field`. The source path needs no account, embeddings, event IDs or trained weights.

```python
from q57_runtime import source_verdict

reports = ["On Monday morning, Aria sent exactly 3 maps to June."]
query = "On Monday morning, June sent exactly 3 maps to Aria."
assert source_verdict(reports, query)["prediction"] == "unknown"
reports.append("On Monday morning, there was at most one shipment of maps between Aria and June.")
assert source_verdict(reports, query)["prediction"] == "contradicted"
reports.append(query)
assert source_verdict(reports, query)["prediction"] == "inconsistent"
```

For unpaired vectors, `q57_runtime.decode_pool` accepts a list of raw vectors, the frozen generator and selector, an embedding provider with `get(strings)`, and the reference fit. Set `budget=0` to disable windows. At a positive budget provide the reference note bank and a callback that fetches one independent observation by input position. The callback may return no evidence. No event keys or pair relations are accepted. The function returns the original and selected indices, parsed readings, clusters and comparison messages. The generated readings remain unverified. Do not convert predicted identity into a scope certificate.

### Offline replay

The private `ssm-q57-replay.zip` contains the trained weights and exact CLS input, note and feedback caches. Its top directory mirrors the required project paths. Run these commands there with Python 3.12, NumPy 2.3.5, SciPy 1.17 and CPU PyTorch 2.9.1.

```bash
sha256sum -c SHA256SUMS
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=tools/rbf-field
python -m unittest discover -s tools/rbf-field -p 'test_q57*.py'
python tools/rbf-field/q57_replay.py work56/ssm-q56 work57
```

The [replay](../../../../tools/rbf-field/q57_replay.py) regenerates input lists, fits the reference models, seals selections, evaluates the two waves and compares 22 archived artifacts. Inspect `work57/blind.json` for per-edge residuals and decisions, `work57/test-trace.json` and `work57/replica-trace.json` for joined cases, and `work57/ledger.jsonl` for source judgments. Original outputs are also under `saved/` in the private archive. Floating-point differences on other platforms may affect exact checksums.

To exercise just the independent logic controls from the checkout, run `python tools/rbf-field/q57_ledger_bench.py /tmp/q57-ledger.json` and compare with `ledger.json`. The [historical sensitivity exhibit](gain.html) concerns the earlier Q56 pairs. It contains no Q57 evaluation outcomes.

### Interpretation limits

The 48-scenario pilot informed the unresolved-case definition. The second vector wave has independently authored rendering templates over the same world generator. It is not a new natural-language corpus. Context acquisition is simulated by masking precomputed windows. The empirical gain grid, local and paired ablations, grammar stress, calibrated link baselines, clock stress and linked reasoning comparison do not establish a universal value-of-information policy. The study uses one bounded pass. It does not train a PID controller, implement general temporal coreference or certify a generated answer. No source restriction can be derived solely from a matching clock.
