# Powers and ratios · Evidence and replay

[Dataflow](../DATAFLOW.md#powers-and-ratios) · [Mathematics](../MATH.md#powers-and-ratios) · [Workbook](../../../ratios-of-ratios.xlsx) · [Pre-scoring plan](PLAN.md)

Q59 remains on hold. This unnumbered study checks whether the scale and phase identities in two supplied discussions give a better single-report reader. The workbook supplies known numeric relationships. The signed Q56 selector supplies the decision baseline. The proposed reader missed the improvement criterion on both endpoints. No runtime weights or thresholds changed.

## Evidence trail

| Question | Evidence | Scope |
|---|---|---|
| Which numbers come from the spreadsheet? | [Cell audit](workbook.json) · [Series and branches](series.json) | Recalculate all seven worksheets from stored literals and formula references. Record cache discrepancies and the synthetic phase test separately. |
| Does the grid change the earlier result? | [Precision paths and cross ratios](schedule.json) · [Earlier inputs](../nexus/README.md) | Reuse of the 96 prose and 256 controlled Nexus reports. |
| Which observations were new? | [Panel](panel.json) · [Overlap audit](audit.json) · [Inventory](lists.json) | 64 new event combinations, eight reports each. The historical scan used earlier local caches. The input texts and audit counts are archived here. |
| What could each reader see? | [Rank](rank.json) · [Geometry lock](capture.json) · [Rows](observations.json) · [Gram triangles](geometry.npz) | One observation at a time, nine candidate entries, five additional reverse keys and a frozen reference pole. The auxiliary keys can only affect ranking. |
| What did the reference chart retain? | [Chart](chart.json) · [Codes, projected coordinates and native indices](chart.npz) | Reference fit, gallery lookup and controls. This branch never restricts the selector. |
| Which choices were delivered? | [Choices](selected.json) · [Re-embedding inventory](cycle-lock.json) · [Returns](received.json) · [Lock](delivery-lock.json) | Seal both sets of choices before joining answers. The combined return inventory supersedes the preliminary Q56-only count in rank.json. |
| Did either endpoint improve? | [Results](results.json) · [Independent arithmetic](direct.json) · [Signed scores](signals.json) | Event-block uncertainty, all controls, return checks and retrospective phase diagnostics. The two score implementations share the same embeddings and candidate lists. |
| How sensitive are the conclusions? | [Workbook masses](stress.json) · [Aggregation order](reciprocal.json) · [Source tests](logic.json) | Exploratory controls. No parameter was chosen on this panel for deployment. |

The [plan commit](https://github.com/yubi-OS/yubiOS/commit/b0300c9e1cd300ff67fa2cefa7113a19cb095198) predates the vector comparison. The [proposal lock](https://github.com/yubi-OS/yubiOS/commit/ba8dd5bf4394c98c4f7f59286529239fcdf68ca7) and [decision lock](https://github.com/yubi-OS/yubiOS/commit/f57c782c200d71410dcd90c35953d7f2cef9ad10) preserve the scoring sequence. Labels were available in the panel for auditing. The [scoring path](../../../../tools/rbf-field/powers_read.py) reads the observation records and geometry. The [evaluation path](../../../../tools/rbf-field/powers_results.py) joins labels and computes grouped outcomes.

## Offline replay

From the repository root with the workbook and the Q56, Q58 and Nexus assets present, use Python 3.12, NumPy 2.3.5 and CPU PyTorch 2.10.0. The capture used Python 3.12.16. No API credentials are needed.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/powers_replay.py
python -B -m unittest discover -s tools/rbf-field -p 'test_powers*.py'
```

The [compact replay](../../../../tools/rbf-field/powers_replay.py) recomputes workbook identities, paths, class mass, prefix checks, decisions, phase and logic. It scores the archived return strings. It takes the saved Gram matrices, chart, fitted offsets and decoded strings as inputs.

The separate private archive `ssm-powers-inputs.zip` has SHA-256 `956aab6d18437ba986e7a627047fdd19efad1a009db4bdb1fc25141b4ebd9716`. It contains float32 batches, reference inputs and model weights. Extract outside the checkout, verify `SHA256SUMS` there, then run the following from the repository root.

```bash
python -B tools/rbf-field/powers_replay.py --private /path/to/extracted/directory
```

This route also regenerates the proposals, offsets, geometry, winners, return decisions and reference fit, checks the input receipts and reruns the [independent Euclidean calculation](../../../../tools/rbf-field/powers_direct.py). It reuses the captured Cloudflare outputs. Exact byte checks can depend on the numerical backend. Earlier caches used only to construct the historical exclusion list are outside the archive. The later Q14–16 comparison uses the same compact geometry and runs with the current checkout.
