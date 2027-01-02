"""Metadata fixtures. Synthetic assignments do not demonstrate independent authorship."""

import json
import sys
from copy import deepcopy
from itertools import combinations

import pytest
import ssm_partitions as p


def row(key):
    return {
        "id": key,
        "origin": "controlled",
        "authors": [key + " writer"],
        "names": [key + " one", key + " two"],
        "verbs": [key + " verb"],
        "cluster": key + " group",
        "variant": key + " edit family",
        "template": key + " clause family",
        "text": key + " example text.",
    }


@pytest.fixture
def manifest():
    data = {split: [row(split)] for split in p.SPLITS}
    data["stages"] = {key: ["train"] for key in sorted(p.STAGES)}
    data["stages"]["inventory"].append("calibration")
    return data


def test_lock_and_stage_streams(manifest):
    manifest["stages"]["reader extension"] = ["calibration"]
    receipt = p.freeze(manifest)
    assert p.verify(manifest, receipt) == receipt
    assert not receipt["overlap"]
    assert "train example text" not in json.dumps(receipt)
    for stage, registered in manifest["stages"].items():
        packet = p.stage_rows(manifest, receipt, stage)
        assert packet == [{"id": k, "text": k + " example text."} for k in registered]
    packets = {k: p.stage_rows(manifest, receipt, k) for k in manifest["stages"]}
    assert p.check_fit_inputs(manifest, receipt, packets)["lock_sha256"] == p.digest(
        receipt
    )
    for override in (
        [],
        list(reversed(packets["inventory"])),
        p.blind_rows(manifest, receipt, "preservation"),
        [dict(packets["inventory"][0], text="wrong"), packets["inventory"][1]],
    ):
        with pytest.raises(ValueError, match="unregistered input"):
            p.check_fit_inputs(manifest, receipt, dict(packets, inventory=override))
    with pytest.raises(ValueError, match="missing stage"):
        p.check_fit_inputs(manifest, receipt, {})
    for split in p.HELD_OUT:
        assert p.blind_rows(manifest, receipt, split) == [
            {"id": split, "text": split + " example text."}
        ]
    with pytest.raises(ValueError, match="unknown stage"):
        p.stage_rows(manifest, receipt, "unregistered")
    with pytest.raises(ValueError, match="held-out"):
        p.blind_rows(manifest, receipt, "train")


@pytest.mark.parametrize("left,right", combinations(p.SPLITS, 2))
def test_all_partitions_reject_reversed_or_edited_relatives(manifest, left, right):
    old, new = manifest[left][0], manifest[right][0]
    old["names"].append("guest")
    new["names"] = ["ＧUEST", old["names"][0].upper(), "another"]
    new["variant"] = old["variant"]
    key = f"{left}/{right}"
    assert p.audit(manifest)["overlap"][key] == {"variant": 1, "pairs": 1, "names": 2}
    with pytest.raises(ValueError, match="pairs"):
        p.freeze(manifest)


@pytest.mark.parametrize(
    "field", ["authors", "names", "cluster", "variant", "template", "text", "verbs"]
)
def test_each_isolated_collision_detected_in_inventory(manifest, field):
    previous = manifest["calibration"][0]
    new = manifest["preservation"][0]
    if field == "verbs":
        previous[field], new[field] = ["give"], ["GIVEN"]
    elif field in {"authors", "names"}:
        new[field][0] = previous[field][0].upper()
    else:
        new[field] = previous[field].replace(" ", "\t ").upper()
    report = p.audit(manifest)
    assert report["stages"]["inventory"]["overlap"] == {"preservation": {field: 1}}
    assert not report["stages"]["selector"]["overlap"]
    with pytest.raises(ValueError, match=field):
        p.freeze(manifest)


@pytest.mark.parametrize("field", ["authors", "names", "variant", "text"])
def test_shared_authorship_edits_and_reversed_pairs_stay_in_a_cluster(manifest, field):
    old, new = manifest["test"][0], row("new")
    new[field] = old[field][::-1] if field == "names" else old[field]
    manifest["test"].append(new)
    with pytest.raises(ValueError, match="cluster"):
        p.freeze(manifest)
    new["cluster"] = old["cluster"]
    assert p.freeze(manifest)["splits"]["test"]["distinct"]["cluster"] == 1


def test_require_every_lineage_and_forbid_test_calibration(manifest):
    for stage in p.STAGES:
        original = manifest["stages"].pop(stage)
        with pytest.raises(ValueError, match="missing upstream"):
            p.freeze(manifest)
        for rid in (*p.HELD_OUT, "nonexistent"):
            manifest["stages"][stage] = [rid]
            with pytest.raises(ValueError, match="held-out"):
                p.freeze(manifest)
        manifest["stages"][stage] = original
    manifest["stages"]["selector"] = ["train", "train"]
    with pytest.raises(ValueError, match="duplicate ID"):
        p.freeze(manifest)
    manifest["stages"]["selector"] = []
    with pytest.raises(ValueError, match="missing lineage"):
        p.freeze(manifest)
    manifest["stages"]["selector"] = ["train"]
    manifest["calibration"].append(row("unaccounted"))
    with pytest.raises(ValueError, match="absent from lineage"):
        p.freeze(manifest)


def test_reject_malformed_and_unblinded_input(manifest):
    for key, value in [
        ("gold", True),
        ("authors", []),
        ("names", ["Ada", "???"]),
        ("authors", ["absent"]),
        ("verbs", ["unknown"]),
        ("origin", "unrecorded"),
        ("id", "TRAIN"),
        ("cluster", "x\u200b"),
        ("template", "   "),
        ("text", ""),
        ("names", ["Ada", "ADA"]),
        ("verbs", ["go", None]),
    ]:
        changed = deepcopy(manifest)
        changed["test"][0][key] = value
        with pytest.raises(ValueError):
            p.freeze(changed)
    manifest["preservation"] = []
    with pytest.raises(ValueError, match="preservation"):
        p.freeze(manifest)
    del manifest["preservation"]
    with pytest.raises(ValueError, match="incomplete manifest"):
        p.freeze(manifest)


def test_precommitment_detects_input_order_stage_assignment_and_receipt_drift(manifest):
    manifest["test"].append(row("extra"))
    receipt = p.freeze(manifest)
    changed = deepcopy(manifest)
    changed["test"].reverse()
    for transform in ("order", "text", "stage", "membership"):
        if transform == "text":
            changed = deepcopy(manifest)
            changed["train"][0]["text"] += " "
        if transform == "stage":
            changed = deepcopy(manifest)
            changed["stages"]["selector"].append("calibration")
        if transform == "membership":
            changed = deepcopy(manifest)
            changed["test"].pop()
        with pytest.raises(ValueError, match="lock drift"):
            p.stage_rows(changed, receipt, "router")
        with pytest.raises(ValueError, match="lock drift"):
            p.blind_rows(changed, receipt, "test")
    receipt["splits"]["train"]["rows"] = True
    with pytest.raises(ValueError, match="lock drift"):
        p.verify(manifest, receipt)


def test_all_outcomes_counted_on_separate_preservation_panel(manifest):
    good = {
        "actor": "Aria",
        "recipient": "Hugo",
        "verb": "send",
        "item": "maps",
        "count": 3,
        "negative": False,
    }
    gold = {
        "ok": good,
        "miss": dict(good, count=1),
        "wrong": dict(good, verb="dispatch"),
        "skip": dict(good, negative=True),
    }
    manifest["preservation"] = [
        dict(row(k), names=["Aria", "Hugo"], verbs=[g["verb"]], cluster="one pair")
        for k, g in gold.items()
    ]
    lock = p.freeze(manifest)
    predictions = {"ok": good, "miss": None, "wrong": good, "skip": None}
    result = p.score(manifest, lock, "preservation", gold, predictions)
    assert [
        result[k] for k in ("rows", "correct", "failed", "abstained", "unsupported")
    ] == [4, 1, 1, 2, 2]
    assert result["by_support"]["unsupported"] == {
        "rows": 2,
        "correct": 0,
        "failed": 1,
        "abstained": 1,
    }
    for bad in (
        {"ok": good},
        dict(predictions, extra=None),
        dict(predictions, wrong=dict(good, negative=0)),
        dict(predictions, skip={}),
    ):
        with pytest.raises(ValueError):
            p.score(manifest, lock, "preservation", gold, bad)
    with pytest.raises(ValueError, match="provenance"):
        p.score(
            manifest,
            lock,
            "preservation",
            dict(gold, ok=dict(good, actor="Tess")),
            predictions,
        )


def test_cli_refuses_tampered_lock_and_duplicate_json(
    manifest, tmp_path, monkeypatch, capsys
):
    source, receipt = tmp_path / "input.json", tmp_path / "lock.json"
    source.write_text(json.dumps(manifest))
    monkeypatch.setattr(sys, "argv", ["ssm_partitions", "freeze", str(source)])
    p.main()
    receipt.write_text(capsys.readouterr().out)
    monkeypatch.setattr(
        sys, "argv", ["ssm_partitions", "verify", str(source), str(receipt)]
    )
    p.main()
    assert json.loads(capsys.readouterr().out) == p.freeze(manifest)
    receipt.write_text('{"lock":0,"lock":0}')
    with pytest.raises(SystemExit) as err:
        p.main()
    assert err.value.code == 2 and "duplicate JSON" in capsys.readouterr().err
    monkeypatch.setattr(sys, "argv", ["ssm_partitions", "audit", str(source)])
    manifest["test"][0]["authors"] = manifest["train"][0]["authors"]
    source.write_text(json.dumps(manifest))
    with pytest.raises(SystemExit) as err:
        p.main()
    assert err.value.code == 2 and json.loads(capsys.readouterr().out)["overlap"]
