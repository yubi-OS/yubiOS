# Q28 · Verification and the cost of crossing panels

The [exploratory ceiling](REPORT.md#combining-the-panels) is especially sensitive to budget. The 14 additional recoveries that require access to both panels each cost **at least seven verified answers**. Even an ideal choice of two or three questions cannot unlock any of those 14. The two strict improvements that cost only two fields concern titles already reachable through a longer route within a panel.

| Minimum answers | Additional titles first reachable | Cumulative |
|---:|---:|---:|
| 0–6 | 0 | 0 |
| 7 | 3 | 3 |
| 8 | 1 | 4 |
| 9 | 2 | 6 |
| 11 | 2 | 8 |
| 12 | 1 | 9 |
| 15 | 1 | 10 |
| 17 | 1 | 11 |
| 18 | 1 | 12 |
| 21 | 1 | 13 |
| 22 | 1 | 14 |

Reproduce the table from the repository root with the [mixed witnesses](diagnostics.json).

```python
from collections import Counter
import json
from pathlib import Path

rows = json.loads(Path("papers/data/rbf-field/reachability/diagnostics.json").read_text())["mixed"]["witnesses"]
costs = Counter(r["cost"] for r in rows if r["separate"] == [None, None])
print(sorted((k, v) for k, v in costs.items() if k is not None))
assert costs[None] == 11 and sum(costs.values()) == 25
```

## Local verification

At revision `8f2f7c7` the [offline replay](../../../../tools/rbf-field/REACHABILITY.md) ran from an extracted copy with Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0. All six tests passed, including recomputation of 430 × 22 minimum costs per panel, separate Walsh character enumeration and the frozen choice checks. The regenerated curves, titles, queues, results, readings, diagnostics and HTML matched the saved files byte for byte locally. Equivalent optimal witnesses can vary with other solvers. The reader accepted the sample before and after the two ratings. In Chromium at widths 390 and 1160 the report passed checks for search, budgets, panel changes, the triple comparison and horizontal overflow. These are local checks. The pull request has a separate workflow run.
