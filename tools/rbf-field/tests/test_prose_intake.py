"""Synthetic private-directory exercises only. No study sources or human labels."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prose_intake as p
import q66d_annotations as a


def dump(path, value):
    path.write_text(json.dumps(value))


@pytest.fixture
def pool(tmp_path):
    for book in p.BOOKS:
        (tmp_path / (book + ".txt")).write_text("fictional " + book)
    records = []
    frame = {
        "providers": {"A": "fixture-A", "B": "fixture-B"},
        "books": {b: p.sha(tmp_path / (b + ".txt")) for b in p.BOOKS},
        "register": records,
    }
    (tmp_path / "grants").mkdir()
    raw = b"synthetic stub with no permissions"
    grant = hashlib.sha256(raw).hexdigest()
    (tmp_path / "grants" / grant).write_bytes(raw)
    for look in p.LOOKS:
        rows = []
        meta = {}
        for i in range(202):
            c = "A" if i < 101 else "B"
            k = f"{look}-{i}"
            rows.append(
                {
                    "id": k,
                    "text": "Synthetic document " + k,
                    "authors": ["author-" + k],
                    "links": ["thread-" + k],
                    "cluster": "cluster-" + k,
                    "collection": c,
                    "origin": "human",
                    "consent": "private-study-and-aggregate",
                    "license_sha256": grant,
                }
            )
            records.append({"id": k, "split": look, "collection": c, "excluded": None})
            meta[k] = {
                "created": "2026-09-27",
                "original": True,
                "language": "en",
                "text_sha256": hashlib.sha256(rows[-1]["text"].encode()).hexdigest(),
            }
        dump(tmp_path / (look + ".json"), rows)
        dump(tmp_path / (look + "-metadata.json"), meta)
    records.append(
        {
            "id": "rejected",
            "split": "test",
            "collection": "A",
            "excluded": "no_permission",
        }
    )
    dump(tmp_path / "frame.json", frame)
    dump(
        tmp_path / "development.json",
        [
            {
                "id": "early",
                "text": "development-only",
                "authors": ["reference"],
                "links": ["prior-thread"],
                "cluster": "prior-component",
            }
        ],
    )
    return tmp_path


def test_both_looks_sealed(pool):
    result = p.preflight(pool)
    assert result["excluded"] == 1
    assert result["plan"]["reader_scoring_authorized"] is False
    assert result["plan"]["simulated_joint"]["success"] == 0
    assert result["plan"]["simulated_joint"]["n"] == 1024
    for look, receipt in result["looks"].items():
        assert receipt["components"] == {"A": 100, "B": 100}
        assert receipt["custodian_freeze"] == a.freeze(p.read(pool / (look + ".json")))
    assert "Synthetic document" not in json.dumps(result)
    assert "fixture-A" not in json.dumps(result)


@pytest.mark.parametrize(
    "key,value",
    [
        ("authors", ["AUTHOR-TEST-80"]),
        ("authors", ["reference"]),
        ("links", ["prior-thread"]),
        ("cluster", "cluster-test-99"),
        ("links", ["thread-test-8"]),
        ("origin", "controlled"),
        ("consent", "other"),
    ],
)
def test_check_undrawn_documents_and_history(pool, key, value):
    path = pool / "replication.json"
    rows = p.read(path)
    selected = {row["id"] for row in a.sample(rows)}
    unselected = next(r for r in rows if r["id"] not in selected)
    unselected[key] = value
    dump(path, rows)
    with pytest.raises(ValueError):
        p.preflight(pool)


def test_grant_and_metadata(pool):
    grant = next((pool / "grants").iterdir())
    old = grant.read_bytes()
    grant.write_bytes(b"replacement")
    with pytest.raises(ValueError, match="grant"):
        p.preflight(pool)
    grant.write_bytes(old)
    path = pool / "test-metadata.json"
    v = p.read(path)
    v["test-1"]["created"] = "2025-12-24"
    dump(path, v)
    with pytest.raises(ValueError):
        p.preflight(pool)


def test_omitted_source_and_duplicate_keys(pool):
    path = pool / "frame.json"
    v = p.read(path)
    v["register"][-1]["excluded"] = None
    dump(path, v)
    with pytest.raises(ValueError, match="omitted"):
        p.preflight(pool)
    path.write_text('{"authors":[], "authors":["replaced"]}')
    with pytest.raises(ValueError, match="duplicate"):
        p.read(path)


def test_receipt_binds_order_and_redacts_errors(pool):
    lock = pool / "receipt.json"
    dump(lock, p.preflight(pool))
    cmd = [sys.executable, "-B", p.__file__, str(pool), "--verify", str(lock)]
    run = subprocess.run(cmd, capture_output=True, check=True)
    assert json.loads(run.stdout) == p.read(lock)
    path = pool / "frame.json"
    v = p.read(path)
    v["register"].reverse()
    dump(path, v)
    run = subprocess.run(cmd, check=False, capture_output=True)
    assert run.returncode == 2 and not run.stdout and b"fixture" not in run.stderr


def test_blank_forms_and_review_handoff(pool):
    forms = p.read(p.HERE / "intake/forms.json")
    assert set(forms["event"]) == set(a.FIELDS)
    assert set(forms["inventory_row"]) == a.SOURCE
    assert set(forms["development_row"]) == p.PROVENANCE
    receipt = p.preflight(pool)["looks"]["test"]["custodian_freeze"]
    rows = p.read(pool / "test.json")
    labels = {r["id"]: dict(forms["label"], state="missing") for r in a.sample(rows)}
    first = dict(
        forms["review"],
        custodian_freeze=receipt,
        human=True,
        blind=True,
        reviewer="fixture-one",
        labels=labels,
    )
    k = next(iter(labels))
    other = dict(forms["label"], state="absence", evidence=[[0, 3]])
    second = dict(first, reviewer="fixture-two", labels={**labels, k: other})
    disputed = a.intake(rows, first, second)
    assert disputed["disputes"] == 1
    choice = dict(forms["decision"], reason="fixture", label=labels[k])
    resolve = dict(
        forms["resolution"],
        custodian_freeze=receipt,
        human=True,
        blind=True,
        reviewer="fixture-three",
        passes=disputed["passes"],
        decisions={k: choice},
    )
    assert a.intake(rows, first, second, resolve)["gold"] == a.digest(labels)
