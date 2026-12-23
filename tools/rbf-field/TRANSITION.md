# Q27 · Inspect a class transition

[Mathematics](../../papers/data/rbf-field/MATH.md#transitions) · [Study](../../papers/data/rbf-field/transitions/REPORT.md) · [Plan](../../papers/data/rbf-field/transitions/PLAN.md) · [Source](../../papers/data/rbf-field/transitions/LICENSE.md)

This offline tool forecasts how one binary field can change an O*NET occupational group prediction. It is an advisory taxonomy experiment. It does not score people. The correction did not pass its primary test.

## Read a title and field

From the repository or extracted kit root, use Python 3.10+ with NumPy and SciPy. Start from the archived Chief Executives vector and inspect one of its possible first checks.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PYTHONPATH=tools/rbf-field python - <<'PY'
from pathlib import Path
import transition as t
_,x,_,fields,ids = t.data("skills")
titles = t.q.load(t.prior.ROOT/"occupations.json")["rows"]
i = next(i for i,h in enumerate(ids) if titles[h][1]=="Chief Executives")
for name,out in [("Learning Strategies","learning"),("Operations Analysis","analysis")]:
    key = next(k for k,v in fields if v==name)
    t.q.write(Path(out+".json"),dict(vector=x[i].tolist(),panel="skills",field=key))
PY
python tools/rbf-field/transition_request.py learning.json
python tools/rbf-field/transition_request.py analysis.json
```

The initial class is 13. A yes for the first question moves to 11. A yes for the second moves to 27. Each begins at the same title. These two recorded answers lead to different correctness outcomes. The reader does not receive the gold code.

For a new item provide `vector` with 1,024 finite, nonzero Cloudflare BGE-M3 CLS title coordinates, `panel` set to `skills` or `activities` and the `field` ID from that panel's manifest. Use the first element in a field pair. Optional `answer` is true for verified importance at least 3.0, false below 3.0, and omitted or null for unknown.

- `destinations` is the probability distribution over next winners. Unlisted groups have zero mass. Stays count. Both possible answers are shown even if their winners agree.
- `conditional` and `descriptors` appear on changed branches. Probabilities refer to repair, harm and wrong-to-wrong conditional on that branch. The reader cannot verify actual correctness. `observed` selects a supplied branch only.
- `expected_net` weights the full model's repair minus harm by answer probability. Keep both old and proposed classes for review. The title vector is unchanged. There is no automatic relabeling.

## Replay all tests

Use fresh output directories. The replay uses the two committed Cloudflare banks without credentials or network calls.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/check-transition.py
python tools/rbf-field/transition.py --freeze refit27
python tools/rbf-field/transition_study.py --out replay27
python tools/rbf-field/transition_bounds.py > replay27/bounds.json
```

Open `replay27/review.html` locally. The report embeds the stored bound audit. The last command independently recalculates that audit. The study verifies locked predictions before scoring. Refit writes to a separate directory. The portable download also includes the rendered report and numerical outputs.

`results.json` stores expected and observed transition counts with initial group as row, destination as column, in the order given by `classes`. `readings.json` contains one record per realized change and a column index for all geometric and spectral features. `bounds.json` counts each title once for reachability. Its mixed examples show how alternative first answers affect each title. `queues.json` records eligible held-out row indices, matching offered field positions, selected queues and digests at six decimal places.

The 35 skill probe names come first in the binary archive, followed by the 41 activity names. To regenerate the skill manifest use openpyxl and `python tools/rbf-field/transition_input.py Skills.xlsx fresh.json` on the pinned workbook. Compare with `papers/data/rbf-field/transitions/skills.json`. Use the [Q26 source notes](../../papers/data/rbf-field/repair/LICENSE.md) for the original title bank and activities.
