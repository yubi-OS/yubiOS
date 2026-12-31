# Q66 vector reader

[Preregistered comparison](PLAN.md) · [Frozen coefficients and development checks](switch-model.json) · [Inference CLI](../../../../tools/rbf-field/q66_switch.py) · [Fitting and scoring](../../../../tools/rbf-field/q66_switch_run.py)

Q65e remains the default. This experiment keeps the six-field vocabulary and the two Q65e menus fixed. A successful prediction on a dated report can recover the projected six fields while omitting the date. Only undated targets can receive full credit under `qualified`. Missing routes count as misses. All outputs remain unverified.

## Two possible interventions

The four controls are Q56 and Q65e, each on nine and 29 offers. The nine offers must equal the prefix of the 29. Both experimental policies first run both Q65e widths and pay for the entire wide menu.

* **switch** compares the complete narrow and wide answers. It accepts the narrow answer if estimated gain is strictly positive.
* **predicate** holds the wide sender, recipient, quantity, item and sign fixed. It tries the narrow verb only if the resulting frame exists among the 29 offers. Among equivalent offers it prefers the highest cosine. Estimated gain must exceed 0.10.

A near-match bypass at wide, equal frames or no admissible alternative leaves the wide choice in place. Both policies see one embedding and generated offer embeddings. No source text, calendar, gold fact, other view or day label enters the choice.

## Fit and uncertainty

Training reuses only the published Q65e request and agenda panels, including clean views. All four control decisions match their archived indices on 1,531 routed rows. The new classification heads fit only cases where an admissible alternative differs from the wide frame. The three outcomes are neither correct, alternative alone correct and wide alone correct. The gain is the second probability minus the third.

Each head fits 15 features from the controls, including signed contrasts in cosine, predicate evidence, role change and polarity. Standardize within training, floor the scale at 0.000001 and clip to ±5. Minimize mean multinomial cross-entropy plus 0.0125 times the squared slope norm, leaving the intercept free. Use 240 deterministic full-batch gradient steps. The time and actor names themselves are absent from the feature list.

For each unordered development participant pair, exclude all rows containing either participant when predicting that pair. The switch head made 12 changes across 228 disagreements in 32 folds, repairing eight and losing three correct facts. The predicate head changed 11 of 171 opportunities in 29 folds, repairing seven and losing two. These are out-of-fold development diagnostics of the new heads. Earlier readers and embeddings can already encode names. Refit both heads on all eligible development rows and keep them fixed for Q66.

For each test panel, resample complete blocks together for both readers. The descriptive interval reports percentiles 2.5 and 97.5 of 10,000 differences in exact recovery rates, expressed in percentage points relative to wide Q65e, with seed 660342. A single block has no interval. The four primary source tests have separate simultaneous decision rules. The `by_verb_and_sign` table records repairs and losses for each experimental policy. The `shared` denominator restricts attention to rows where the target was in the nine-offer prefix. It is used only for scoring.

## Offline use

Run from the repository root with the [research dependencies](../../../../.github/lean/requirements-research.txt), [standard weights](../weights/README.md) and the [assembled primary Q65e kit](../q65e/README.md#reassemble-and-verify-the-inputs). Set `weights` and `e` to the respective directories.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
t=tools/rbf-field/q66_switch.py
q=papers/data/rbf-field/q66
model="$q/switch-model.json"
python -B "$t" decode "$e/query.f32" "$weights" "$model" "$e/cache.json" --policy switch
python -B "$t" decode "$e/query.f32" "$weights" "$model" "$e/cache.json" --policy predicate
tmp=$(mktemp -d)
python -B "$t" fit "$e" "$weights" "$tmp/refit.json"
cmp "$tmp/refit.json" "$model"
python -B -m pytest -q tools/rbf-field/test_q66_switch.py
```

The single-input command accepts one 1,024-coordinate little-endian float32 Cloudflare BGE-M3 CLS observation and an offline cache of its generated candidates. An incomplete cache raises an error. The example checks dispatch on a published development item.

## Numerical test replay

The raw Q66 vector streams remain in the separate research archive. Copy the vector trial files `sources.json`, `sources.f32`, `needed.f32`, `return.f32` and `gold.json` into an empty scratch directory named by `work`. Each matrix follows the order of its same-stem JSON array. Reassemble the Q65e kit first. The model and source files remain read-only.

```bash
python -B "$t" menu "$work" "$weights" "$e"
python -B "$t" predict "$work" "$weights" "$e" "$model"
python -B "$t" deliver "$work" "$weights" "$e" "$model"
python -B "$t" score "$work"
```

The menu step checks the source and vector codec, then builds the candidate lists from vectors alone. It reuses identical strings from the sealed Q65e caption stream. New inputs must match `needed.json`. Prediction saves the selected indices and requests the additional keys in `return.json`. Delivery recomputes the first decisions and rejects drift, then runs each policy on its own selected caption embedding and separately checks passive sender readback with the other fields carried along. `wrong_retained` counts stable errors. Candidate costs report logical requests before sharing, distinct captions and fresh captions. Additional return keys are shared across all arms.

Compare `picks.json`, `receipts.json` and `results.json` with the published records. Verify the supplied matrix hashes against the published receipts before attributing a replay to the registered run. A fresh API response can differ numerically.

## Independent public recount

The public check takes a directory containing `menu.json`, `picks.json`, `gold.json`, `receipts.json`, `delivery.json` and `results.json`. It reads no vector streams or learned parameters. It verifies the hashes, charged index ranges, admissible switches and passive participant sets, then recomputes projected hits, losses, retained errors, second-decode and passive counts. Gains are archived to eight decimals. The check leaves the threshold sign undecided if rounding alone could decide it. Reconstructing the model scores themselves requires the numerical replay.

```bash
python -B tools/rbf-field/q66_switch_audit.py "$q" --output "$tmp/switch-audit.json"
python -B -m pytest -q tools/rbf-field/test_q66_switch*.py
```

Across the three dated views, an oracle choosing the better complete frame at either Q65e width would achieve 268/384 projected facts. Of the 116 common misses, the two widths selected the identical wrong frame 105 times. In a separate breakdown, 67 of those 116 misses still had the correct offer in the wide menu and 49 had none. These counts describe repeated views of 32 dyads. Each experimental policy changed two choices and repaired one verb, reaching 259 versus 258 at wide Q65e. Both missed every unfamiliar predicate and every unfamiliar participant pair. No covered vector reader reconstructs a date.

## Passive endpoint correction

A synthetic reversal check exposed a defect in the historical Q65 delivery helper. When the received sender flipped from A to B, assigning both fields to B produced a self-transfer. Q66 instead swaps both original endpoints and rejects a sender outside the pair. The intervention changes only the passive reconstruction stage. The Q66 trial had zero passive sender flips, so the correction leaves its accuracy unchanged. The public recount also computes the former outcome by arm.

The following read-only sensitivity check uses the original Q65e primary archive and the standard weights. It regenerates the order of the 5,466 additional keys, checks that order against the decision seal, verifies the original passive results and compares corrected endpoint assignments on the same received sender. The earlier archives and decisions remain intact.

```bash
python -B tools/rbf-field/q66_switch_retrospective.py "$e" "$weights" "$tmp/passive-retrospective.json"
```

The Q65e wide reader produced eight sender flips on the competitive request panel and four on the agenda panel. The corrected frames preserve both participants in those 12 cases. All remained incorrect, so passive recovery stayed at 874/1,024. No exact total changed in the 14 vector groups across 13 arms or the 20 source groups checked. Groups overlap.
