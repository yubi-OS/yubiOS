# Q65b · Choosing the sender and predicate

[Dataflow](../DATAFLOW.md#q65b) · [Mathematics](../MATH.md#q65b) · [Trial design](PLAN.md) · [Supplemental control](FEEDBACK.md)

The question is whether the same set of candidates can support more complete transfers without sacrificing clean reports, direction or caution under uncertainty. Q56 remains the automatic selector. Every new option is experimental and all emitted proposals remain unverified. The original Q65 trials are reproducible [separately](../q65/README.md).

**Fresh checkout setup.** From the repository root, restore the [pinned public parts](../SPLIT-ASSETS.md) before running the commands below. Run `python -B tools/rbf-field/replay_split.py` and then `python -B tools/rbf-field/replay_split.py --check`. Use `--weights-only` on both commands for just the split model files. The public download excludes earlier private training kits.

## Evidence

| Record | What it checks |
|---|---|
| [Inventory](inventory.json), [source design](design.json), [model fit](fit.json) | Input overlap, source spans and offsets, ordered training receipts, weights and code |
| [Lists](lists.json) and [decision seal](seal.json) | The 2,780 ordered inputs, candidate order, prefix budgets, selector order and the aggregate decision receipt |
| [Counts and comparisons](results.json), [independent count](recount.json) and [gates](gates.json) | Denominators, exact facts, reverse pairs, paired inference, preservation and decision |
| [Sender and verb changes](mechanism.json) and [errors](diagnostics.json) | Attainable facts under the sender restriction, losses and repairs, background edits, candidate expansion and aggregate source failures |
| [Delivery decision](gates.json) | Signed chart stages, live decisions, unverified ledger, passive sender readback and full second decode |
| [Earlier feedback control](feedback-results.json), [paired audit](feedback-audit.json), [charts](charts-check.json) and [return coverage](feedback-delivery.json) | Separately frozen cache cohort and no-feedback ablation. The same reports are reused. These cannot serve as an independent replication. |
| [Later evidence veto](scope-check.json) | Frozen scope on the original panel, then the additional veto on an independent 56 reports. The later rule has no effect on Q65b acceptance. |

The vector readers use one input at a time. The paired views, gold frames, lexical chart probes and panel labels enter the audit only. The source reader uses literal words, assertion windows and separate span menus. It is a different inference problem. “Exact” requires all six fields. For multi-event reports it requires the entire ordered list. Identity remains unresolved unless separately verified.

The original nine are the prefix of the 29. In the full result, `stock` is Q56 at nine, `q56` its 29-option version and `refit` the earlier paired refit at 29. `wide` is the Q62b comparison. `q65_nine` and `q65` are unmodified Q65. `nine` and `q65b` are the new narrow and wide choices. The source methods `old`, `prior`, `bound` and `direct` denote Q64, Q64b binding, Q65b binding and Q65b before menu membership. Source `stock` uses the same Q65b spans with Q56.

## Reproduce

Run from the repository root. The recorded CPU environment used Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and PyTorch 2.10.0. Numerical hashes can depend on the environment. Public checks rebuild the panel and source traces, check model receipts, and verify denominators, aggregate comparisons, 134 paired intervals and exact tails, and the joint decision conditional on the recorded delivery outcome. The numerical replay also reruns live delivery and journal checks.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
python -B "$t/q65b_replay.py"
python -B "$t/q65b_replay.py" --supplemental
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q "$t"
```


The public replay checks the aggregate tables. Recomputing the full experiment from vectors requires local numerical inputs. See `q65b_replay.py --help` for the optional numerical and historical refit modes. Do not commit raw inputs.

## Exercise the inference interface

Install into a new directory. Supply a query, source text and a matching local cache. These commands make no endpoint calls.

```bash
kit=/absolute/path/to/new-kit
python -B "$t/ssm_weights.py" --install "$kit" --q65b
for mode in q56 q65-nine q65b-nine q65 q65b
do
    python -B "$t/ssm.py" decode query.f32 --weights "$kit" --cache cache.json --selector "$mode"
done
for mode in --q65b --q65b-evidence
do
    python -B "$t/ssm.py" events example.txt "$mode" --weights "$kit" --cache cache.json
done
```

The cache diagnostic preceded the full comparison. The full comparison retained the same coefficients and source rules. The additional evidence veto is scored separately. Results apply to controlled English reports with a fixed vocabulary. A stable caption can still assert the wrong fact.
