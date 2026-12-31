"""Recount planning diagnostics using public predictions. No fresh trial labels."""

from collections import Counter

import pytest
from q53_data import load, save, sha
from q55b_generate import parse
from q66b_alternative import alternate, candidates, recount
from q66b_count import tally
from q66b_metrics import FIELDS, replay
from q66b_probe import OLD, ROOT, edits, requests
from q66b_scope import measure


def test_design_changes_only_count_or_calendar():
    rows = list(edits())
    assert (len(rows), len(requests())) == (1664, 1620)
    groups = Counter(v for _, v, _, _, _ in rows)
    assert groups.pop("original") == groups.pop("day24") == 384
    assert groups.pop("removed") == 128
    assert groups == {f"c{n}d{day}": 128 for n in (3, 7) for day in (4, 9, 24)}
    labels = load(OLD / "gold.json")
    for i, tag, text, target, d in rows:
        assert target == dict(labels[i]["fact"], count=target["count"])
        assert f"{target['count']} {target['item']}" in text
        if tag == "removed":
            assert d is None and "2026-" not in text
        else:
            assert f" on 2026-11-{d:02d}" in text


def test_day_sensitivity():
    result = tally(ROOT)
    assert result == load(ROOT / "counts.json")
    assert result["historical"]["same_support"] == 384
    assert result["groups"]["original"]["wrong_as_day"] == 49
    assert result["paired"]["day_4_to_9"]["changed"] == 146
    assert result["paired"]["shift_to_24"]["loss"] == 0


def test_candidate_is_legal_and_only_replaces_count():
    seen = set()
    for i, a, b in candidates(ROOT):
        assert i not in seen
        seen.add(i)
        f, g = parse(a), parse(b)
        assert g == dict(f, count=g["count"]) and f["count"] != g["count"]
        assert alternate(b, f["count"]) == a
    assert len(seen) == 384
    with pytest.raises(ValueError):
        alternate(a, f["count"])
    with pytest.raises(ValueError):
        alternate("No event.", 2)


def test_charged_intervention(tmp_path):
    # Public check of the candidate ceiling and accounting, using synthetic ties.
    save(tmp_path / "rankings.json", load(ROOT / "rankings.json"))
    h = sha(tmp_path / "rankings.json")
    save(tmp_path / "gaps.json", {"gaps": [0.0] * 384, "files": {"rankings.json": h}})
    tied = recount(tmp_path)
    data = load(ROOT / "alternative.json")
    assert recount(ROOT) == data
    for name, c in tied.items():
        assert c["switched"] == 0 and c["selected"] == data[name]["baseline"]
        assert c["oracle"] == data[name]["oracle"]
    assert sum(
        (Counter(data[k]) for k in ("dated", "also", "not")), Counter()
    ) == Counter(data["all"])
    for c in data.values():
        assert c["selected"] == c["baseline"] + c["repairs"] - c["losses"]
        assert c["selected"] <= c["oracle"] <= c["n"]
    assert data["all"]["oracle"] == 293
    assert data["all"]["selected"] == 259


def test_controlled_evidence_and_pilot_coverage(tmp_path):
    assert replay(tmp_path) == load(ROOT / "q66b-source.json")
    assert {
        name: measure(load(OLD / (name + ".json"))) for name in ("panel", "challenge")
    } == load(ROOT / "scope.json")
    picks = load(OLD / "source-picks.json")

    def shows(fs):
        return Counter(tuple(f[k] for k in FIELDS) for f in fs if f["verb"] == "show")

    count = missed = 0
    for row in load(OLD / "panel.json"):
        truth = shows(row["facts"])
        count += truth.total()
        missed += (truth - shows(picks[row["id"]]["returned"])).total()
    assert (count, missed) == (44, 41)
    assert not any(shows(r["facts"]) for r in load(OLD / "challenge.json"))
    claimed = []
    for f, g in (("natural", "natural-gold"), ("letters-extra", "letters-gold")):
        gold = load(OLD / (g + ".json"))
        for row in load(OLD / (f + ".json")):
            claimed.extend(
                (a["negative"], a["owner"] == row["author"])
                for a in gold[row["id"]]
                if a["status"] == "asserted"
            )
    assert claimed == [(False, True)] * 64


def test_private_input_manifest():
    hashes = {
        k: v
        for v, k in (
            l.split() for l in (ROOT / "inputs.sha256").read_text().splitlines()
        )
    }
    assert set(hashes) == {
        f"{s}.{ext}" for s in ("dayprobe", "extra") for ext in ("json", "f32")
    }
    d = load(ROOT / "rankings.json")["inputs"]
    assert all(hashes[k] == d[k] for k in ("dayprobe.json", "dayprobe.f32"))
    assert all(len(v) == 64 and int(v, 16) > 0 for v in hashes.values())
