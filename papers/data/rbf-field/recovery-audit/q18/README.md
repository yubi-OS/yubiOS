# Q18 follow-up · What limits the choice of ontology family?

[Plan fixed before this rerun](https://github.com/yubi-OS/yubiOS/commit/6a25e73dffa3d903aeae548e94bcc6e63949e2de) · [Original Q18](../../selection/REPORT.md) · [Scores](summary.json) · [Per-row choices](decisions.json) · [Model](model.json) · [Replay](../../../../../tools/rbf-field/q18_recheck.py)

**The original switch could never meet its paired gain requirement on these inputs.** Of 94 native errors on 220 sparse property descriptions, the powered RBF offered a correct alternative once. Even a perfect switch would repair one and harm none, giving a two-sided exact paired p-value of 1. None of the 44 native errors on 254 definitions had a correct alternative. The original negative result stands.

We extended the menu with the closest native reference and a plurality vote among the closest nine. The right family became available on an additional 43 property sets and 32 definitions. The new shared score selected 17 and 24 of those, respectively. Expanding the menu improved the score on both old panels, but the primary property-set comparison against native missed the planned significance threshold.

| Decision | Properties correct /220 | Repairs / harms vs native | Definitions correct /254 | Repairs / harms vs native |
|---|---:|---:|---:|---:|
| Native RBF | 126 | 0 / 0 | 210 | 0 / 0 |
| Powered RBF | 107 | 1 / 20 | 207 | 0 / 3 |
| Q18 spectral switch | 117 | 1 / 10 | 209 | 0 / 1 |
| Nearest native reference | 136 | 31 / 21 | 216 | 27 / 21 |
| Native nine-neighbor plurality | 140 | 27 / 13 | 212 | 21 / 19 |
| Shared score on original two choices | 122 | 1 / 5 | 209 | 0 / 1 |
| Shared score on expanded menu | **134** | 18 / 10 | **220** | 24 / 14 |
| Shared score on all six families | 133 | 18 / 11 | 220 | 24 / 14 |
| Best available original choice given truth | 127 | 1 / 0 | 210 | 0 / 0 |
| Best available expanded choice given truth | 170 | 44 / 0 | 242 | 32 / 0 |

The primary two-sided paired comparison against native gave p = 0.185 on property sets and p = 0.143 on definitions. The plurality control alone reached p = 0.0385 on property sets before any adjustment for multiple comparisons. Both panels were already studied. Related property sets may share errors, and each method uses the same reference bank. These are descriptive comparisons. No default changed. Future experiments should test the simple local vote independently and retain both the menu ceiling and actual selection on each domain.

## Learning and replay

The six inputs for each family are native and powered normalized RBF scores, its closest cosine in each chart and its proportions among the nine closest references in each chart. Q18's five SHA-256 term folds provide one out-of-fold training observation per reference. Each fold fits geometry from the other folds. After pooling those observations we standardized features across rows and families and fitted six shared weights by minimizing summed softmax loss plus five times their squared norm. There are no per-family intercepts. Scoring uses only the 404 labeled reference vectors, the learned coefficients and the individual query vector. The candidate sets are compared using identical logits. This tests S2–S4 and S11–S13 family recognition, with no claim about decoded text.

From the repository root with the [research dependencies](../../../../../.github/lean/requirements-research.txt) and the [original reference bank](../../width/bge-m3-bank.zip) restored, run

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
(cd papers/data/rbf-field/recovery-audit/q18 && sha256sum --strict -c SHA256SUMS)
python -B tools/rbf-field/check-selection.py
python -B tools/rbf-field/q18_recheck.py
```

The checker refits the score, checks the original counts and new decisions, verifies tie handling and compares six single-query runs with their batch counterparts. It recomputes every cosine difference by a second inner-product implementation. To write a separate set of files pass `--output` with a new directory. Continuous features, weights and logits use numerical tolerances. All decisions and counts must match exactly.

The three NumPy archives contain **643,896 float64 differences**. Each value is the query's cosine with the indicated reference minus its maximum reference cosine in that chart. The largest element is zero. Stored values are scalar score differences. The six learned weights are in [model.json](model.json).

- [fold-cosine.npz](fold-cosine.npz) holds 260,904 differences. For key `foldN_native` or `foldN_powered`, select the model's terms in fold N as rows and all terms outside it as columns, preserving archive order.
- [field-cosine.npz](field-cosine.npz) has 205,232 differences across 254 definitions. [properties-cosine.npz](properties-cosine.npz) has 177,760 across 220 property sets. Each archive contains two arrays named for the panel and chart. Rows follow the panel's IDs in [decisions.json](decisions.json). Columns follow all 404 terms in [model.json](model.json). Logits use the model's alphabetic family order.
