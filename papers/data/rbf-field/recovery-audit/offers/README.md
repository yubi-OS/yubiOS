# Ordered candidate scores from Q64 through Q66

[Array index and fingerprints](index.json) · [Exporter](../../../../../tools/rbf-field/recover_offers.py) · [Stream preparation](../../../../../tools/rbf-field/prepare_recovered_offers.py) · [Later trial scores](../../q66c/trial/README.md#cosine-differences)

The 27 NPZ files preserve **1,250,590 cosine offsets** across 44,512 menus, including 871 empty menus. There are 457,943 recorded choices across readers. The same event may appear in several conditions. Cosines were recalculated in float64 from the archived float32 observations. An offset compares two forward similarities. A learned selector can choose a lower cosine.

## Read without the original observations

From the checkout root run `python tools/rbf-field/recover_offers.py --check`. This validates the file set, digests, menu boundaries, positions, offsets and recovered cosine ranges. For a nonempty menu, the following example reconstructs every score and caption in order.

```python
import numpy as np
with np.load("papers/data/rbf-field/recovery-audit/offers/q65e.npz", allow_pickle=False) as z:
    i = np.flatnonzero(np.diff(z["ptr"]))[0]
    start, end = z["ptr"][i:i+2]
    scores = z["first"][i] + z["delta"][start:end]
    captions = [s.decode() for s in z["caption"][z["offer"][start:end]]]
    for arm, j in zip(z["arm"], z["pick"][i], strict=True):
        print(arm, (captions[j], scores[j]) if j >= 0 else None)
```

Subtract two offsets in the same menu to get the pairwise cosine difference. The first offset is zero. An empty menu has no offset and its first-score placeholder is zero. Picks are local and zero-based. A value of −1 means no recorded choice. The commitment and evidence panels preserve menus only. Row identifiers are the 32 SHA-256 bytes for the source query text. Q64 almost, Q64 removed and Q64b matched keep the **original** row identifier when the query changes against a fixed menu. Ordered float32 hashes distinguish those inputs.

The Q65b historical cache lacked 28,831 proposed positions. Its file retains available captions in original order and remaps each pick into the shorter menu. There are no substituted scores. Its 4,098 picks were cross-checked against the original caption IDs. Treat it separately from the full Q65b trial.

## Numerical regeneration

The [public guide](../../REPLAY-INPUTS.md) defines the restored input and weight directories. Regenerating all panels also needs the older study ZIPs in one directory. These include the Q64 and Q64b studies, Q65 and guarded, Q65b and diagnostic, Q65c with confirmation, final, commitment and evidence, and Q65d with confirmation, recovery and validation. Names use the form `ssm-q65c-final-inputs.zip`. The [index](index.json) identifies the input hashes. Q65b and Q65e undated use regenerated streams checked against their published choices. Use an empty scratch directory outside the checkout.

```bash
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
python -B "$t/prepare_recovered_offers.py" "$kits" "$base" "$scratch/streams"
python -B "$t/recover_offers.py" --archive "$kits" --base "$base" --weights "$weights" \
  --scratch "$scratch/streams" --dest "$scratch/offsets"
diff -qr --exclude=README.md papers/data/rbf-field/recovery-audit/offers "$scratch/offsets"
```

Two runs produced identical files in the recovery environment. The numerical path checks an independent scalar product in every nonempty menu. A different BLAS implementation can change low-order bits. Keep any regeneration distinct from the archived export.
