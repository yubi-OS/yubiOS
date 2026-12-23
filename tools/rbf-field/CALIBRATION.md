# Q25 · Review the next evidence purchase

[Study and limits](../../papers/data/rbf-field/calibration/REPORT.md) · [Plan](../../papers/data/rbf-field/calibration/PLAN.md) · [Q24](RECOVERY.md) · [PR #342](https://github.com/yubi-OS/yubiOS/pull/342)

This is a research tool for the seven iD preset families in Q22–24. Keep the initial, free and suggested classes side by side. A score estimates net improvement per question. It is neither a calibrated probability nor a reason to override a human label. The full model missed both primary gates.

## Replay the study

Run from the repository or portable kit root using Python 3.10+ with NumPy and SciPy. The tested versions were Python 3.12.16 with NumPy 2.3.5 and SciPy 1.17.0. Use fresh directories. No credentials, model downloads or network requests are needed.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/check-calibration.py
python tools/rbf-field/calibration.py --freeze refit25
python tools/rbf-field/calibration_study.py --out replay25
python tools/rbf-field/calibration_controls.py > replay25/controls.json
```

Open `replay25/review.html` in a browser. The kit also includes a rendered copy. `--freeze` refits the slope vectors and emits first-queue locks for inspection. The study reads the committed model and verifies the first scores before evaluation. Tests compare a new fit and all reported statistics with the stored versions. The page reads the stored post-plan controls at generation time. The separate controls command regenerates those diagnostics.

## Review four items

Create an unanswered batch and run the reviewer.

```sh
PYTHONPATH=tools/rbf-field python - <<'PY'
from pathlib import Path
import calibration as c
_,_,_,sets = c.data()
items = [dict(id=str(i),vector=v.tolist(),primary={},reserve={})
         for i,v in enumerate(sets["terms"]["x"][:4])]
c.e.q.write(Path("batch.json"),dict(mode="full",steps=2,budget=4,items=items))
PY
python tools/rbf-field/calibration_request.py batch.json
```

For each `next_question`, check whether the compiled iD preset array named in `source` includes at least one identifier in `any_of`. Under that item's `primary` or `reserve` map, store the verified boolean keyed by `name`. Rerun with the same records in the same order and budget. A verified absence is false. Missing or null means unresolved. No labels or keys from the taxonomy should enter the batch. The final response shows the paid history and decisions. Consult the [resumption test](check-calibration.py) for a complete example with recorded answers.

- Supply 1–1,000 distinct string IDs, each with a finite nonzero BGE-M3 CLS vector of length 1,024. The primary directional panel asks at most four questions per record. A completion certificate can shorten it.
- Set `steps` to 1 for first offers (default) or 2 for conditional repricing. `budget` is required and counts only reserve fields. It can range from zero through `steps` times batch size. Zero still applies free reconsideration. A depleted positive-offer queue leaves any unused budget unspent.
- Choose `mode` from `raw` for Q24, `scalar` for gain and step, `information` for the fitted information-only ranking, or `full` (default). Every mode offers the same best remaining positive Q24 field in a given state. Each orders the records differently. To reproduce matched spending, even negative corrected priorities can be served. Stop manually before disclosure if a check is unwanted.
- `priority` is in predicted net correct decisions per question. `correction` is priority minus raw gain. The signed prediction can be negative. On equal priority the earlier batch row wins. Reordering inputs or changing replies can change the schedule.

## Audit a record

`readings.json` holds all eligible first checks in decreasing full-score order. `id` is the zero-based index in that view. For terms, `calibration/terms.json` maps this index to the original row of `recovery/nested.json` and the actual embedded string. The names view uses the original index directly. The displayed name is for human identification. Each nested row contains path, name, primary bits and reserve bits. Field order is defined in `expansion/presets.json`. The source data folders are under `papers/data/rbf-field/`.

`observed` is the change relative to the free decision. `actual_gap` and `predicted_gap` both subtract Q24's raw gain. `information_nats` is in separate units. A record outside the purchased queue can still have a measured counterfactual in the archive because the compiled answers are available offline.

For source reconstruction use `python tools/rbf-field/calibration_input.py PATH_TO_ID_CHECKOUT fresh.json` at the [pinned revision](https://github.com/openstreetmap/id-tagging-schema/tree/3a72fdcfdaa1fab572a4c750f0ef902bd9ee45f8). Compare the manifest with `terms.json`. The archived embeddings were obtained from Cloudflare Workers AI `@cf/baai/bge-m3` with CLS pooling in manifest order. The [receipt](../../papers/data/rbf-field/calibration/receipt.json) pins the exact float32 file and text array. The [source license](../../papers/data/rbf-field/expansion/LICENSE.md) accompanies the data.
