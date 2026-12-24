"""Offline integrity and cross-study acceptance checks with no external model calls."""

import numpy as np
from integration_data import occupations, get


def audit():
    for name, summary in get("integration/policy.json").items():
        trace = get(f"integration/{name}.json")
        _, _, answers, _, test = occupations(name.startswith("reverse"))
        finished = set()
        bought = set()
        assert len(trace) == summary["checks"] == 705
        for i, j, z, verify in trace:
            assert 0 <= i < len(test) and 0 <= j < answers.shape[1]
            assert (
                z == answers[test[i], j] and i not in finished and (i, j) not in bought
            )
            bought.add((i, j))
            if verify:
                finished.add(i)
        assert len(finished) == summary["verified"]
        for policy in ("support", "calibrated"):
            stats = summary[policy]
            assert (
                stats["correct"]
                == summary["initial"] + stats["repairs"] - stats["harms"]
            )
            assert stats["switches"] <= len(finished)
    print("Four paid ledgers and answer identities verified")
    for name, summary in get("integration/codec.json").items():
        control = summary["runs"]["float"]
        for point, result in summary["runs"].items():
            for key in (["q6"] if name == "schema" else ["q33", "q35"]):
                assert (
                    control[key] + result[key + "Fixed"] - result[key + "Lost"]
                    == result[key]
                )
                assert (
                    result[key + "Fixed"] + result[key + "Lost"]
                    <= result[key + "Changed"]
                )
                if point in ["float", "grid"]:
                    assert result[key + "Changed"] == 0
    spectral = get("integration/accumulated.json")
    for row in spectral["rows"]:
        assert len(row["gains"]) + row["multiplicity"] == 1024
        assert row["gains"][0] <= row["upperBound"] * (1 + 1e-8)
        assert row["relativeError"] < 2e-5
    print("Rates, decision transitions and full path spectra verified")
    names = ["base", "scaled"]
    for name in names:
        panel = get(f"integration/panel-{name}.json")
        assert len(panel["stages"]) == 4
        for i, step in enumerate(panel["stages"]):
            assert len(step["cosine"]) == len(step["text"]) == 72
            assert sum(s["n"] for s in step["groups"].values()) == 72
            if i:
                for a, b in zip(
                    panel["stages"][i - 1]["cosine"], step["cosine"], strict=True
                ):
                    assert a is None or (b is not None and b >= a)
    assert (
        get("integration/panel-base.json")["input"]
        == get("integration/panel-scaled.json")["input"]
    )
    shards = get("integration/pretraining.json")
    assert [f["start"] for f in shards] == [f"{n:05}" for n in range(0, 50000, 1000)]
    assert len({f["sha256"] for f in shards}) == 50
    from paired_training import interval

    s = get("integration/seeds.json")
    assert len(set(s["seeds"])) == len(s["scores"]) == 3
    ledger = get("integration/seed-audit.json")
    cards = get("grounded/cards.json")
    assert [item["term"] for item in cards] == ledger["cards"]
    assert len(ledger["field"]) == len(set(ledger["field"])) == 254
    for seed, metrics in zip(s["seeds"], s["scores"], strict=True):
        for arm, z in ledger["bySeed"][str(seed)].items():
            assert len(z["f1"]) == 254
            np.testing.assert_allclose(np.mean(z["f1"]), metrics[arm]["f1"])
            if arm in ("D", "E"):
                margins = z["rightMinusLeft"]
                assert sum(abs(v) <= 1e-7 for v in margins) == metrics[arm]["ties"]
                assert (
                    sum(
                        abs(v) > 1e-7 and int(v > 0) == item["verified"]
                        for v, item in zip(margins, cards, strict=True)
                    )
                    == metrics[arm]["cardCorrect"]
                )
    for key, v in s["paired"].items():
        metric, a, b = key[:-2], key[-2], key[-1]
        np.testing.assert_allclose(
            interval([row[a][metric] - row[b][metric] for row in s["scores"]]),
            v,
            atol=1e-9,
        )
    print(
        "Seed intervals, lexical shard manifest and both correction histories verified"
    )


if __name__ == "__main__":
    audit()
