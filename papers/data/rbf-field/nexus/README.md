# Nexus validation alongside Q58

[Data flow](../DATAFLOW.md#nexus-validation) · [Mathematics](../MATH.md#nexus-validation) · [Frozen plan](PLAN.md) · [Code](../../../../tools/rbf-field/nexus_replay.py)

**The reversal replicated.** All 352 terminal signs depend on the prior on the original eight-to-one lists. The two opposite answers score 269 and 83 correct. The frozen Q56 reader recovers 314 directions and 292 whole facts. Reader errors remain positively associated in both panels. No production setting changed. Q59 remains paused.

## What was held fixed

The retrospective Nexus review used Q56 validation. This test used the Q56 weights, Q55b generator, Cloudflare `@cf/baai/bge-m3` with CLS pooling and all 1,024 coordinates. The [plan and generated inputs](https://github.com/yubi-OS/yubiOS/commit/aa97af94d627127d2d54e93c6bfa63fb0210e6a0) preceded the vector run. The [list commitment](https://github.com/yubi-OS/yubiOS/commit/b49354c6fb974768ac88520de8345ec5084df2db) preceded candidate feedback. The [sealed readout](https://github.com/yubi-OS/yubiOS/commit/4222e0065528ce0bf1e575f413a4bfa9b8aed218) records pre-join decisions and the direct geometry audit. The scoring join uses the SHA-256 of exact input text. Labels appear in the authored fixture. The blind inference functions receive only the text inventories, embeddings and frozen checkpoints. This is an independent data replication within one model and vocabulary.

| Stage | Artifact | Audit question |
|---|---|---|
| Inputs | [Panel](panel.json), [overlap scan](panel-audit.json) | Which texts, event combinations and name pairs recur? |
| Acquisition | [Lists](lists.json), [rank](rank.json) | Did the before-and-after requests use the same proposals and weights? |
| Geometry | [Capture](capture.json), [observations](observations.json), [upper triangles](geometry.npz) | Can the field be recomputed without raw vectors? |
| Independent computation | [Native](direct.json), [stereographic projection](projection.json) | Do Euclidean and inner-product implementations agree? |
| Outcomes | [Joined rows](rows.json), [field](field.json), [agreement](agreement.json) | Which signs survive by panel, step count and weighting? |
| Additional analysis | [Controls](controls.json) | What changes under fixed source scores, by grammar and by reader pair? |
| Premises | [Source-only truth table](logic.json), [independent construction](../../../../tools/rbf-field/nexus_logic.py) | Is each claim possible in the scoped worlds? |
| Return | [Selected](selected.json), [re-encoded and decoded](received.json), [receipt](return-lock.json), [delivery](delivery.json) | Did the fact survive and was it correct? |

The unweighted geometric concentration uses the eight original keys sharing the initial direction. Measured posterior role mass and the posterior vector mean have different definitions. The unqualified repairs and harms for each arm in `field.json` compare against frozen Q56. In `controls.json` a change compares a rule to itself at lens power 1. The residual rearrangement, the reader-pair shares, subgroup counts, paired rule intervals and combined lens votes are exploratory. Intervals are descriptive and unadjusted across comparisons. The 64 name pairs repeat across panels. Combining denominators below reports workload only.

## Offline replay

Use Python 3.12, NumPy 2.3.5 and PyTorch 2.10 CPU. From the repository root run

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/nexus_replay.py
python -B -m unittest discover -s tools/rbf-field -p 'test_nexus*.py'
```

The replay regenerates the authored panel, checks seals and Gram validity, recomputes choices, score gaps, frame correctness and role bits from the stored observations, checks the selected and received captions, reruns the 10,000 block draws, field and controls, and compares Q58 with the independent truth table. It checks the recorded full-coordinate native endpoints. The signed role offset and individual learned reader choices are observations in this replay. Reconstructing the encoder responses, learned decisions or explicit stereographic projection from scratch requires the private capture. The historical scan additionally used older caches. The public panel generator records the chosen offsets for reproducibility without those caches.

`geometry.npz` stores the symmetric 16 by 16 matrices in NumPy upper-triangle order, with no object arrays. In each matrix 0 is the query, 1 through 9 are original options, 10 through 14 are extra swaps of 2, 3, 4, 5 and 9, and 15 is the normalized Q56 training mean. Index 6 swaps 1. Original option numbers in the JSON start at zero. `primary` identifies the 96 prose reports and `factor` the 256 grammar reports. The bit is one for an alphabetically earlier actor. In the field a positive sign means the opposite of option zero irrespective of alphabetical order. A correct direction can have another field wrong.

### Full private replay

The separately saved `ssm-nexus-validation-replay.zip` contains cached little-endian float32 batches, proposals, original picks, weights, code and checksum inventory. Its SHA-256 is `9d2eac0722216c51eed07dce4599cf17a0540ffa9bd8a65a8c3858d68849baea`. From the extracted root, with the same single-thread settings, run

```bash
sha256sum -c SHA256SUMS
python -B tools/rbf-field/nexus_raw.py raw weights
```

This regenerates the input order, proposals, mirrored strings, ranking, return prompts, regenerated selections and geometry from the cached responses in a temporary directory. The original raw run used Python 3.12.16. Byte-level locks can detect changes in numerical backends. The compact comparison uses absolute and relative tolerances of 1e-10. The archive was tested from a clean extraction. No API credentials or vector batches are required for the public replay.
