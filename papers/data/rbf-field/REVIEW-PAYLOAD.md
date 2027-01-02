# PR 342 · What the replay files cost

[Inventory with path, bytes and SHA-256](review-payload.json) · [Recount from Git](../../../tools/rbf-field/audit_payload.py)

The later [recovery supplement](recovery-audit/README.md) adds 140 files totaling 168,957,930 bytes in its own directory, including a [139-entry digest list](recovery-audit/SHA256SUMS). This count covers the directory at [227a95e0](https://github.com/yubi-OS/yubiOS/commit/227a95e042630b77103b67fd8a9943767f140657). It excludes the tools, main documents and PDF. The inventory below still describes the originally reviewed revision.

The merge base was `1b1be364cb193708ff699e499d18ba3e0098f944`. The reviewed head was `df915135d879c30be1b2181e983e87941dd39edf`. From a clone containing that ancestry, run the following at the repository root.

```sh
python tools/rbf-field/audit_payload.py > /tmp/ssm-review-payload.json
cmp /tmp/ssm-review-payload.json papers/data/rbf-field/review-payload.json
```

| Changed files at the reviewed revision | Files | Bytes | Consumer and disposition |
|---|---:|---:|---|
| Q65e input ZIP parts | 17 | 131,446,462 | Public numerical and date-removal replays. Restore nine primary and eight undated parts before assembly. |
| Language and Q61 slot NPZ parts | 4 | 28,961,959 | The model installer and archived Q61 checks need two parts per model. Restore these before installation. |
| Standalone NPZ files | 41 | 31,413,885 | Keep directly available to the model installer, archived readers, geometry controls and cosine comparisons. These include scores as well as weights. |
| JSON of at least 1,000,000 bytes | 8 | 13,667,874 | Keep the public candidate, delivery, transport, ordering and replay records available for independent recounts. |
| Other files | 2,768 | 78,478,628 | Includes the complete contents of modified paths. |
| **Total** | **2,838** | **283,968,808** | **2,826 additions and 12 modifications** |

Removing only the 21 split parts subtracts 160,408,421 tracked bytes from this snapshot, leaving 123,560,387 before any other edits. A machine that restores all parts still needs those bytes. The complete Q66c delivery trace alone uses 4,670,674 bytes. The [ordered cosine differences](q66c/trial/README.md#cosine-differences) and return traces stay in the repository.

## History and storage

The 855 commits introduce 4,100 unique blobs totaling 472,159,551 bytes uncompressed, counted by reachability from the reviewed head minus the merge base. This includes older versions and deleted files. The changed-path total above counts each path once at the head. Neither measurement predicts the pack size or network transfer after compression. A forward deletion preserves the old commits and their blobs. The inventory uses Git objects so local hydration and untracked files cannot inflate either measure.
