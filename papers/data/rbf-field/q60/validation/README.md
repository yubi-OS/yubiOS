# Q60 validation · Where does the second event go?

[Dataflow](../../DATAFLOW.md#q60-validation) · [Mathematics](../../MATH.md#q60-validation) · [Frozen design](PLAN.md) · [Original Q60](../README.md)

**The mixed reader did not establish an advantage over equally trained Q56.** The largest gain came from choosing the asserted verb more often when another action was merely proposed. In dual reports, 436 of 768 thirteen-caption lists contained neither assertion. The single-vector reader receives no clock query. Allowing either assertion as correct helps distinguish target ambiguity from unsupported outputs.

## Scope and checkpoints

We fit the same two estimators used in the earlier fold experiment once, using the historical references and the documented [Q60 replay cache](../README.md). No validation reports entered training. Each of eight name pairs contributes 48 cases and six versions per case. The names and predicate vocabulary are familiar. The new pairings are disjoint from six previous development and test panels. They exhaust the remaining pairs within that inventory. Earlier generator or direction pretraining may contain the pairings.

| Stage | Files | Commit on PR 342 |
|---|---|---|
| Prior to source encoding | [Training](fit.json) · [Reports](panel.json) · [Overlap screen](audit.json) · [Plan](PLAN.md) | `4a3a7257` |
| Prior to candidate encoding | [Candidate texts](menu.json) · [Vector receipts and packet checks](lists.json) | `e98eb699` |
| Prior to scoring | [Indices](selected.json) · [Selection receipt](choices.json) | `9298e524` |
| Primary scoring and diagnostics | [Scores](results.json) · [Independent count](independent.json) · [SSM decoder](runtime.json) | `c21f4e88` and `58b66926` |

The public files index reports by SHA-256 of exact UTF-8 text. Each selection is a zero-based caption index. The first nine entries form the short list. The panel's `passive` flag indexes the morning construction of the six-version block. Evening voice may differ. No reader uses this metadata. The source grammar checks every asserted field and proposal separately. It rejects unsupported reports. The raw reader sees vectors only.

## Complete facts by treatment

The primary comparison uses **mix_13** and **q56_13** for morning, proposal and dual morning. Only the last column uses source-assisted splitting. The dual columns score the same outputs twice under different criteria. Rows with the same two events in opposite orders contribute once to the split column.

| Reader and width | Morning /384 | Evening /384 | Proposal /768 | Dual morning /768 | Dual either /768 | Split both /384 |
|---|---:|---:|---:|---:|---:|---:|
| base_9 | 368 | 375 | 544 | 37 | 80 | 359 |
| base_13 | 367 | 375 | 539 | 38 | 81 | 358 |
| q56_9 | 369 | 359 | 549 | 31 | 70 | 344 |
| q56_13 | 368 | 359 | 541 | 32 | 71 | 344 |
| q60_9 | 369 | 351 | 580 | 34 | 69 | 336 |
| q60_13 | 368 | 351 | 582 | 34 | 67 | 335 |
| mix_9 | 371 | 356 | 573 | 33 | 68 | 343 |
| mix_13 | 370 | 356 | 570 | 31 | 64 | 343 |

`base` uses the original Q56 checkpoint. `q56` adapts its role estimator. `q60` uses the balanced Q60 head. `mix` keeps adapted Q56's ordered participants and applies the Q60 field rule in that direction. All four use identical options at the same width. The [split check](split.json) charges two logical reads per report. The independent source parser supplies the boundaries and clock keys. It verifies the labels separately. The decoded outputs come from the two standalone vectors. No generated caption is a verified premise.

The [counterfactual indices](counterfactual.json) use each edited vector with its companion's original list, ordered as adapted Q56 then mixture. The [intervention counts](changes.json), cross-event binding categories, fixed-direction ceilings and polarity breakdown are descriptive diagnostics. They do not affect the paired tests. The 289 crossed quantities are a subset of errors, so they must not be added to the 704 misses.

## Reproduce the comparison offline

Use Python 3.12, NumPy 2.3.5 and PyTorch 2.10.0 CPU. From the repository root run

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q60v_replay.py
python -m pytest -q tools/rbf-field/test_q60v_*.py
```

[Public replay](../../../../../tools/rbf-field/q60v_replay.py) rebuilds the panel and checks the receipts. It scores all eight arms, repeats the paired tests, checks the independent recount and replays splitting and the menu intervention from saved indices. The [second scorer](../../../../../tools/rbf-field/q60v_audit.py) shares the caption parser but counts outcomes and enumerates signs without using the estimator or main scoring code.

For numerical verification, extract `ssm-q60-validation-inputs.zip` outside Git. Its SHA-256 is `39ae800c0a8ebbad5aac90ea6fce2cf56fdaad76080be437268779cfbc0d1dec`. Check the package manifest, then supply the extracted directory.

```sh
archive=/absolute/path/to/unpacked
(cd "$archive" && sha256sum -c SHA256SUMS)
python -B tools/rbf-field/q60v_replay.py --private "$archive"
```

The private path fits both heads again, verifies all 2,304 packet round trips, rebuilds every list, reproduces all 18,432 indices and checks both menu interventions. It also calls [SSM decode](../../../../../tools/rbf-field/q60v_runtime.py) with a squared-distance implementation of the field rule for all 4,608 mixed selections. Numerical checks use the archived encoder bytes. A future live encoder response may vary. [Test record](checks.json) · [Equation checks](equations.json)
