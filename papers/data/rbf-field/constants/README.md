# G1–G4 · Reproduce the companion studies

[Findings by stage](../DATAFLOW.md#constants) · [Derivation](../MATH.md#constants) · [Frozen design](PLAN.md) · [Follow-up](FOLLOWUP.md)

**Which observations justify excluding a reading?** Use labeled joint evidence when a hard rule applies. An eigenvalue summarizes the shape of a compatibility table. It cannot identify the missing entry. The new readers are diagnostics. No selection, field, evidence or verification default changes.

## Run from the repository root

Use Python 3.12, NumPy 2.3.5 and PyTorch 2.10 CPU as in Q63. These commands run offline.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/ssm.py constants
python -B -m pytest -q tools/rbf-field/test_ssm*.py
```

The public replay regenerates both primary panels, enumerates the Q58 and Q59 sources, checks graph, path, exponential, information and corpus diagnostics, and rescores archived direction and joint decisions. It can check the counts and bootstrap from those decisions. It needs the corresponding numerical inputs to recompute the decisions themselves, projections and fitted coefficients.

### Inspect a single case

```bash
c=papers/data/rbf-field/constants
python -B tools/rbf-field/ssm.py constants --case "$c/path.json"
python -B tools/rbf-field/ssm.py constants --case "$c/pilot.json"
```

- [Ordered path](path.json) supplies one finite additive reward per observed consecutive edge and a nonnegative inverse temperature. All other pairs are forbidden. The command returns a best partition, the exact number of partitions, log partition function and join marginals. The example yields 55 alternatives and a best score of 8. Do not use it on a graph with chords.
- [Six cards](pilot.json) use the original Q59 vocabulary. A row mask of 1 admits false, 2 admits true, 3 admits both. The example leaves the unconditional answer open. Grouping 012 forces true. The command accepts only complete pilot decks.
- The new numerical kit includes a [panel](panel.json) example. A case specifies a zero-based predicate block and the relative filename of one 1,024-coordinate little-endian float32 BGE-M3 CLS vector. The adjacent `reference.f32` must match the [published digest](references.json) for that block. Its 60 rows are the three consecutive twenty-key banks in panel order. The output includes both signed margins and passive caption proposals. A positive margin selects the first orientation. Ties choose the first. Each case returns `verified=false`.

### Recompute the numerical results

The three optional switches can be used individually. Set the paths to the Q50 zip, directory containing the extracted Q63 batches and directory containing the extracted companion batches. Keep numerical inputs out of the repository.

```bash
(cd "$fresh" && sha256sum -c SHA256SUMS)
python -B tools/rbf-field/ssm.py constants --case "$fresh/case.json"
python -B tools/rbf-field/ssm.py constants --q50 "$q50" --q63 "$q63" --fresh "$fresh"
```

| Switch | Archive | SHA-256 |
|---|---|---|
| --q50 | ssm-q50-replay.zip | `72b1365296b164224bfaf5f54e51dfc0128c7ed7ae6cda8363515e75098f2448` |
| --q63 | ssm-q63-inputs.zip | `fe11b6c1675a2d8f717b89b602d21a8f541d416e3c0a140076c684a2926d66aa` |
| --fresh | ssm-constants-inputs.zip | `525d6896eb3642420ed43ecf79b504e8a00b0261efe7ed80a3cb635527d6320c` |

[Design](design.json) and [batch hashes](capture.json) cover 2,736 primary observations. The [joint test](joint.json) adds 672. Each batch pairs a JSON array sorted by the text digest with a same-stem float32 matrix. The ordered sentences can be regenerated with `ssm_golden_panel.prepare` and `ssm_phase_joint.prepare` into an empty directory. Archive checks pin the vectors. A new call to the encoder would be a new run.

## Audit trail

| Question | Artifacts and interpretation |
|---|---|
| G1 | [Incidence](incidence.json) compares independent enumeration, actual source solvers, rank loss, conditional answers and exact labeled packets. [Frozen weights](fit.json) and [historical evaluation](archive.json) separate development and Q50 probes. |
| G2 | [Predictions](predictions.json) encode twice the local event index plus orientation in block, event, orientation, voice and actor-position order. Readback indexes every possible passive receipt. [Roster controls](orientation.json) hold names in the same order. [Joint support](joint.json) uses three arrays of seven-way indices for original, reordered and return choices. |
| G3 | [Identities](identities.json) cover normalization, phase, heat, kernels and local growth. [Geometry](geometry.json) retains each precision grid and transformation. [Comparisons](directions.json) include the bootstrap intervals in counts of pairs at the original sample size. |
| G4 | [Recurrence](recurrence.json) includes exact enumeration, weighted marginals, precision limits, repeated evidence, Q63 identity and prefix controls. [Information](information.json) separates interventional, lexical, vector and decision measurements. |

Only the two primary wording tests carry the planned screen. They share the same 24 predicate blocks. Confidence intervals are descriptive per contrast, without a familywise claim. The roster and joint-table tests follow the primary comparison. Grammar, vocabulary, query menus and scope are controlled. No result establishes open-domain comprehension.

### Original Q50 control

The primary comparison uses ordinary cosine scores, all twenty references for event retrieval, and a common standardized ridge protocol. A separate [centered comparison](centered.json) calls the original Q50 feature builder, checks the reconstructed 54-column gate against it and verifies the original coefficient predictions before substituting the new circle measurements. The original logistic controls and the new gated readers use the first 32 development blocks with four block folds. This check used SciPy 1.17.0. Refit and verify the historical control with `--q50` and recompute its evaluation on the new wording with `--fresh`. These results are secondary.
