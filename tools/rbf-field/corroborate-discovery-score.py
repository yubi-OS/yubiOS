"""Compare learned structures without changing the specified primary test."""

import sys
from importlib import import_module

d = import_module("corroborate-discover")
scorer = import_module("corroborate-link-score")
q = d.q
policy = q.data.read(q.ROOT / "discovery-policy.json")
result = {}
for split in ("test", "transfer", "q40"):
    result[split] = scorer.score(policy, split, d.PRICES)
    for mode, row in result[split]["arms"].items():
        print(
            split,
            mode,
            row["exact"],
            row["checks"],
            row["utility"],
            row["falseExclusions"],
        )
file = q.ROOT / "discovery.json"
if sys.argv[1:] == ["save"]:
    q.data.save(file, result)
else:
    assert result == q.data.read(file)
