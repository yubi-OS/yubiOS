# Run Q43 · Formation, intervention and reconstruction

[Study and limitations](../../papers/data/rbf-field/formation/REPORT.md) · [Input receipt](../../papers/data/rbf-field/formation/fresh-receipt.json) · [Study plan](../../papers/data/rbf-field/formation/PLAN.md) · [Math](../../papers/data/rbf-field/MATH.md#formation)

From the repository root, use the archived data and local Q39 checkpoints. Tested on CPU with Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, PyTorch 2.8.0 and Node 24.24. No token, API access or model download is required for scoring. Use a clean checkout for regeneration because each script writes to its own tracked result files. Use normal Python execution with assertions enabled.

## Check and inspect

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
d=papers/data/rbf-field/formation
t=tools/rbf-field
(cd "$d" && sha256sum -c SHA256SUMS)
python "$d/pilot/check.py"
python "$t/test-formation.py"
```

Open the downloaded review.html in a browser. It has an embedded payload with no network dependencies. The older PR342-Ambrogioni.html in pilot has the original interactive charts, readings and research proposal.

## Replay

```sh
set -e
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
d=papers/data/rbf-field/formation
t=tools/rbf-field
python "$t/formation.py"
python "$t/formation_flow.py" spectrum
python "$t/formation_flow.py" forecast
python "$t/formation_roles.py" predict
python "$t/formation_flow.py" score
python "$t/formation_roles.py" score
python "$t/formation_review.py"
python "$t/test-formation.py"
```

The pilot is included as an input. To regenerate it, set the script directory in [its README](../../papers/data/rbf-field/formation/pilot/README.md) to the absolute path of the tracked pilot directory. The parent study runs from the same repository root. The pilot HTML describes its own historical context. Rounding and eigensolver choices can change low-order digits. The test log records one run and includes wall time.

## Data and scoring

- The 336 input vectors in fresh.f32 are consecutive little-endian float32 rows. Run `python tools/rbf-field/formation_data.py request /tmp/formation-input.json` to export the exact sequence. The saved run used Cloudflare Workers AI @cf/baai/bge-m3 with CLS pooling in seven batches of 48, preserving order. The archive subcommand accepts only the pinned bytes. Use a new receipt and a separate panel for future observations.
- Q43A/C use public reference paths in live-schema-hierarchy-2026-11-30.json, the Q13 bank and Q39 returns, occupation codes and the complete synthetic roster. Each trace uses zero-based grid indices. The target index −1 denotes no reference support. Confidence index −1 denotes no sustained 0.8 crossing. The changes list starts at index zero and records subsequent winner changes. Use keys to convert indices to names. PCA widths stop at the centered sample rank bound.
- Q43B stores five start positions for each chart. Off-axis energy is measured relative to the launched direction. The graph controls and PC edits are separate from trajectory propagation.
- Q43D windows.json stores each time and frozen family prediction with class order given by condition.Frame().topics. Predicted48 reselects on the finer grid. Fixed48 reuses twice the original index. The pilot's leave-one-out diagnostics supply the two reference rules. The occupation buyer is unchanged. See pilot/switches.json for the four 705-check histories.
- Q43E predictions.json is in the same order as the first 96 receipt strings. Each result includes both source-purchase rankings, the synthetic role proposals and typed text. The two marker assignments are generated from the same input and sorted roster pair. The active rendering is embedded using its exact text from the complete candidate bank. No matching to a true triple is used to choose a returned vector. The second-layer probe uses the first masked position of D or the beginning token of C. The three prefix controls append unknown IDs and retain the initial logit probe.
- Statistical comparisons are descriptive on fixed panels. The action-block bootstrap preserves all eight rows of each sampled verb. It does not account for task redesign or unseen verbs. Outcome files and synthetic generation rules are available for audits. The inference paths consume only the pinned observation bank, the public hypotheses, and earlier training or development data.
