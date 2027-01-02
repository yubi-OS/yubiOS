# Q24 · Budgeted recovery for iD presets

[Findings](../../papers/data/rbf-field/recovery/REPORT.md) · [Plan](../../papers/data/rbf-field/recovery/PLAN.md) · [Q23](EXPANSION.md)

Use this reviewer to compare decisions for OpenStreetMap iD editor presets in seven families. It measures the expected change in top-one recognition under a fitted model. The number is uncalibrated. Keep both the existing and proposed decisions available for review.

## Reproduce without credentials

Use Python 3.10+ with NumPy and SciPy. From the repository or extracted package root, run the commands below. Use a new replay directory.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/recovery.py --freeze
python tools/rbf-field/check-expansion.py
python tools/rbf-field/check-recovery.py
python tools/rbf-field/recovery_study.py --out replay24
python tools/rbf-field/recovery_controls.py > replay24/controls.json
```

Open replay24/audit.html locally. Switch between fresh and retrospective cohorts, directional and fixed panels. Choose a missed preset to see the original, free and revised decisions. The portable kit also includes a ready-to-open review.html. Its replay scripts use only saved vectors and metadata. The complete research tree lives on [PR #342](https://github.com/yubi-OS/yubiOS/pull/342).

## Try a small queue

Create a batch using the first four new vectors. This example discloses no fields to the selection code.

```sh
PYTHONPATH=tools/rbf-field python - <<'PY'
from pathlib import Path
import recovery as r
_,_,cohorts = r.cohorts()
t = cohorts["nested"]
rows = [dict(id=name,vector=v.tolist(),primary={},reserve={})
        for name,v in zip(t["names"][:4],t["x"][:4])]
r.e.q.write(Path("batch.json"),dict(policy="directional",mode="single",budget=4,items=rows))
PY
python tools/rbf-field/recovery.py --request batch.json
```

Read `next_question`. For that ID check whether the compiled array named in `source` contains any identifier in `any_of`. Put a boolean under that question name in the requested `primary` or `reserve` map and rerun. A verified absence is false. Leave unknowns null or omitted. The offline source of answers is `papers/data/rbf-field/recovery/nested.json`. Each row gives key, name, primary bits and reserve bits. Use the matching field order from `papers/data/rbf-field/expansion/presets.json`. Do not pass the key or gold label into a request.

Keep the batch and order fixed through the session. The program regenerates its history and returns one lookup at a time. Once `next_question` is null, compare `initial` (certified panel), `free` (seven-family alternative) and `suggested`. `spent` counts reserve checks only. For new items supply 1,024 finite BGE-M3 CLS coordinates from the display name alone. IDs must be unique. The batch limit is 1,000.

- `policy` is `directional` or `fixed`. Both use Q21 early stopping before additional questions.
- `mode` is `tree` for matched two-answer scheduling or `single` for greedy one-answer scheduling. The tree starts at the original decision. The single allocator starts at the free decision for everyone, even at zero budget. An odd last unit remains unused in tree mode.
- `budget` counts reserve lookups, up to twice the batch size. Omitting it uses Q23's two times the number of low-support decisions. Primary lookups are separate. Single mode stops early if no positive one-step gain remains.
- `tree_gain_per_check` is the two-answer estimate relative to free reconsideration, even in single mode. It is not the probability that the suggested label is correct.

## File interpretation and provenance

`queues.json` contains zero-based selected indices in each cohort's manifest order. In `readings.json` rows are sorted by expected marginal gain. `reserve` and `if_reviewed` show retrospective two-question paths even for cases skipped. `q23` and `q24` mark the actually selected rows in each comparison. Single checks list global acquisition step, field, answer and estimated one-step net gain. Family arrays in results.json are total, Q23 correct and Q24 tree correct. The controls file is a post-plan diagnostic.

To reconstruct the new manifest, run `python tools/rbf-field/recovery_input.py PATH_TO_ID_CHECKOUT fresh.json` against [the pinned iD checkout](https://github.com/openstreetmap/id-tagging-schema/tree/3a72fdcfdaa1fab572a4c750f0ef902bd9ee45f8). Compare with nested.json. Fresh prompts were exactly the names in that order, in batches of five sent directly to Cloudflare Workers AI `@cf/baai/bge-m3`. The little-endian float32 bank, input hash and [source notice](../../papers/data/rbf-field/expansion/LICENSE.md) are included. Future live inference may drift.
