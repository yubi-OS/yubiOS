# Q26 · Review a proposed evidence purchase

[Study](../../papers/data/rbf-field/repair/REPORT.md) · [Mathematics](../../papers/data/rbf-field/MATH.md#calibration) · [Plan](../../papers/data/rbf-field/repair/PLAN.md) · [Source attribution](../../papers/data/rbf-field/repair/LICENSE.md)

This offline reviewer maps an occupational title vector to an O*NET major group and proposes binary questions about activity ratings. It preserves the free and suggested classifications. It is for evaluating a taxonomy. Never use the model to evaluate a person. Neither the full model nor its harm estimate is validated for automatic overrides.

## Replay

From the repository or portable kit root, use Python 3.10+ with NumPy and SciPy. Tested with Python 3.12, NumPy 2.3.5 and SciPy 1.17.0. These commands use new directories and require no service credentials.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/check-repair.py
python tools/rbf-field/repair.py --freeze refit26
python tools/rbf-field/repair_study.py --out replay26
python tools/rbf-field/repair_diagnostics.py > replay26/diagnostics.json
```

Open `replay26/review.html` locally. Switch experiments or forecasts, compare exclusive purchases, and filter titles by outcome. The portable kit includes a rendered copy. The replay reads the stored post-plan diagnostics for display. The final command regenerates them separately. `--freeze` writes the model and first queues to a new location. Evaluation uses the committed lock.

- `results.json` contains first, sequential and joint policies, group signs, null ranges and intervals.
- `readings.json` covers all eligible first offers. IDs are positions in the held-out subset of the manifest in original order. The selected list records which queues bought a check. A score of zero includes wrong-to-wrong changes.
- `traces.json` logs each paid step in the secondary comparisons. The row ID uses the same held-out index. The before and after class integers index sorted two-digit major groups. The field integer indexes the manifest's activity list.
- `diagnostics.json` records the post-plan decomposition, ranking AUCs and disagreements. In `queues.json` each forecast row holds repair, harm, unchanged probability, information in nats, then raw gain. Queue IDs index the held-out subset.

## Ask one question at a time

Here is a four-title demonstration. It passes only opaque IDs and all 1,024 CLS coordinates to the reviewer.

```sh
PYTHONPATH=tools/rbf-field python - <<'PY'
from pathlib import Path
import repair as m
_,x,_,_ = m.bank()
items = [dict(id=str(i),vector=v.tolist(),answers={}) for i,v in enumerate(x[:4])]
m.e.q.write(Path("batch.json"),dict(mode="full",steps=1,budget=2,items=items))
PY
python tools/rbf-field/repair_request.py batch.json
```

Inspect `next_question`. For its ID, use the specified activity ID as the key in that item's `answers` object. A verified importance of at least 3.0 is true. A verified lower rating is false. Omit unknowns or leave them null. For the demonstration, the corresponding answer is a bit of the held-out row in `occupations.json`, at the position of the activity in `fields`. Do not infer an answer from the suggested label. Repeat with the same ordered batch until the question is null, or leave a question unresolved.

- Supply 1–1,000 distinct nonempty string IDs and finite nonzero BGE-M3 CLS vectors of length 1,024. Never include gold labels. For new titles use the same embedding model and pooling as the [receipt](../../papers/data/rbf-field/repair/receipt.json).
- Set `budget` from zero to the product of `steps` and batch size. A step is one field answer. Set `steps` to 1 or 2. A second step reprices the title after its first answer. A depleted positive-gain queue can leave budget unspent.
- `mode` may be `full`, `information`, `raw`, `base` or `repair`. Default `full` uses the signed event difference. Information uses nats. All modes offer the best positive Q24 field first unless `joint` is true. The study tested joint selection only at one step with full or information priority.
- `repair`, `harm` and `net` in the response always describe the full model. `priority` follows the chosen mode. Matching budgets may serve a negative net forecast. The cost limit counts only questions the algorithm selects, including previously supplied replies on replay.

## Source reconstruction

Rebuilding the manifest requires openpyxl and the [pinned workbook](https://github.com/hannahgtsui/Project-Econ-326/blob/17b799c9fdaca78af212a673e9d1421a3b39fb85/Econ326_Data/db_27_0_excel/Work%20Activities.xlsx). Run `python tools/rbf-field/repair_input.py "Work Activities.xlsx" fresh.json` and compare with `papers/data/rbf-field/repair/occupations.json`. Rows contain occupation code, title, fold and binary profile. Fold −1 denotes evaluation. Cloudflare Workers AI received only the title strings with CLS pooling, five per call except the final partial batch. The archive stores 1,024 little-endian float32 values per title. Use the archived bank for exact replay.
