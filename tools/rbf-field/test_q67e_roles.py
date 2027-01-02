"""Offline safeguards for the FAMuS role projection. No real text in CI."""

import pytest
import q67e_roles as q


def record():
    report = {
        "doctext": "Aria gave Hugo maps.",
        "frame-trigger-span": ["gave", 5, 8],
        "role_annotations": {
            "Donor": [["Aria", 0, 3]],
            "Recipient": [["Hugo", 10, 13]],
            "Theme": [["maps", 15, 18]],
        },
    }
    return {
        "frame": "Transfer",
        "bool_platinum": True,
        "report_dict": report,
        "source_dict": {
            "doctext": report["doctext"],
            "role_annotations": report["role_annotations"],
        },
    }


def pick(actor="Aria", recipient="Hugo", item="maps", scope="asserted", span=(0, 19)):
    return {
        "frame": {"actor": actor, "recipient": recipient, "item": item},
        "scope": scope,
        "span": list(span),
    }


def test_authorized_roles_from_a_single_trigger_anchored_frame():
    trace = [pick(actor=" ARIA ", span=(5, 9))]
    got = q._score([record()], [trace, trace])
    assert got["transfer_pairs"] == got["transfer_expert_pairs"] == 1
    assert got["all"]["report"]["traced_trigger"] == 1
    for side in q.SIDES:
        m = got["transfer"][side]
        assert (
            m["direction_hits"]
            == m["triple_hits"]
            == m["q55_triples_in_inventory"]
            == 1
        )
        assert m["best_same_output_role_hits"] == 3


def test_no_pooling_and_no_credit_for_deferred_answer():
    mixed = [pick(actor="David"), pick(recipient="Ravi"), pick(scope="defer")]
    traces = [mixed, [pick("Hugo", "Aria")]]
    got = q._score([record()], traces)["transfer"]
    assert got["report"]["actor_hit"] == got["report"]["recipient_hit"] == 1
    assert got["report"]["best_same_output_role_hits"] == 2
    for m in got.values():
        assert m["direction_hits"] == m["triple_hits"] == 0
    assert got["source"]["best_same_output_role_hits"] == 1


def test_unlabeled_and_deferred_are_distinct_from_negative_examples():
    example = record()
    del example["report_dict"]["role_annotations"]["Theme"]
    result = q._score([example], [[pick()], [pick(scope="defer")]])
    report, source = result["transfer"].values()
    assert report["direction_hits"] == 1
    assert report["labeled_roles"] == 2
    assert report["labeled_triples"] == report["triple_hits"] == 0
    assert source["with_assertion"] == source["direction_hits"] == 0
    assert result["all"]["source"]["with_trace"] == 1


def test_source_unanchored_mention_does_not_establish_report_alignment():
    trace = [pick(span=(5, 8))]
    got = q._score([record()], [trace, trace])
    assert got["all"]["report"]["traced_trigger"] == 0
    assert got["transfer"]["report"]["triple_hits"] == 0
    assert got["transfer"]["source"]["triple_hits"] == 1


def test_do_not_treat_other_frames_as_negative_transfer_labels():
    example = dict(record(), frame="Other")
    got = q._score([example], [[pick()], []])
    assert got["transfer_pairs"] == 0
    assert got["all"]["report"]["with_assertion"] == 1
    assert all(not m for m in got["transfer"].values())


def test_changed_input_and_invalid_spans_fail_closed(tmp_path):
    p = tmp_path / "invented.jsonl"
    p.write_text("{}\n")
    with pytest.raises(ValueError, match="wrong FAMuS"):
        q.load(p)
    with pytest.raises(ValueError, match="one trace"):
        q._score([record()], [[]])
    with pytest.raises(ValueError, match="outside"):
        q._score([record()], [[pick(span=(-1, 10))], []])
    changed = record()
    changed["report_dict"]["frame-trigger-span"][1] += 1
    with pytest.raises(ValueError, match="disagree"):
        q._score([changed], [[], []])
