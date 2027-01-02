"""Q66c controlled development and independent source-trial audit."""

from collections import Counter
from datetime import date

import q66c_source_trial as trial
from q53_data import load
from q66b_metrics import FIELDS


def test_sealed_triplets():
    panels = trial.inputs()
    rows = panels.pop("fresh")
    texts = {r["text"] for r in rows}
    assert len(texts) == len(rows) == len({r["id"] for r in rows}) == 72
    assert texts.isdisjoint(r["text"] for block in panels.values() for r in block)
    assert Counter(Counter(r["family"] for r in rows).values()) == {3: 24}
    assert Counter(r["target"] for r in rows) == {
        "asserted": 55,
        "empty": 4,
        "defer": 13,
    }
    assert sum(len(r["facts"]) for r in rows) == 101
    for r in rows:
        assert bool(r["facts"]) == (r["target"] == "asserted")
        for f in r["facts"]:
            assert set(f) == set(FIELDS)
            if f["day"] not in (None, "unknown"):
                date.fromisoformat(f["day"])
            assert all(
                str(f[k]) in r["text"] for k in ("actor", "recipient", "item", "count")
            )


def test_state_and_channel_controls():
    row = trial.inputs()["fresh"][0]
    f = row["facts"][0]
    empty = {"state": "empty", "events": [], "returned": []}
    hold = {**empty, "state": "defer"}
    assert trial.measure({"facts": [], "target": "defer"}, hold)["exact"]
    assert not trial.measure({"facts": [], "target": "empty"}, hold)["exact"]
    assert not trial.measure({"facts": [], "target": "defer"}, empty)["exact"]
    assert trial.measure(row, hold)["false_deferrals"] == 1
    delivered = {
        **empty,
        "state": "asserted",
        "events": [{"frame": f, "status": "asserted"}],
    }
    bad = trial.measure({"facts": []}, delivered)
    assert bad["lost"] == bad["unsafe_docs"] == bad["direct_extras"] == 1
    assert bad["exact"] == bad["extras"] == 0


def test_cluster_sampling_is_paired():
    def scores(old, new):
        return {k: {"exact": new if k == "scope" else old} for k in trial.ARMS}

    rows = [("x", scores(0, 1)), ("x", scores(0, 1)), ("y", scores(1, 0))]
    stat = trial.paired(rows, "exact")
    assert stat["clusters"] == 2 and stat["documents"] == 3
    for c in stat["comparisons"].values():
        assert c == {"repairs": 2, "losses": 1, "advantage": 1 / 3, "lower": -1.0}


def test_replay_and_original_baselines():
    result = trial.replay()
    assert result == load(trial.RESULT)
    old = load(trial.prior.ROOT / "panel-results.json")["groups"]
    for label, arms in result["controlled"]["groups"].items():
        for arm in ("q65e", "q66b"):
            previous = old["empty" if label == "no_facts" else label][arm]
            for k in (
                "documents",
                "gold",
                "matched",
                "extras",
                "exact",
                "deferred",
                "joint",
            ):
                assert arms[arm][k] == previous[k]
    old = load(trial.pilot.ROOT / "challenge-results.json")["totals"]
    for now, then in (("pilot", "q66c"), ("q66b", "q66b")):
        for k in (
            "exact",
            "matched",
            "nonempty_exact",
            "empty_exact",
            "defer_exact",
            "extras",
        ):
            assert result["pilot"]["groups"]["all"][now][k] == old[then][k]
    letters = load(trial.prior.ROOT / "prose-results.json")["groups"]
    for label, arms in letters.items():
        for arm in ("q65e", "q66b"):
            assert (
                result["letters"]["groups"][label][arm]["f1"]
                == arms[arm]["delivered"]["f1"]
            )


def test_predictions_and_provenance():
    trial_data = load(trial.RESULT)["fresh"]
    rows = trial.inputs()["fresh"]
    decisions = trial_data["decisions"]
    assert set(decisions) == {r["id"] for r in rows}
    for row in rows:
        d = decisions[row["id"]]
        assert set(d) == set(trial.ARMS)
        for rec in d.values():
            assert rec["exact"] == bool(trial.measure(row, rec)["exact"])
            for obj in rec["events"] + rec["withheld"]:
                a, b = obj["span"]
                assert 0 <= a < b <= len(row["text"])
    for name, arm in trial_data["groups"]["all"].items():
        assert arm["matched"] + arm["misses"] == arm["gold"] == 101
        assert arm["matched"] + arm["extras"] == arm["proposals"]
        assert (
            arm["nonempty_exact"] + arm["empty_exact"] + arm["defer_exact"]
            == arm["exact"]
        )
        assert sum(d[name]["exact"] for d in decisions.values()) == arm["exact"]
