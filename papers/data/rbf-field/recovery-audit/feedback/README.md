# Historical feedback cosines, Q53–Q63

[Offline verifier and exporter](../../../../../tools/rbf-field/recover_feedback.py) · [Tests](../../../../../tools/rbf-field/tests/test_recover_feedback.py) · [Checksums](SHA256SUMS)

Across 50 panels and 38,570 menu rows, 45,078 cosine values survive directly and 567,719 were recalculated from the captured vectors. The 612,797 positions include first options, repeated controls, alternative surfaces and overlapping retrieval matrices. These counts measure coverage of the recovery. They do not count independent examples or fresh accuracy trials.

| Index and array file | Rows | Cosines | Q56 scores | Scope |
| --- | ---: | ---: | ---: | --- |
| [Early](early.json) · [NPZ](early.npz) | 3,984 | 164,833 | 0 | Q53 search, top three, claim readback and follow-up. Q54 beams and paired judgments. Q55 comparisons, Q56 history, new and mirror menus. |
| [Middle](middle.json) · [NPZ](middle.npz) | 11,858 | 84,436 | 62,646 | Q56 validation, Q57 including expansion, Q58 and validation, Nexus, Powers, Turn and Q59 including matched controls and mirrors. |
| [Q60](q60.json) · [NPZ](q60.npz) | 3,608 | 74,712 | 9,984 | Resumed primary and replica, grids, crop, background edit and readback. |
| [Q60 validation](q60-validation.json) · [NPZ](q60-validation.npz) | 2,304 | 29,952 | 29,952 | Separate 13-option comparison. |
| [Q61](q61.json) · [NPZ](q61.npz) | 3,732 | 33,588 | 33,588 | Original queries and learned event slots, return, modifiers. |
| [Q62](q62.json) · [NPZ](q62.npz) | 9,635 | 125,255 | 125,255 | Base, return, placement and modifier menus. |
| [Q63](q63.json) · [NPZ](q63.npz) | 3,449 | 100,021 | 83,520 | Base, order edits, span and selected-caption supplement. |

Each JSON gives menu order and provenance. For a panel named `p`, slice arrays from `p_offsets[i]` to `p_offsets[i+1]` exclusive. The two float64 arrays `p_cos` and `p_cos_delta` contain the cosines and each value **minus the first value of the row**. All first-option differences were formed during recovery. A positive value favors that alternative. To obtain the difference between two arbitrary options, subtract their deltas. The original list order matters. No gold labels determine the reference.

Where available, `p_score` and `p_score_delta` use the same convention for the [Q56 selector](../../../../../tools/rbf-field/q56v_mutex.py). On unanchored event menus the score adds 0.025 times the signed sender-minus-recipient evidence. A best cosine at least 0.9995 protects the cosine ranking. Scores can exceed one. The [archived gaps](archived-gaps.json) retain the original Q57, Q58, Q58 validation and Nexus score differences from the best reverse direction in 4,557 event rows. Entries are zero-based winner index, opposing index and gap in matching middle-panel order. Four non-events have null entries. The exporter verifies the opposed roles and the subtraction. The [Q56 validation choices](../../q56v/choices.json) already preserve their own gaps.

## Verification boundaries

- Archived cosines come from Q53 retrieval, Q56 validation and the four archived gap panels. The replay checks these against vectors within absolute tolerance `2e-12`. The other panels use restored inputs and the recorded menu or a regenerated menu checked against its seal. Q53 class probabilities do not represent cosine similarities. Q55 uses the preserved working files inside the Q56 kit.
- The [Q60 resumed comparison](../../q60/README.md) includes seven replacement batches. The original missing values remain unknown. The script checks the renewed receipts and Q56 choices. Later checks include the Q61 slot fit, Q62 menu and return indices and Q63 supplemental menu digest.
- Auxiliary comparisons such as Q57 expansion and mirror surfaces retain the first option for orientation. These records cover the menus listed above. They do not reconstruct every internal activation, alternative learned reader, or omitted trial. The export contains scalar evidence only and changes no runtime decisions.

## Replay

Run from the repository root. The first two commands require no input ZIPs. The last requires the 15 historical ZIPs named by the `zip_sha256` keys across the seven indexes, each wrapped as `ssm-<key>.zip`. The exporter verifies the digests before processing. It uses temporary directories and compares every output array exactly. Add `--out NEW_DIRECTORY` to keep the regenerated files. Different math libraries can cause numerical drift. The checked CPU environment used Python 3.12.16, NumPy 2.3.5 and PyTorch 2.9.1.

```sh
python tools/rbf-field/recover_feedback.py
PYTHONPATH=tools/rbf-field python -m pytest -q tools/rbf-field/tests/test_recover_feedback.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python tools/rbf-field/recover_feedback.py --zips /path/to/kits
```
