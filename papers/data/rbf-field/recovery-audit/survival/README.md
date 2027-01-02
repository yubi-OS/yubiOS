# Q45, Q46 and the independent passive panel

Replaying the archived inputs recovered **384,160 cosine differences**, **384,160 additional field contrasts and logits**, and **771 Q46 pilot parameters**. These counts include fit and calibration rows and multiple scores per input. The replay reproduced both primary policy fits exactly and leaves the original study results in place.

[Catalogue and hashes](catalogue.json) · [Replay tool](../../../../../tools/rbf-field/recover_survival.py) · [Earlier archives](../early/README.md)

## Evidence and interpretation

The [phase fit](../../phase/fit.json), [Q45 policy](../../verification/lock.json) and [Q46 policy](../../survival/lock.json) retain the original model parameters. The recovery tool checks their digests. Its full rebuild also checks all 464 source archive members against the historical manifests.

- [q45.npz](q45.npz) contains 414,720 contrasts. Each split has 480 queries against all 60 events and 120 return rows against the 48 visible events. For queries, select the split's `visible` columns to reproduce the operational bank order. Replay checks the calibration policy scores, frozen test offers, queue and receiver assignments.
- [pilot.npz](pilot.npz) contains the six outer leave-one-block-out policies. Row i omits fit block i. The scale used during the pilot is fixed at one. The 15 rows of `inner_coef` omit unordered pairs of fit blocks in lexicographic order from (0, 1) to (4, 5). Each inner model is shared by two outer fits. These are deterministic refits from the original inputs. We reproduced all six pilot deltas individually. The original study kept only the final fitted parameters and pilot deltas.
- [q46.npz](q46.npz) contains 169,280 contrasts. Blocks 0–5 are training, 6–9 calibration and 10–21 test. Ten visible events compete in each block. The separate `external_` arrays have four events. All test proposals, priorities, readback assignments and the external record reproduce. Calibrated receiver confidence agrees within 1e−12.
- [passive.npz](passive.npz) contains 184,320 contrasts over 24 independent validation blocks. Each contains 96 queries and 48 return rows per wrapper. The script checks the original first choices and gaps. It also checks the native and phase readers against their independent equations and their original return assignments for both wrappers.

All arrays are little-endian float64. For event column e, subtract the score of directed slot `2e+1` from slot `2e` in bank order. The result retains the within-event preference. It cannot reproduce cross-event ranking on its own. Nearest and mean use the maximum and average over the two voices in each direction, divided by the reader's scale of 100 to restore cosine units. Native and phase use logit differences.

For Q46 returns, let a, b, c and d be the four ordered key cosines. The active and passive contrasts are a − c and b − d. Interaction is (a + c − b − d)(a − c − b + d). The calibrated score `cal` is the signed linear combination from `q46_model.contrast` before temperature scaling. The original receiver uses it only at the event selected by the voice mean. The archive retains each event column for inspection.

## Reproduction

From the repository root, verify the existing outputs with Python and NumPy.

```sh
python tools/rbf-field/recover_survival.py
```

To rebuild from the three original ZIPs, use the scientific dependencies in the study guides. This run used Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0. The first command below uses a new directory for the restored inputs. See the [early archive guide](../early/README.md) for pinned asset restoration.

```sh
tmp=$(mktemp -d)
kits="$tmp/kits"
python tools/rbf-field/restore_early.py --output "$kits" ssm-q45-inputs.zip ssm-q46-inputs.zip ssm-passive-inputs.zip
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python tools/rbf-field/recover_survival.py --inputs "$kits" --output "$tmp/rebuilt"
cmp papers/data/rbf-field/recovery-audit/survival/catalogue.json "$tmp/rebuilt/catalogue.json"
```

The build uses strict equality for the two locked policies and array hashes for byte-level comparison. Alternate numerical or compression libraries can change low-order bits. The passive replay copies the already verified ordered JSON lists beside their held-out matrices in temporary storage, as in the [original guide](../../../../../tools/rbf-field/PASSIVE.md).
