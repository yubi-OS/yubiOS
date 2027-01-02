"""Check that fusion cannot reassign a transfer or treat a stance as proof."""

import numpy as np
import pytest
from q60_acquire import expand
from q62_fusion import Fusion
from q62_identity import relation, relation_model
from q62_matched import generate
from q62_modifier import generate_modified
from q62b_recount import _group
from test_q62_workflow import menu, model


def test_fusion_switches_only_verb(tmp_path):
    model(tmp_path)
    q = Fusion(tmp_path, gate=np.zeros(1025))
    row = np.eye(1, 1024)[0]
    v = np.roll(np.eye(13, 1024), 1, axis=1)
    g = expand(menu())
    before = q.select(row, g, v)
    assert before["index"] == 0
    q.gate[-1] = 0.5
    after = q.select(row, g, v)
    assert after["frame"] == dict(before["frame"], verb="give")
    assert not after["verified"] and after["reason"] == "verb-fusion"
    v[0] = row
    assert q.select(row, g, v)["index"] == 0
    with pytest.raises(ValueError):
        Fusion(tmp_path, gate=np.zeros(1024))
    with pytest.raises(ValueError):
        Fusion(tmp_path, gate=np.full(1025, np.nan))


@pytest.mark.parametrize(
    ("hint", "expected"),
    [
        ("The same transfer.", "same"),
        ("Two transactions.", "distinct"),
        ("The same sender.", "unknown"),
        ("Possibly a separate transfer.", "unknown"),
        ("Not the same exchange.", "unknown"),
        ("", "unknown"),
    ],
)
def test_only_explicit_relations(hint, expected):
    text = "one. two. " + hint
    spans = [{"span": [0, 3]}, {"span": [5, 8]}]
    local = relation_model()
    assert relation(local, text, spans) == expected
    assert relation(local, text, spans[:1]) == "none"


def test_identical_cores_for_one_word_intervention():
    rows = list(generate_modified())
    assert len(_group(rows, modifier=True)) == 512
    for r, m in zip(generate(), rows, strict=True):
        assert dict(m, text=m["text"].replace("actually ", "")) == r
    rows[0] = next(generate())
    with pytest.raises(ValueError, match="missing modifier"):
        _group(rows, modifier=True)
