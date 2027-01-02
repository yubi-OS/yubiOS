# Recovered SSM coefficients

[Verifier and exporter](../../../../../tools/rbf-field/recovered_weights.py) · [Digests](manifest.json) · [Existing model kit](../../weights/README.md) · [Numerical inputs](../../REPLAY-INPUTS.md)

These seven supplements contain 1,129 numeric arrays with 988,945 values. They let a reviewer recover original files, inspect historical fits and check exploratory results. The runtime has no dependency on these supplements. Some diagnostics use labels from the other folds of the same study. Replaying them gives no new evidence about unseen prose.

## What was recovered

| NPZ | Arrays | Evidence and key layout |
| --- | ---: | --- |
| [q53](q53.npz) | 84 | Original normalization means and scales, keyed by fit, arm and input block. Combining these with [archived layers](../../weights/archive/q53) restores all six original uncompressed NPZ files. Each matches the SHA-256 in [Q53 fit](../../q53/fit.json). The Q53 trial vector bank is a separate input. |
| [q57](q57.npz) | 4 | Refit the reference readout once per panel. Both yield identical center, intercept, coefficients and normalized verb centroids. The [test](../../q57/test-probes.json) and [replication](../../q57/replica-probes.json) vector probes agree with replay. The separate S15 text measure is outside this check. |
| [q60](q60.npz) | 10 | Q56 role axes under `refit` and `adapted` plus center and coefficient matrices for the 512, 768 and 1,024 row prefixes and the shuffled-label control. The 1,536-row fit matches the [existing full model](../../weights/q60.npz). Both panels produce identical coefficients. |
| [q65d](q65d.npz) | 622 | Each `study/width/pair` stores 22 sender coefficients for the [role probe](../../q65d/role-probe.json). Hold out the study and exclude its target pair from all training panels. The two widths together yield 162 primary, 150 confirmation, 152 recovery and 158 validation fits. The entire decision summary matches. |
| [switches](switches.npz) | 198 | [Q66](../../q66/switch-model.json) excludes both held participants for 32 switch and 29 predicate fits. [Q66c pilot](../../q66c/gate.json) adds five folds. Each fit has `center`, `scale` and `weights` under `q66/{switch,predicate}/pair` or `pilot/fold`. Both historical fit records match. |
| [probes](probes.npz) | 110 | The [Q59 fusion pilot](../../q59/controls.json), the [Q66b source clock](../../q66b/clock-holdout-results.json) and [Q66d residual verb alignment](../../q66d/residual.json). Each is verified on its original evaluation path. |
| [controls](controls.npz) | 101 | Q66c control and Q66d transfer coefficients. The full Q66d transfer matrix has shape 1,025 by 20. Its little-endian float64 byte digest matches [the original 3,584-row fit](../../q66d/transfer-fit.json). |

For the Q57 readout, use `(unit(x) - center) @ weights + offset`. Columns encode signed roles in sorted name order, unsigned presence in the same order, sorted verb, count and item indicators, then passive and actor-first indicators. The [probe code](../../../../../tools/rbf-field/q57_probes.py) defines the reference vocabulary and scoring. For Q60 use the original Q56 mean, voice rule and prior with the corresponding role axes. Q65d uses the ordered [sender contrasts](../../../../../tools/rbf-field/q65d_role_probe.py) relative to the first offered sender.

In `probes.npz`, each of the 35 historical Q59 fusion fits carries `center`, `rms` and `beta` under `q59/{linear,interaction,lens}` or `q59/interaction/omit/pair`. The replay independently rebuilds the regression and checks every margin against [the pilot scorer](../../../../../tools/rbf-field/q59_fusion.py), then checks the locked choices and return. The five `q66b/clock` coefficients follow [the source feature order](../../../../../tools/rbf-field/q66b_reader.py). Both clock panels reproduce. The `q66d` keys hold the average and target prototypes, centered source and dual coefficients for 56 verbs. The fast verifier checks the dual normal equation with ridge 0.03. The full replay checks the [ordered edits](../../q66d/residual-edits.json) and their delivery.

In `controls.npz`, `predicate/{margin,focal}` and `switch/{full,reduced}` carry two [predicate](../../q66c/predicate.json) and two [binary count](../../q66c/switch-audit.json) fits. The five `event/fold` matrices hold the out-of-fold 20-output regressions. The released [event model](../../q66c/trial/event.npz) remains the full fit. The [rank controls](../../q66c/rank.json) use `rank/{0..4,all}/{full,event8,joint8}`. The [deferral controls](../../q66c/defer.json) use `defer/{0..4}/{count,return,reader,joint}` and train on other folds of the exposed trial. The transfer study has separate `transfer/{0..4,all}` coefficients. Only the Q53 file hashes and Q66d full transfer digest establish original byte identity for these recovered materials. The other coefficients are reconstructions checked against the available historical outputs.

## Q60 acquisition differences

The [original comparison](../../q60/README.md) lost seven first-acquisition vector batches. The [resumed ablations](q60-resumed.json) use the recorded replacement vectors. The primary and replica replay both match their published recollection, adaptation, matched and mixed-reader checks. For the eight arms of the earlier prefix study, 1/8 primary and 7/8 replica exact caption-list digests agree with the first acquisition. A digest difference records a changed list and cannot identify how many rows changed.

| Complete facts | [Primary original](../../q60/refits.json) | Resumed | [Replica original](../../q60/replica/refits.json) | Resumed |
| --- | ---: | ---: | ---: | ---: |
| Q56 | 282 | 282 | 160 | 160 |
| Q56 refit | 279 | 278 | 162 | 161 |
| Q60 prefix 1,024 | 203 | 204 | 142 | 142 |
| Q60 full | 202 | 202 | 152 | 152 |

Other arms retained the same complete-fact counts. Each changed field total moved by at most one. The original scorecards remain intact. The [132 temporary fold matrices](q60-folds.json) have shapes and SHA-256 digests of row-major little-endian float64 bytes. [Restore the original arrays](../folds/README.md) or regenerate the refits with `--folds`. Folds 0–7 hold out dyads within each panel. Primary 8 and 9 hold out construction families. These overlapping fits cannot serve as a single independent checkpoint.

## Replay

The checkout alone supports the fast checks and recovery of the six original Q53 files. Use the [research environment](../../../../../.github/lean/requirements-research.txt) at the repository root.

```bash
t=tools/rbf-field
python -B "$t/recovered_weights.py" check
scratch=$(mktemp -d)
python -B "$t/recovered_weights.py" q53 "$scratch/q53"
PYTHONPATH="$t" python -B -m pytest -q "$t/tests/test_recovered_weights.py"
```

For full regeneration first follow [the numerical setup](../../REPLAY-INPUTS.md) through installation of `$weights` and restoration of `$base`. Restore [the Q66d extension](../../q66d/REPLAY.md) with `python -B "$t/q66d_restore.py" "$base"`. Set `$kits` to the directory with the original ZIPs below. The verifier uses the pinned model assets for Q65d. No encoder or live service is required.

- `ssm-q53-replay.zip`, `ssm-q57-replay.zip`, `ssm-q59-inputs.zip`, `ssm-q60-inputs.zip`
- `ssm-q65d-inputs.zip`, `ssm-q65d-confirmation-inputs.zip`, `ssm-q65d-recovery-inputs.zip`, `ssm-q65d-validation-inputs.zip`

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$t/recovered_weights.py" refit "$kits" "$base" "$weights" \
  --export "$scratch/coefficients" --folds "$scratch/q60-folds.npz"
```

Both output switches are optional and require new destinations. The replay checks original receipts, then compares restored array names, dtypes, shapes and exact bytes to the committed supplements. Reproducibility at this precision depends on the numerical environment. The fast verifier checks all archive digests, finite arrays, Q53 file reconstruction, the Q66d matrix, and receipt hashes. Only the full replay retrains the controls.
