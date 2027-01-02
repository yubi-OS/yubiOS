# Q22–23 · A field-by-field reviewer for iD presets

Use this experimental reviewer for the seven preset families in the [study](../../papers/data/rbf-field/expansion/REPORT.md). It estimates the family from a name, requests individual fields and can reconsider all families. It does not label live map objects or modify the map. The fixed and directional policies are both available for comparison. Keep the final decision under human review.

## Run the archived experiment offline

Use Python 3.10+ with NumPy and SciPy. Run in the repository or extracted bundle root. No credentials, GPU, remote inference or network are required for replay.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/expansion.py --fit
python tools/rbf-field/check-expansion.py
python tools/rbf-field/expansion_study.py --out replay22
```

Use a new output directory. Open replay22/audit.html locally. Switch panels and select a preset or tile. The two groups of 306 readings in readings.json share the same observations. results.json stores the primary contrasts, one-sided tests, nulls and supplementary slices. Family arrays give total, correct before expansion and correct after. Each flag table contains [wrong, correct] for flagged then unflagged rows. The cost null counts fixed minus directional checks.

## Ask one question at a time

For an offline example, create a request from the saved BGE-M3 CLS vector for Shower. Only the vector enters the policy.

```sh
PYTHONPATH=tools/rbf-field python - <<'PY'
from pathlib import Path
import expansion as e
_, splits = e.load()
test = splits["test"]
i = test["names"].tolist().index("Shower")
e.q.write(Path("case.json"), dict(vector=test["x"][i].tolist(),policy="directional",primary={},reserve={}))
PY
python tools/rbf-field/expansion.py --request case.json
```

The reviewer requests address. Use the indicated source array and exact identifiers in any_of. Read the compiled preset. Supply true if any identifier is present, false for a verified absence, and leave an unknown field omitted. Retain previous answers and rerun after each reply. In this example supply primary address false, primary traffic false, reserve point true and reserve level true, in order. The initial decision is natural. The expanded decision is amenity.

For another case replace vector with 1,024 finite nonzero-vector coordinates from the same CLS model on the preset name alone. Choose fixed or directional and start with empty reply maps. Do not supply a tag path or gold label. Each final review includes the original interval, the class mass under the auxiliary model and the fields actually read. The interval applies only to the original four. If evidence is missing, leave the request open.

## Provenance and limits

The [iD tagging schema source](https://github.com/openstreetmap/id-tagging-schema/tree/3a72fdcfdaa1fab572a4c750f0ef902bd9ee45f8) is distributed under ISC. Keep the [notice](../../papers/data/rbf-field/expansion/LICENSE.md) with adapted data. Run expansion_input.py with a checkout at that revision and a new JSON path to reproduce the input. Compare its bytes with papers/data/rbf-field/expansion/presets.json. Each row contains the source key, display name, split, primary bits and reserve bits. The key provides the family for reference, development or scoring only. The exact embedded inputs are the display names in order then the 16 primary prompts, sent in groups of five to Cloudflare Workers AI @cf/baai/bge-m3. The receipt binds the input order, source bytes and raw little-endian float32 vectors. Repeat inference may drift.

This package is a subset of [PR #342](https://github.com/yubi-OS/yubiOS/pull/342). Full repository links may require the checkout.
