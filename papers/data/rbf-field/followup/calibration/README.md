# OMN-272 · Which evidence changes a sender decision?

[Design and inputs](https://github.com/yubi-OS/yubiOS/commit/1e3c0a86) · [Calibration before evaluation](https://github.com/yubi-OS/yubiOS/commit/89a7d1b4) · [Source register](PROVENANCE.md) · [Selections and cosine differences](choices.json) · [Scores](scores.json)

**Recalibration repaired nine reversed transfers and harmed none of the 12 held-out reports.** The 30-work calibration selected the ridge head. Its 11 correct selections all survived readback. The existing occupancy head also preserved every selection, including its nine wrong ones. The remaining report contained three items under a shared passive predicate. Neither head could offer a complete answer.

This result is narrow. All nine repairs used the same encoded grammatical pattern. The original [OMN-250 experiment](../../q66d/isolation/README.md) remains at 13/18 overall and 0/5 on its preservation set. Q65e remains the default.

## What changed

The [plan](PLAN.md) locked 30 calibration groups and 12 separate evaluation groups. Each book contributes once, with nonoverlapping declared credits, complete participant strings and excerpts. The calibration file contains the evaluation records for public verification. Only the calibration group enters loss estimation. The analyst selected and labeled the excerpts. The evaluation function receives strings without labels or grouping metadata for each inference. This is a code-level separation, with no blinded human custodian. The separate human study remains unopened.

The [original model](../../q66d/isolation/fit.npz) supplies two heads trained on 320 controlled clauses. The [new calibration](../../../../../tools/rbf-field/followup_calibration.py) discards the old blend and retains the original encodings, weights and candidate generator. All three ridge fractions use identical, ordered menus. Each event offers both directions, both signs and the literal or incremented count. Each choice is rendered, encoded and scored afresh. Every field must match, including the observed verb surface. The generated caption is an internal representation. The test compares facts, with no assertion that the caption is fluent English or recovers original prose.

## The mix of constructions matters

Each source contributes its quantity and item and, when assigned, one named mention. Synthetic names fill unbound slots. The same controlled transformation makes 12 variants per work, crossing two signs with active and item-passive send and deliver and recipient-first receive and get. These variants probe grammar. They do not assert that the authors wrote the transformed sentences or that sending logically implies receipt.

For each variant the loss is the sum of squared errors against three signed targets for direction, polarity and literal count retention. A missing menu incurs three units. We average within each work and then across works. Equal counts give active, passive and receipt clauses one third of the weight each. The selector favors larger ridge fractions on ties. The [calibration receipt](fit.json) records group membership, losses, leave-one-out and prefix decisions.

| Construction | Occupancy | Half ridge | Ridge |
|---|---:|---:|---:|
| Active | 0.107691 | 0.133415 | 0.174709 |
| Item passive | 0.015765 | 0.020940 | 0.034267 |
| Receipt | 1.116978 | 0.259339 | 0.129698 |
| Equal mix | 0.413478 | 0.137898 | **0.112891** |

The 360 variants yield **12 distinct encoded structures**. Every leave-one-work-out decision kept ridge. Even the first fully crossed work chose ridge. Dropping the receipt family across all 30 works switches the decision to occupancy. Thus these data give no statistical justification for a universal minimum of 30 independent clusters. Thirty disjoint book credits alone cannot establish independent grammatical evidence.

A [post-score calculation](sensitivity.json) holds active and passive equally weighted within the nonreceipt group. At receipt share *t*, each loss is the nonreceipt mean times (1 − *t*) plus the receipt mean times *t*. Intersecting adjacent lines gives the minimum-loss grid choice. Occupancy wins below 1.77% receipts, the half blend between about 1.77% and 17.40%, and ridge above that. These values describe this fitted comparison only. They never change the frozen choices.

## Held-out source clauses

| Reader | Offered | Selected correctly | Abstained | Faithful to choice | Faithful and correct |
|---|---:|---:|---:|---:|---:|
| Occupancy | 11 | 2 | 1 | 11 | 2 |
| Half ridge | 11 | 11 | 1 | 11 | 11 |
| Ridge, selected in advance | 11 | 11 | 1 | 11 | 11 |

For the nine receipt clauses, the first-mentioned participant was the recipient. Occupancy gave the first participant a sender margin of +0.007243360. Ridge gave −1.191740099. The half blend also resolved this sign. Two other clauses were already correct. No receiver accidentally repaired a wrong choice. All nine receipt clauses and one forward clause reproduced structural evidence already present in calibration. The experiment demonstrates transfer to other surface names and wording in a targeted sample. It does not establish generalization to new structures, a statistical advantage over the half blend, or bare-vector recovery.

## Slot errors before selection

In a separate control, each evaluation group supplies names for a simple statement and four variations. The baseline uses a single recipient token. The [adapter](../../../../../tools/rbf-field/followup_calibration_evaluate.py) handles a lowercase alphabetic destination after “to”, writes thirteen as 13, removes “quietly” before a recognized verb form and separates semicolon-delimited transfers. The return path applies the same rules afresh. It restores the exact destination spelling in the fact. The stress grammar assumes a named destination. Applying this rule to open prose could mistake a common noun for a name. No adapter ran on the 12 source excerpts.

| Group of 12 | Original abstentions | Original delivered | Adapted offered, selected and delivered |
|---|---:|---:|---:|
| Baseline | 0 | 12 | 12 |
| Lowercase recipient | 12 | 0 | 11 |
| Number word thirteen | 12 | 0 | 12 |
| Intervening adverb | 0 | 0 | 12 |
| Two transfers | 12 | 0 | 12 |
| Total | 36 | 12 | 59 |

The original parser selected “quietly” as the predicate in all 12 modifier probes. Every incorrect predicate survived readback. The bounded adapter made 47 paired repairs with zero harms and abstained on one hyphenated lowercase name. Multi-event scoring requires a one-to-one assignment and exact agreement of the entire multiset. Each offer, selection and faithful delivery counts per report, including both transfers where present. These cases probe specific grammar rules and cannot estimate unrestricted prose accuracy.

## Offline replay

From the checkout root, use the [research environment](../../../../../.github/lean/requirements-research.txt).

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=papers/data/rbf-field/followup/calibration
t=tools/rbf-field
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python -B "$t/followup_calibration.py"
python -B "$t/followup_calibration_evaluate.py"
python -B -m pytest -q "$t/tests/test_followup_calibration.py"
```

The checks compare the original model and reader hashes, reconstruct the calibration decisions and verify all menus, choices, return texts and totals. Both JSON evidence tables store native and lensed cosine offsets from the first training row, with origins, ridge margins and occupancy masses. Identical numeric records share one key. The grid order is occupancy, half, ridge. The calibration trace stores the family, text digest prefix, evidence key and losses per probe. All decisions use unrounded values. Receipts round vector entries to nine decimal places. No service, source download or hidden model is required.
