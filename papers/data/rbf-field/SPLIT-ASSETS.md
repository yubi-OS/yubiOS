# Public SSM replay assets

[Review inventory](review-payload.json) · [Part checksums](SPLIT-ASSETS.sha256) · [Loader](../../../tools/rbf-field/replay_split.py) · [Install weights](weights/README.md) · [Q65e replay](q65e/README.md)

## Branch-independent replay · OMN-269

A full checkout contains **145 inputs totaling 260,266,845 bytes**. The [124 historical files](ASSETS.sha256) occupy 99,858,424 bytes and the 21 split files occupy 160,408,421 bytes. [PINNED.md](../../../PINNED.md) identifies the original snapshots. Neither loader contacts GitHub. A shallow checkout of this revision is enough, even after a squash. Initial checkout and dependency installation need network access unless already available locally. Both Lean workflows verify the same historical files from their checkout. The SSM job also checks the parts and four concatenated digests before use.

| Assembled file | Parts | Bytes | Consumer |
| --- | ---: | ---: | --- |
| `ssm-q65e-inputs.zip` | 00–08 | 68,722,291 | Q65e primary reproduction and CLI example, Q66 switch tests |
| `ssm-q65e-undated.zip` | 00–07 | 62,724,171 | Date removal and Q66b/Q66c preservation controls |
| `language.npz` | 00–01 | 12,878,572 | SSM weight installation and language generation |
| `archive/q61/q61-slots.npz` | 00–01 | 16,083,387 | Q61 slot reader and standard weight verification |

The primary ZIP includes `part-08`. Omitting it invalidates the archive. The two input kits together account for 131,446,462 bytes and the split weights for 28,961,959 bytes.

## Verify or transfer

Run at the root of a complete checkout. Missing or damaged files must fail. Restore from a known-good copy or the current Git tree, then repeat both checks. The part loader also rejects extra fragments and verifies the assembled bytes against the [input checksums](q65e/inputs/SHA256SUMS) and [weight manifest](weights/manifest.json).

```bash
python -B tools/rbf-field/replay_assets.py --check
python -B tools/rbf-field/replay_split.py --check
```

To prepare a separate offline copy in an empty directory, run these commands with a new destination. The historical loader addresses the study directory. The split loader addresses the repository root.

```bash
dest=$(mktemp -d)
python -B tools/rbf-field/replay_assets.py --dest "$dest/papers/data/rbf-field"
python -B tools/rbf-field/replay_split.py --dest "$dest"
python -B tools/rbf-field/replay_assets.py --dest "$dest/papers/data/rbf-field" --check
python -B tools/rbf-field/replay_split.py --dest "$dest" --check
```

For older partial checkouts, `replay_assets.py --pack FILE` creates a verified portable archive for `--archive FILE`. Use `replay_split.py --source DIR` for an offline split mirror. Existing files are checked before reuse. The [payload study](REVIEW-PAYLOAD.md) and original migration checks below describe the earlier externalization.

## Migration checks

An empty download directory received all 21 parts from the public snapshot. A separate checkout export without those parts failed the offline check as expected. Restoring from the mirror and checking again verified 21 part hashes and all four assembled hashes. A repeated check fetched zero files. The installer verified 50 release checksums. The Q65e public aggregate replay reproduced 222 paired comparisons and six passing gates. That replay uses recorded outcomes. Separately, all 172 primary and 139 supplemental checksums inside the original ZIPs matched. Running the [Q65e default check](../../../tools/rbf-field/q65e_default_check.py) on the restored primary kit reproduced the complete menus and selected indices on all 1,635 routed single-fact inputs. Matching the choices measures reproducibility, including incorrect decisions.

With the [CPU dependencies](../../../.github/lean/requirements-research.txt), all 28 targeted tests passed in the restored export. They exercise the loader, installer, source weights, Q65e CLI and Q66 switch, including missing, reordered, unexpected and corrupt parts.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
python -B "$t/ssm_weights.py"
python -B "$t/q65d_replay.py" --q65e --fingerprints
python -B "$t/q65d_replay.py" --q65e
python -B -m pytest -q "$t"/test_ssm_split.py "$t"/test_ssm_weights.py \
  "$t"/test_ssm_source_weights.py "$t"/test_q65e_default.py "$t"/test_q66_switch.py
```
