"""Offline tests use invented fragments only. No WSJ source or identifiers."""

import pytest
import q67e_propbank as pb


def _receipt():
    tree = "( (S (NP (NNP A)) (VP (VBD received) (NP (NNS boxes)) (PP (IN from) (NP (NNP B)))) (. .)))"
    (leaves,) = pb._sentences(tree)
    text, spans = pb._surface(leaves)
    row = [
        "file",
        "0",
        "1",
        "gold",
        "receive.01",
        "vp--a",
        "0:1-ARG0",
        "1:0-rel",
        "2:1-ARG1",
        "3:1-ARG2-from",
    ]
    return text, pb._target(leaves, spans, row)


def _output(**overrides):
    frame = {
        "actor": "B",
        "recipient": "A",
        "item": "boxes",
        "verb": "receive",
        "negative": False,
    }
    return {"scope": "asserted", "frame": dict(frame, **overrides), "span": [0, 23]}


def test_receipt_maps_arg0_to_recipient():
    text, target = _receipt()
    assert text == "A received boxes from B ."
    assert target["roles"]["actor"] == {"from b", "b"}
    assert target["roles"]["recipient"] == {"a"}
    assert pb._metrics(target, [_output()])["triple_hits"] == 1
    reversed_order = pb._metrics(target, [_output(actor="A", recipient="B")])
    assert reversed_order["direction_hits"] == 0
    assert reversed_order["best_same_output_role_hits"] == 1


def test_matching_requires_assertion_anchor_lemma_and_joint_roles():
    _, target = _receipt()
    got = pb._metrics(target, [_output(actor="C"), _output(recipient="D")])
    assert got["best_same_output_role_hits"] == 2
    assert got["triple_hits"] == got["direction_hits"] == 0
    assert pb._metrics(target, [])["gold_records"] == 1
    for t in [
        dict(_output(), scope="defer"),
        dict(_output(), span=[3, 22]),
        _output(verb="give"),
    ]:
        got = pb._metrics(target, [t])
        assert got["matching_lemma"] == got["best_same_output_role_hits"] == 0


def test_empty_terminals_split_arguments_and_missing_pointer():
    tree = "( (S (NP (NNP B)) (VP (VBD sent) (NP (-NONE- *)) (NP (DT the) (NNS books))) (. .)))"
    (leaves,) = pb._sentences(tree)
    text, spans = pb._surface(leaves)
    assert text == "B sent the books ."
    assert spans[2] is None and spans[3] == (7, 10)
    assert pb._forms(leaves, "0:1*2:0", None) == {"b"}
    assert pb._forms(leaves, "3:0,4:0", None) == {"the books"}
    row = [
        "file",
        "0",
        "1",
        "gold",
        "send.01",
        "vp--a",
        "1:0-rel",
        "0:1*2:0-ARG0",
        "3:1-ARG1",
        "9:9-ARG2",
    ]
    bad = pb._metrics(pb._target(leaves, spans, row), [])
    assert bad["gold_records"] == bad["unresolved_records"] == 1


def test_untrusted_archive_blocks_intake(tmp_path):
    (tmp_path / "propbank.zip").write_bytes(b"x")
    with pytest.raises(ValueError, match="modified corpus"):
        pb.load(tmp_path)


def test_wrong_alignment_and_missing_spans(monkeypatch):
    text, target = _receipt()
    monkeypatch.setattr(pb, "_data", lambda _: ([({"text": text}, [target])], {}))
    with pytest.raises(ValueError):
        pb.score(None, [])
    with pytest.raises(ValueError, match="outside"):
        pb.score(None, [[dict(_output(), span=[0, 100])]])
    assert pb.score(None, [[]])["targets"]["matching_lemma"] == 0
