# SSM model weights

[Data flow](../DATAFLOW.md) · [Checkpoint manifest](manifest.json) · [Q64b results](../q64b/README.md) · [Installer](../../../../tools/rbf-field/ssm_weights.py)

This release adds 48 checkpoints to the existing Q64 router and Q64b polarity model on [PR 342](https://github.com/yubi-OS/yubiOS/pull/342). The 50 distinct entries include operational readers, historical controls and text-only fits. With this kit and the checked-out models, [Q65e](../DATAFLOW.md#q65e-default) is the default for feedback and source events. Pin `--selector q56` for the old nine-offer vector reader or `events --q61` for its source path. No benchmark thresholds or answers changed.

## Install offline

Run from the repository root with Python 3.12 and NumPy 2.3.5. Choose a new output directory. The installer checks the files before making the directory available. It assembles the two parts of each large file, restores historical filename aliases and includes the existing Q64b sign checkpoint.

```bash
python -B tools/rbf-field/ssm_weights.py --install "$HOME/ssm-weights"
```

The top level supplies the [SSM CLI](../../../../tools/rbf-field/ssm.py) with the decoder, generator, judge, direction and later selectors. Research controls live under `archive/`. The Q64 reader continues to load [router.json](../q64/router.json) from the checkout. The source readers continue to fit from their documented examples. The exported source heads support independent verification.

For an existing 1,024-coordinate float32 BGE-M3 CLS input and matching private feedback cache, run the following command with the usual SSM dependencies installed.

```bash
python -B tools/rbf-field/ssm.py decode query.f32 \
  --weights "$HOME/ssm-weights" --cache cache.json
```

For an offline example with a complete cache, see [Q65e inference](../q65e/README.md#inference). A nine-offer cache needs `--selector q65e-nine` or `--selector q56`. Use `--selector q64b` to reproduce the earlier Q64b example.

The Q63 through Q64b numerical replays check the exact inventory of NumPy files. For those tests, use `--install /path/to/new/weights --replay-layout` to create the narrow directory. It contains the eight Q63 NumPy checkpoints and Q64b sign JSON. Supply the separately held inputs following the [replay guide](../q64b/README.md#reproduce). The full installer and the narrow installer both verify the same release.

## What the checks establish

Run the public checks with NumPy, SciPy, CPU PyTorch and pytest. The first command checks release hashes, shapes for Q53, original file and coefficient receipts where available, and rejects unsafe NumPy object arrays. The tests load all selectors, reject corrupt inputs and replay the source heads against public results.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/ssm_weights.py
python -B -m pytest -q tools/rbf-field/test_ssm_weights.py tools/rbf-field/test_ssm_source_weights.py
```

The manifest records a SHA-256 and byte count for each assembled checkpoint. Each receipt gives a path relative to the parent directory and, after `#`, the JSON keys separated by slashes.

| Evidence | Files | Comparison with the frozen study |
|---|---:|---|
| `file` | 36 | Byte-for-byte match with the original SHA-256. Includes the two previously released files. |
| `arrays` | 5 | Q61 and Q62 originally recorded ordered coefficient digests. The exports reproduce those digests, including named scope features. |
| `layers` | 6 | Q53 full fit and five folds. The public copies contain the trained layers and calibration scalars only. Restoring the input statistics privately reproduced all six original file hashes. |
| `decisions` | 3 | Q62b identity, Q63 identity and Q64b binding had no original file digest. Reloaded parameters matched deterministic refits and the original evaluations. |

The historical Q53 controls require training statistics for standalone inference. The deployed hybrid judge already includes its fitted normalization. To recheck the six controls with the extracted private Q53 replay, use the following command. It computes the original means and scales on the training rows of each split and compares the reconstructed archives in memory. It leaves the input directory unchanged.

```bash
python -B tools/rbf-field/ssm_weights.py --q53-inputs /path/to/extracted/ssm-q53-replay
```

## Verification against the original results

These are replays of the frozen experiments at [the preceding revision](https://github.com/yubi-OS/yubiOS/commit/d0c6a850812c43cb5c6339bcd41dd1c66986e560). They measure reproducibility. They provide no additional held-out evidence for promoting a reader. The numerical checks used NumPy 2.3.5, SciPy 1.17.0 and CPU PyTorch. Exact Q53 training replay used the recorded PyTorch 2.9.1 after a 2.10.0 run differed in its fit receipt. The later Q60 through Q64b replays used 2.10.0.

| Stage | Observed replay |
|---|---|
| [Q49 maps and Q50](../q50/frozen.json) | The stored Q49 maps matched their digest. The Q50 voice fit reproduced every coefficient. Frozen votes, schedules, delivery and geometry matched. Q49 training and Q50 null searches were outside this replay. |
| [Q51](../q51/manifest.json), [Q51b](../q51b/stageFit.json), [Q52](../q52/fit.json) | All 229 Q51 blocks and 288 Q51b schedules matched. Q51b reproduced 1,101 re-embeddings. Both Q52 fits matched, with 192 blocks, 703 return messages, ten views and both policies. |
| [Q53](../q53/fit.json) and [Q54](../q54/fit.json) | Six Q53 refits reproduced probabilities, labels, retrieval and readback. Q54 reproduced 2,268 score vectors, 192 feedback selections and 398 judgments. Direct and shuffled decoder outputs each matched all 1,032 archived predictions. Exact source recovery remained 178 and zero. |
| [Q55b and Q56](../q56/history.json) | The installed generator reproduced 592 ordered lists with 5,137 candidates. Q56 repeated 89/96 directions and 85/96 complete facts, then 88/96 and 80/96 on independent data. |
| [Q57](../q57/seal.json) through Q58 validation | One shared 60-coefficient fit matched all three seals. All 44 replay checks and 27 private traces matched. |
| [Q59](../q59/full/cycle-lock.json) | All 1,024 focus and linear choices matched, with the same 512 acquisition orders. |
| [Q60](../q60/model.json) and [validation](../q60/validation/fit.json) | All 9,216 recollection choices and 18,432 validation choices matched. Relative to the first acquisition, three arms changed wording on one report without changing its frame. Two grid controls each changed one frame. The replica had no differences. |
| [Q61](../q61/audit.json) | Learned boundaries matched on 704 main and 128 modifier reports. Scope matched on 56 holdouts. The two-slot model matched 1,408 candidate lists and Q56 selections. |
| [Q62](../q62/audit.json) through [Q64](../q64/results.json) | Numerical replays passed, including Q62b and the Q63 predicate controls. The source exports reproduced 672 Q62 cuts, Q62b identity counts, 48 development and 72 Q63 identity probes, and 1,672 Q64 cuts. Q64 still failed its primary criterion. |
| [Q64b](../q64b/results.json) | The installed replay kit reproduced the vector pass, both replications and the source failure. The source export matched the trace digest for 1,872 reports and all 40 stress cases. Both offline CLI examples matched the private kit byte for byte. |

## Privacy boundary

The repository receives learned parameters, small feature dictionaries, token vocabularies and fitted aggregate statistics. Raw input vectors, example banks, feedback caches, training corpora and private replay bundles stay outside this release. The six Q53 controls omit all input means and scales.

The final check compared 11,363 candidate slices of length 1,024 against 441,372 distinct archived float32 rows, both directly and after unit normalization. No candidate matched. The same check detected the three excluded Q52 and Q53 vector fixtures. This checks for copied rows. It gives no guarantee against learning information about training examples from a trained model.
