# Q60 · Comparing SSM selectors on unfamiliar grammar

[Dataflow](../DATAFLOW.md#q60) · [Mathematics](../MATH.md#q60) · [Protocol](PLAN.md) · [Research](RESEARCH.md) · [Controls](CONTROLS.md) · [Follow-up](FOLLOWUP.md) · [Journal evidence](discovery/README.md) · [Independent validation](validation/README.md)

**Keep Q56 as the automatic selector when its checkpoint is present.** The frozen Q60 head failed both comparisons. On the same nine choices it recovered 202/512 and 152/256 complete facts, against 282 and 160. Known-construction training helped both methods. After giving both readers the same examples and background edits, Q56 led on direction. Using its adapted direction with Q60's field scores on thirteen captions gave 418 and 220 facts, against 360 and 210 for the adapted Q56 control. The latter comparison was exploratory, held out whole dyads, used overlapping training folds and guaranteed a direction tie. The replica interval for the fact gain touched zero.

## Trace the run

| Stage | Main | Relative construction |
|---|---|---|
| Sources and screens | [Panel](panel.json) · [Audit](audit.json) | [Panel](replica/panel.json) · [Audit](replica/audit.json) |
| Frozen candidates | [Menu](menu.json) · [Keys](lists.json) | [Menu](replica/menu.json) · [Keys](replica/lists.json) |
| Original decision and return | [Decisions](selected.json) · [Lock](return-lock.json) · [Receiver](received.json) | [Decisions](replica/selected.json) · [Lock](replica/return-lock.json) · [Receiver](replica/received.json) |
| Frozen comparison | [Results](results.json) · [Numerical audit](dual.json) · [Refits](refits.json) | [Results](replica/results.json) · [Numerical audit](replica/dual.json) · [Refits](replica/refits.json) |
| Matched edits and verification | [Context](context.json) · [Proofs](verification.json) | [Context](replica/context.json) · [Proofs](replica/verification.json) |
| Resumed run | [Input and decision changes](recollection.json) · [SSM judgments](judge.json) | [Input and decision changes](replica/recollection.json) · [SSM judgments](replica/judge.json) |
| Geometry and sentence isolation | [Geometry](geometry.json) · [Sentence](crop.json) | [Geometry](replica/geometry.json) · [Sentence](replica/crop.json) |
| Held-dyad comparisons | [Adaptation](adapt.json) · [Matched examples](matched.json) · [Mixture](mix.json) | [Adaptation](replica/adapt.json) · [Matched examples](replica/matched.json) · [Mixture](replica/mix.json) |

The [training receipt](model.json) and [development table](development.json) are shared. The protocol was committed at `100f7c89`, the main lock at `e1e0e30f`, the replica and its menu at `fcd66f54` and `c2fb2b8b`, then the two decision records at `05bc9681` and `42535060`. Original findings and the diagnostic plan were saved at `babb781e`. No secondary result rescored or replaced those primary predictions.

## Replay offline

From the repository root, with Python 3.12, NumPy 2.3.5 and PyTorch 2.10.0 CPU, run

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q60_replay.py
python -m pytest -q tools/rbf-field/test_q60*.py
python -B tools/rbf-field/q60d_reader.py papers/data/rbf-field/q60/discovery/example.json --register papers/data/rbf-field/q60/discovery/example-register.json
```

The [public replay](../../../../tools/rbf-field/q60_replay.py) verifies locked menus and decision receipts, reconstructs both scorecards and the scoped evidence checks, recomputes contrasts from saved crop and fold indices, and rebuilds the independent discovery reference, trials and proof checks. It checks the public judgment totals against the scoped reports. It needs neither encoder requests nor private weights.

The optional private input package contains reference vectors, local parameters and the resumed batches. Its SHA-256 is `61ee0525192b53675502c1bc8267812ccadd7bc43a61c1417194688e23e4f940`. Confirm the extracted `SHA256SUMS` before use. Run

```sh
python -B tools/rbf-field/q60_replay.py --private /path/to/extracted
```

The private run retrains the fixed head, regenerates candidates, round-trips lossless packets, runs explicit Q56 and `joint60` selection, checks the return path and independently verifies ranks by a dual solve. It runs SSM judgments, geometry, sentence, training and mixed-reader experiments in temporary directories. The CLI's automatic mode uses it when its checkpoint is available. The experimental runtime option `--selector joint60` needs both `direction.npz` and the fitted `q60.npz`. The initial mixed comparison used folds. The [independent validation](validation/README.md) tests one frozen fit on new reports. Both remain experimental.

**Reproducibility boundary.** The original raw cache was lost between sessions. Repeated Cloudflare BGE-M3 CLS batches used the same texts, order and pooling. Where repeated responses varied, earlier stored batch digests identified byte-matching responses. For the seven unmatched batches we used the new arrays and retained both sets of receipts. The package reproduces this second run. It cannot reconstruct the seven missing original byte streams. The original comparison replays directly from its locked decision records. The added crop pass contains 768 fresh sentence vectors. All row-wise and fold comparisons use a common cache within the comparison. No raw vectors or model archives are published here.
