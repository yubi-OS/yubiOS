"""Validate the recorded comparisons. This check needs only Python and the result files."""

import json
from pathlib import Path


def read(name):
    return json.loads(Path(__file__).with_name(name + ".json").read_text())


banks = read("match")
assert len(banks) == 3
for bank in banks.values():
    assert len(bank["grid"]) == 21
    unmatched, matched = bank["source"]["meanAbsBits"]
    assert matched < 0.01 < unmatched
for chart in ["native", "lens"]:
    assert read(chart + "-pulse")["derivativeErrorTimes1e9"] < 100
    for v in read(chart + "-noise").values():
        for row in v["table"]:
            assert abs(row["itemBits"] - row["familyBits"] - row["withinBits"]) < 2e-6
            assert 0 <= row["fisherShare"] <= 1
d = read("diverge")
assert d["source"]["changes"][-1] == [129, 10]
assert d["source"]["refinedChanges"] == 129
assert [v[-1] for v in d["source"]["hits"]] == [[124, 217], [175, 221]]
assert d["E"]["hits"][1][-1] == [146, 185]
z = read("refine")["matched"]
e = z["E"]
assert (z["diag"]["soft"], z["diag"]["drop"]) == (12, 20)
assert (e["base"], e["soft"], e["shifted"], e["refined"]) == (146, 170, 155, 169)
assert sum(e["byStep"]) / 24 == e["random"] == 160.125
g = read("graph")
for chart in ("native", "lens"):
    assert g[chart]["fraction"] > 0.45 and g[chart]["nullMean"] < 0.02
assert sum(g["cos2"]) / 8 > 0.97
roles = read("roles")
for arm in "DC":
    r = [v for k, v in roles.items() if k.endswith(arm)]
    assert sum(t["n"] for t in r) == 408
    assert all(t["changed_logits"] == t["n"] == t["token_collisions"] for t in r)
    assert max(t["permutation_max_abs"] for t in r) < 7e-6
cube = read("cube")
assert [i for i, v in enumerate(cube["growth"]) if v > 0] == [2]
assert max(cube["equal"]) < 0
s = read("switches")
assert all(v["final"]["exactMenuChanges"] == 0 for v in s.values())
q = [v["scores"] for k, v in s.items() if k.endswith("Q42")]
assert [
    sum(t[a]["switches"] for t in q) for a in ["menu", "rank", "joint", "either", "all"]
] == [162, 82, 47, 0, 291]
print("Recorded comparisons passed.")
