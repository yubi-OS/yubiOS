"""Regression controls for joint answers, oracle independence and paid pruning."""

import json
from itertools import product

import pytest
import q67_oracle as q


def test_hall_requires_distinct_compatible_slots():
    first, second = [q.hall_control(p) for p in ("MMMN", "MMNN")]
    assert (first["partitions"], first["capped"]) == (15, 14)
    assert (second["partitions"], second["capped"]) == (15, 14)
    assert len(first["feasible"]) == 11
    assert len(second["feasible"]) == 12
    assert "0120" not in first["feasible"]
    assert "0120" in second["feasible"]


def test_projections_would_stop_before_the_joint_answer():
    answers = {q.oracle((2, 4, a, b)) for a, b in product((0, 1), repeat=2)}
    assert len(answers) == 2
    assert len({q.marginals(j) for j in answers}) == 1
    assert q.reader.lookup((2, 4, None, None))[0] is None
    joint = q.oracle((2, 4, 1, 1))
    assert joint == (("00", False), ("00", True), ("01", False))
    assert ("01", True) in set(product(*q.marginals(joint))) - set(joint)


def test_pending_conflict_unknown_and_no_hidden_read():
    def fail_if_called(_):
        raise AssertionError("read past budget")

    assert q.acquire_slots(2, fail_if_called, budget=0) == (None, ())
    # There is no fourth value in this callback. A stop is mandatory at three.
    conflict, trace = q.acquire_slots(2, (0, 1, 1).__getitem__, budget=4)
    assert conflict == ()
    assert len(trace) == 3
    incomplete, _ = q.acquire_slots(2, (0, 1).__getitem__, budget=2)
    assert incomplete is None
    unknown, _ = q.acquire_slots(2, (2, 2, 0, 0).__getitem__, budget=4)
    assert unknown and q.reader.verdict(unknown) == "unknown"


def test_invalid_input_cannot_certify():
    with pytest.raises(ValueError, match="budget"):
        q.acquire_slots(2, lambda _: 0, budget=-1)
    with pytest.raises(ValueError, match="invalid disclosure"):
        q.acquire_slots(3, lambda _: True, budget=1)
    with pytest.raises(ValueError, match="outside bounded"):
        q.acquire_slots(5, lambda _: 0, budget=1)


def test_broken_receipt_is_not_a_conflict():
    bundle, _ = q.fixture.make(2, 0)
    bundle["records"][min(bundle["records"])]["body"]["text"] += " edit"
    result = q.reader.discover(bundle, policy="fixed")
    assert result["joint"] is None
    assert result["reason"] == "invalid receipt"
    assert result["cost"] == 12
    with pytest.raises(ValueError, match="unverified body"):
        q.scan_all(q.CountingStore(bundle))


def test_verified_joint_cannot_gain_an_invented_pair():
    bundle, _ = q.fixture.make(2, 9)
    result = q.reader.discover(bundle, policy="fixed")
    assert q.reader.verify_proof(bundle, result)
    before = q.marginals(result["joint"])
    assert ["01", False] not in result["joint"]
    result["joint"].append(["01", False])
    result["joint"].sort()
    assert q.marginals(result["joint"]) == before
    assert not q.reader.verify_proof(bundle, result)
    assert not q.reader.replay(bundle, result)


def test_exhaustive_receipt_and_charges():
    result = q.run()
    assert result == json.loads(q.RESULT.read_text())
    rows = list(result["logical"].values())
    assert sum(r["complete"] for r in rows) == 6192
    assert sum(r["histories_including_complete"] for r in rows) == 25137
    assert [r["verdicts"]["inconsistent"] for r in rows] == [8, 132, 1304]
    assert [r["strict_projection_losses"] for r in rows] == [9, 39, 218]
    assert [r["marginal_stop_traps"] for r in rows] == [18, 25, 128]
    assert sum(r["all_slot_reads"] for r in rows) == 36000
    assert sum(r["certified"]["ordered"]["total_reads"] for r in rows) == 33666
    assert sum(r["certified"]["adaptive"]["total_reads"] for r in rows) == 31028
    journal = result["journals"]
    assert (
        journal["verified_and_replayed"] == journal["deferred_one_credit_short"] == 384
    )
    assert (journal["fixed_pruned_credits"], journal["full_credits"]) == (28008, 31488)
