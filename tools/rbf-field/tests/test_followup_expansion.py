"""OMN-275. The decision must precede lookup of the twenty extra caption keys."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import followup_expansion as run
import followup_expansion_plan as plan
import followup_expansion_score as scoring


@pytest.fixture(scope="module")
def fixture():
    return json.loads(gzip.decompress(scoring.TRACES.read_bytes()))


def test_panel_is_crossed():
    rows = run.load(run.PANEL)
    assert len({r["text"] for r in rows}) == 384
    groups = Counter(
        (r["family"], r["form"], r["view"], r["before"], r["fact"]["negative"])
        for r in rows
    )
    assert len(groups) == 96 and set(groups.values()) == {4}
    dyads = {tuple(sorted((r["fact"]["actor"], r["fact"]["recipient"]))) for r in rows}
    assert len(dyads) == 32
    for i in range(0, len(rows), 3):
        a, b, c = rows[i : i + 3]
        assert a["fact"] == b["fact"] == c["fact"]
        assert a["text"] in b["text"]
        assert b["text"].replace(" also ", " never ") == c["text"]


def test_prefix_has_to_support_the_full_combination(fixture):
    m = next(r["menu"] for r in fixture["orders"] if r)
    frames = [run.parse(t) for t in m[:9]]
    n = {
        "frame": frames[0],
        "index": 0,
        "reason": "field-fusion",
        "proposal_score": 0.49,
        "sign_margin": 1.0 if frames[0]["negative"] else -1.0,
    }
    target = np.zeros(7)
    target[plan.VERBS.index(n["frame"]["verb"])] = 1
    assert plan.policy(n, frames, target) == "retain"
    assert plan.policy(dict(n, proposal_score=0.5), frames, target) == "competition"
    target[plan.VERBS.index(frames[6]["verb"])] = 2
    assert (
        plan.policy(dict(n, sign_margin=-n["sign_margin"]), frames, target)
        == "unsupported"
    )
    assert plan.policy(dict(n, reason="near-match"), frames, target) == "anchor"
    with pytest.raises(ValueError):
        plan.policy(n, frames + [run.parse(t) for t in m[9:]], target)


def test_retention_refuses_extension_keys(monkeypatch):
    def lookup(texts):
        if texts != list(range(9)):
            raise AssertionError("unpaid lookup")
        return dict.fromkeys(texts)

    monkeypatch.setattr(run, "select_prefix", lambda *_: (6, "retain"))
    assert run.acquire(None, None, list(range(29)), lookup) == (6, 9)
    assert run.acquire(None, None, [], lookup) == (None, 0)


def test_unrouted_rows_and_accidental_returns_count_separately(fixture):
    r = next(x for x in fixture["orders"] if x)
    m = r["menu"]
    correct = run.parse(m[0])
    wrong = run.parse(m[5])
    received = {m[0]: (correct, wrong), m[5]: (wrong, correct)}
    rows = [
        scoring.decisions(dict(r, nine=0, wide=5, rule=rule), correct, received)
        for rule in ("competition", "retain")
    ]
    rows.append(scoring.decisions(None, correct, {}))
    g = scoring.group(rows)
    assert g["n"] == 3 and g["nine"]["issued"] == 2
    assert g["selective"]["returned"] == g["selective"]["accidental"] == 1
    assert g["selective"]["faithful"] == 0 and g["nine"]["selected"] == 2
    assert g["random_expected"]["slots"] == g["selective"]["slots"] == 38
    assert g["random_expected"]["returned"] == 1


def test_vector_checks_and_orders(fixture):
    hashes = {}
    prompts = {
        "queries": [r["text"] for r in run.load(run.PANEL)],
        **fixture["prompts"],
    }
    v = run.streams()
    assert set(v) == set(prompts)
    for tag, texts in prompts.items():
        run.checked(v, tag, texts, hashes)
    assert hashes == fixture["inputs"]
    assert [hashes[t]["rows"] for t in ("queries", "keys", "feedback")] == [
        384,
        439,
        228,
    ]
    with pytest.raises(ValueError):
        run.checked({"keys": np.zeros((2, 1024), "<f2")}, "keys", ["a", "b"], {})


def test_derived_counts(fixture):
    result = run.load(scoring.RESULTS)
    assert scoring.calculate(fixture) == result["fresh"]
    assert result["preservation"] == scoring.promotion(
        result["fresh"], result["original"]
    )
    assert result["preservation"]["change_default"] is False
    for r in fixture["orders"]:
        if r:
            assert 0 <= r["nine"] < 9 and 0 <= r["wide"] < 29
            assert len(set(r["menu"])) == len(r["differences"]) == 29
            assert r["differences"][r["wide"]] == 0
    for r in fixture["delivery"].values():
        if r["menu"]:
            assert r["differences"][r["pick"]] == 0
    assert result["original"]["competing"]["wide"]["returned"] == 878
    for name in ("fresh", "original"):
        g = result[name]["all"]
        assert g["selective"]["slots"] == g["random_expected"]["slots"]
        assert g["selective"]["faithful"] == g["fixed_retention"]["faithful"]
        assert g["fixed_retention"]["slots"] == g["wide"]["slots"]
        assert g["wide"]["offered"] >= g["selective"]["offered"] >= g["nine"]["offered"]
        change = g["wide_to_selective"]["faithful"]
        assert (
            g["wide"]["faithful"] + change["repairs"] - change["harms"]
            == g["selective"]["faithful"]
        )


def test_earlier_failure_requires_reverse_support(fixture, monkeypatch):
    from types import SimpleNamespace

    rec = fixture["orders"][339]
    assert rec["rule"] == "retain" and (rec["nine"], rec["wide"]) == (6, 9)
    chosen = run.parse(rec["menu"][6])
    reverse = dict(chosen, actor=chosen["recipient"], recipient=chosen["actor"])
    assert run.parse(rec["menu"][9]) == reverse
    frames = [run.parse(t) for t in rec["menu"][:9]]
    narrow = {
        "reason": "field-fusion",
        "frame": chosen,
        "index": 6,
        "proposal_score": 0.1,
        "sign_margin": 0.8,
    }
    target = np.zeros(7)
    target[plan.VERBS.index(chosen["verb"])] = 1
    monkeypatch.setattr(run.extra, "fields", lambda *_: (None, None, target))
    assert plan.policy(narrow, frames, target) == "retain"
    assert (
        run.extra.gate(
            SimpleNamespace(construction=None), np.ones(1024), narrow, frames
        )
        == "one_sided"
    )
    frames[8] = reverse
    assert (
        run.extra.gate(
            SimpleNamespace(construction=None), np.ones(1024), narrow, frames
        )
        == "retain"
    )


def test_fresh_dyad_separation():
    before = run.load(run.PANEL)
    fresh = run.load(run.extra.PAIRED / "panel.json")

    def dyads(rows):
        return {run.extra.dyad(r["fact"]) for r in rows}

    assert len(fresh) == 384 and len(dyads(fresh)) == 32
    assert not dyads(fresh) & dyads(before)
    assert len({r["text"] for r in fresh + before}) == 768
    for i in range(0, len(fresh), 3):
        clean, neutral, cue = fresh[i : i + 3]
        assert clean["fact"] == neutral["fact"] == cue["fact"]
        assert neutral["text"].replace(" eventually ", " never ") == cue["text"]


def test_revised_receipts_and_independent_fidelity_count():
    root = run.extra.PAIRED
    rows = run.load(root / "panel.json")
    t = json.loads(gzip.decompress((root / "traces.json.gz").read_bytes()))
    saved = run.load(root / "results.json")
    assert scoring.calculate(t, root) == saved["fresh"]
    assert saved["preservation"] == scoring.promotion(saved["fresh"], saved["original"])
    assert saved["development_routes"][339] == "one_sided"
    counts = Counter()
    for report, decision in zip(rows, t["orders"], strict=True):
        if decision is None:
            continue
        width = 9 if decision["rule"] in {"retain", "anchor"} else 29
        counts["slots"] += width
        options = decision["menu"][:width]
        winner = options[decision["nine" if width == 9 else "wide"]]
        r = t["delivery"][winner]
        delivered = run.parse(r["menu"][r["pick"]]) if r["menu"] else None
        counts["offered"] += any(run.parse(o) == report["fact"] for o in options)
        counts["selected"] += run.parse(winner) == report["fact"]
        counts["faithful"] += delivered == report["fact"] == run.parse(winner)
    assert all(saved["fresh"]["all"]["selective"][k] == n for k, n in counts.items())


def test_followup_streams_and_cost_preservation():
    root = run.extra.PAIRED
    t = json.loads(gzip.decompress((root / "traces.json.gz").read_bytes()))
    data = run.streams(root)
    receipt = {}
    prompts = {
        "queries": [r["text"] for r in run.load(root / "panel.json")],
        **t["prompts"],
    }
    for tag, n in (("queries", 384), ("keys", 484), ("feedback", 377)):
        assert len(prompts[tag]) == n
        run.checked(data, tag, prompts[tag], receipt)
    assert receipt == t["inputs"]
    check = run.load(root / "results.json")
    for k in ("fresh", "original", "first_rule_on_fresh", "revised_on_development"):
        g = check[k]["all"]
        assert g["selective"]["slots"] == g["random_expected"]["slots"]
        assert g["selective"]["faithful"] == g["fixed_retention"]["faithful"]
    assert not check["preservation"]["change_default"]
