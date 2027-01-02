"""Q67c/d. Test frozen vector replay and the boundary of the certificate."""

import gzip
import json
import shutil
from types import SimpleNamespace

import numpy as np
import pytest
import q64_ledger
import q67_reader as reader
import q67_replay as q
from q67_trace import OUT, ROOT


def test_journals_unchanged():
    assert q64_ledger.benchmark() == json.loads((ROOT / "q64/ledger.json").read_bytes())


def test_strict_bound_and_ties():
    assert reader.perturbation_safe([1, 3], [0.5, 0.5], 1)
    assert not reader.perturbation_safe([1, 3], [1, 1], 1)
    assert not reader.perturbation_safe([3, 3], [0, 0], 1)
    assert not reader.perturbation_safe([3, 2, 3.1], [0, 0, 0], 0)
    for bounds in ([-1, 0], [0, np.nan], [1]):
        with pytest.raises(ValueError):
            reader.perturbation_safe([1, 3], bounds, 1)


def test_support_requires_both_directions_even_for_signed_forecast():
    frames = list(
        map(
            q.frame,
            json.loads(gzip.decompress((OUT / "live-1.json.gz").read_bytes()))[
                "records"
            ][0]["menu"][:9],
        )
    )
    target = np.zeros(7)
    target[reader.VERBS.index(frames[0]["verb"])] = 1
    narrow = {"frame": frames[0], "sign_margin": 1.0 if frames[0]["negative"] else -1.0}
    assert reader.support(frames, narrow, target)
    assert not reader.support(
        frames, dict(narrow, sign_margin=-narrow["sign_margin"]), target
    )
    assert not reader.support(frames, dict(narrow, frame=frames[6]), target)


def test_hidden_keys_are_not_requested(monkeypatch):
    m = ["Luca mailed 2 posters to Zane."] + list(map(str, range(28)))
    access = []

    def lookup(texts):
        access.extend(texts)
        return dict.fromkeys(texts, np.ones(1024))

    def score(r, x, texts, vectors):
        assert len(texts) == 9 and len(vectors) == 9
        return {"guarded": 0}, {"gate": "retain"}

    monkeypatch.setattr(reader, "score", score)
    sel, cost, reason = reader.acquire(None, None, m, lookup)
    assert sel.caption == m[0] and cost == 9 and reason == "retain"
    assert reader.acquire(None, None, [], lookup) == (None, 0, "unrouted")
    assert access == m[:9]


def test_repeated_bge_m3_sessions(tmp_path):
    for name in ("roles.npz", "event.npz", "direction.npz"):
        shutil.copyfile(ROOT / "weights" / name, tmp_path / name)
    shutil.copyfile(ROOT / "q64b/q64b-sign.json", tmp_path / "q64b-sign.json")
    model = q.Reader(tmp_path)
    base = q.Generator(tmp_path)
    data, streams = q.fresh(
        SimpleNamespace(prepare=None), model, base, q.AllVerbs(base)
    )
    stats = q.drift(data, streams)
    q.receipt("drift.json", stats, False)
    assert stats["comparisons"]["strict_within_sender"] == 188
    assert stats["comparisons"]["return_flips"] == 0
    for record in data:
        name = record["name"]
        q.receipt(
            name + ".json.gz",
            {k: record.pop(k) for k in ("records", "delivery")},
            False,
        )
        q.receipt(name + ".json", record, False)
        scores = record["scores"]
        assert record["codec"]["exact"] == 96
        assert scores["policy_q65e"]["slots"] == 2206
        assert [scores["policy_" + arm]["faithful"] for arm in q.ARMS] == [
            38,
            75,
            74,
            75,
            76,
        ]
        assert scores["nine_q65e"] == scores["nine_guarded"] == scores["nine_prefix"]


def test_frozen_commits_and_costs():
    for tag, expected in (
        ("first", 358),
        ("paired", 253),
        ("live-1", 75),
        ("live-2", 75),
    ):
        val = json.loads(gzip.decompress((OUT / (tag + ".json.gz")).read_bytes()))
        rows = (
            json.loads((OUT / "challenge.json").read_bytes())
            if tag.startswith("live")
            else q.read(q.ARCHIVE / ("paired" if tag == "paired" else ""))[0]
        )
        for row in val["records"]:
            if not row.get("menu"):
                continue
            for stage, n in (("nine", 9), ("wide", 29)):
                for idx, c in row[stage]["commitments"].items():
                    assert q.commit(row["menu"][:n], int(idx)).record() == c
        counts = q.evaluate(rows, val["records"], val["delivery"])
        assert counts == json.loads((OUT / (tag + ".json")).read_bytes())["scores"]
        assert counts["policy_guarded"]["faithful"] == expected


def test_prompt_seal():
    with pytest.raises(ValueError, match="stream or order changed"):
        q.prompt_list("qa", ["altered query"], None)


def test_diagnostic_only_after_seal():
    import q67_binding

    report = q67_binding.run()
    assert report == json.loads((OUT / "binding.json").read_bytes())
    for key, expected in (("paired", 15), ("live-1", 2), ("live-2", 2)):
        lost = report[key]["unrouted"]
        assert len(lost) == expected
        assert all(r["route"] == "prose" and r["forced_offer"] for r in lost)
