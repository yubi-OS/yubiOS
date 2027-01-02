# Q60 diagnostic folds

These 132 matrices contain 2,277,376 numeric values from the [Q60 resumed run](../weights/README.md#q60-acquisition-differences). They include centering, axes and weights for overlapping refits. Use these to inspect individual splits. Combining them would leak the held-out rows.

From the repository root, after installing the research dependencies, run

```bash
python tools/rbf-field/check_recovery.py --folds /tmp/q60-folds.npz
```

This verifies all four parts, the full NPZ digest and the shape and little-endian SHA-256 of each [individual matrix](../weights/q60-folds.json). The destination must be new. Omit the option for verification without writing. The [numerical refit](../weights/README.md#replay) independently recreates them using the surviving observations.
