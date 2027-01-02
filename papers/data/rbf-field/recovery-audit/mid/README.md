# Q47–Q52 recovered margins and coefficients

[The catalogue](catalogue.json) identifies the 16 original ZIPs by SHA-256, lists every array and shape, and maps 20 archived binary weight files to byte-identical public copies. This is a historical replay. No new examples or replacement embeddings were collected.

The 16 NPZs contain **3,044,442 score contrasts and gaps**, **1,024 diagonal coefficients**, 168,192 Q51b component values and 7,200 source row and block indices. These are scalar counts. Several readers score the same input. The three original planning ZIPs are additional artifacts.

## Reading the arrays

All NPZ entries use little-endian float64 with no object arrays. Rows retain the original block and query order. Where a third event dimension appears, column `e` compares local directed slot `2e` against `2e+1`, in that order. A positive margin favors the first orientation. A difference alone cannot identify the winning event across columns. Read the corresponding original decision record for the winning event, ties, and abstentions.

- **Q47** · [probe.npz](probe.npz) holds the diagonal ridge coefficients recomputed by `q47_freeze.diagonal` from the first six Q46 fit blocks. [q47.npz](q47.npz) contains 42 blocks. The six extra return sets are blocks 36–41. The probe column is the bilinear score at the mean reader's selected event. [nearest.npz](nearest.npz) covers the 72 validation blocks. Nearest and mean scores divide the stored model scale by 100 to recover cosine gaps. Native and phase are logit differences. Replay checks the original selections, validation purchase ordering and readbacks.
- **Q48** · [q48.npz](q48.npz) covers held-out blocks 18–53. All six readers' winners agree with the archived predictions. Nearest and voice-routed scores use cosine differences. Scalar uses the lens weighting and signed uses the fitted combination. [order.npz](order.npz) stores 720 rows per construction. Each row lists block, row indices a, b, c and d in `order_check.parse` cell order, then a·c − a·d, b·d − b·c, 1 − a·b and 1 − c·d for unit vectors. These reproduce the negative counts and odd energy fractions.
- **Q49 and Q50** · [q49.npz](q49.npz), [axis.npz](axis.npz) and [q50.npz](q50.npz) preserve margins from digest-checked vote and call files. The original sign, tie and slot conventions agree throughout. Q49 prefixes a, b and m are primary, transfer and message rows. Q50's original `cal.power` entry ended in −320. The checked-in correction ends in zero. All other model entries agree and every archived power margin is zero.
- **Design checks** · [axis-design.npz](axis-design.npz) reconstructs neutral and expanded cosine gaps before and after the lens, plus six signed Walsh scores per panel. Hits and pair counts match the two planning checks. [ssm-circle-check.zip](ssm-circle-check.zip) includes the 1,024-coordinate reference pole and leave-one-block-out choices. [SSM-Q50-check.zip](SSM-Q50-check.zip) retains the variance and product checks. [SSM-Q51-check.zip](SSM-Q51-check.zip) retains the historical score tables, reference projections, queue and ontology checks. The five original analyses reproduced their packaged JSON results on this host.
- **Q50 validations** · [coverage.npz](coverage.npz) stores the two signed proposal margins, unsigned top-two receiver gap and five neutral pair contrasts. [readback.npz](readback.npz) stores the gated proposal margin and ten receiver score differences. The centered reader assigns both slots of unselected events a common sentinel. Their zero differences reflect unavailable comparisons. Replay checks receiver scores or cosines against the original vectors and the decisions against saved choices.
- **Q51 through Q52** · [q51.npz](q51.npz), [q51b-proposal.npz](q51b-proposal.npz), [q51b.npz](q51b.npz) and [q52.npz](q52.npz) preserve the blind records' signed scores from 229, 288 and 192 blocks respectively. Q51b's common proposal arms are in the separate proposal file. Its four axis columns are order sign, bias-corrected voice, subject position and subject bias. All saved margins were recomputed with absolute tolerance 1e−10. Q52 return margins were reconstructed against the archived choices. [kit.npz](kit.npz) adds five recomputed scores for each of 32 demo queries after checking the kit's internal hashes, reader weights, nearest and selector decisions.

## Verification

From the repository root, run the offline check with Python 3.12 and NumPy.

```sh
python tools/rbf-field/recover_mid.py
```

The check validates the 19 released artifacts, array inventory, finite values and already published binary weights. A truncated NPZ and a modified source ZIP were separately rejected during testing.

For a full numerical rebuild, place the 16 ZIPs named in the catalogue in one directory. The original raw input archives are separate dependencies. The [recovery code](../../../../../tools/rbf-field/recover_mid.py) reads data from them and executes the repository readers. It does not execute archived Python code. Use the repository's scientific dependencies. This replay used Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python tools/rbf-field/recover_mid.py \
  --inputs /path/to/archives --output /tmp/ssm-mid
cmp papers/data/rbf-field/recovery-audit/mid/catalogue.json /tmp/ssm-mid/catalogue.json
```

Different BLAS or compression libraries can change final bytes. Compare numeric arrays and original decisions when reviewing a rebuild in a different environment.
