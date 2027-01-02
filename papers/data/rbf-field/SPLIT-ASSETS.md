# Public SSM replay assets

[Review inventory](review-payload.json) · [Part checksums](SPLIT-ASSETS.sha256) · [Loader](../../../tools/rbf-field/replay_split.py) · [Install weights](weights/README.md) · [Q65e replay](q65e/README.md)

## Before following earlier guides

Older instructions assume the split files are present in the checkout. In a fresh checkout run `python tools/rbf-field/replay_split.py` from the repository root before following those steps. Use the commands below to prepare an offline copy.

## What changed

The [review snapshot](https://github.com/yubi-OS/yubiOS/tree/df915135d879c30be1b2181e983e87941dd39edf/papers/data/rbf-field) contains the published Q65e ZIPs and two split checkpoints. Restore their 21 parts on demand to their original paths. These four archives account for **160,408,421 bytes** in the reviewed tree.

| Assembled file | Parts | Bytes | Consumer |
| --- | ---: | ---: | --- |
| `ssm-q65e-inputs.zip` | 00–08 | 68,722,291 | Q65e primary reproduction and CLI example, Q66 switch tests |
| `ssm-q65e-undated.zip` | 00–07 | 62,724,171 | Date removal and Q66b/Q66c preservation controls |
| `language.npz` | 00–01 | 12,878,572 | SSM weight installation and language generation |
| `archive/q61/q61-slots.npz` | 00–01 | 16,083,387 | Q61 slot reader and standard weight verification |

The primary ZIP includes `part-08`. Omitting it invalidates the archive. The two input kits together account for 131,446,462 bytes and the split weights for 28,961,959 bytes.

The 41 standalone NPZs (31,413,885 bytes) remain in the checkout for directly loaded study and model parameters, including the decoder. Eight JSON files of at least one million bytes (13,667,874 bytes) remain reviewable alongside their studies. These include candidate menus, transport scores, ordered cosine differences and delivery traces. No new private inputs are needed for the public checks.

The [Git object audit](../../../tools/rbf-field/audit_payload.py) counted 283,968,808 bytes across the 2,838 changed paths at review time. Removing the parts from that set leaves 123,560,387 bytes before new code and documentation. The 4,100 distinct new historical blobs from the 855 reviewed commits still contain 472,159,551 uncompressed bytes. Those objects remain reachable through the PR history. Actual clone traffic depends on history depth, filters and compression.

## Reproduce

Run from the repository root. The loader downloads only missing parts from the pinned commit. To install weights without the Q65e ZIPs, add `--weights-only` to both Python commands and omit the full-manifest check.

```bash
python -B tools/rbf-field/replay_split.py
python -B tools/rbf-field/replay_split.py --check
sha256sum -c papers/data/rbf-field/SPLIT-ASSETS.sha256
```

The loader checks each part against its repository-relative SHA-256 entry before writing it. It also checks ordered concatenation against the original [input checksums](q65e/inputs/SHA256SUMS) and [weight manifest](weights/manifest.json). Existing corrupt files, additional fragments and symlinks cause an error. Inspect the named file, move a damaged copy aside and rerun to fetch only the missing part. The offline check never downloads files.

For a disconnected machine, prepare a mirror on a connected machine with the first command below. Transfer the resulting directory, retaining the relative paths, then run the other commands in the destination checkout. An intact checkout of the pinned revision also works as the mirror.

```bash
python -B tools/rbf-field/replay_split.py --dest /path/to/mirror
python -B tools/rbf-field/replay_split.py --source /path/to/mirror
python -B tools/rbf-field/replay_split.py --check
```

This loader is independent of [the original 124 assets](ASSETS.sha256), which still use `python -B tools/rbf-field/replay_assets.py`. The split parts are ignored after restoration, and the weight installer remains offline.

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
