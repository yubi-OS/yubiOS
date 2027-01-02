from collections import Counter

import numpy as np
import pytest
from q53_data import load
from q55b_generate import parse
from q62_context import fit
from q62_events import decode_scoped
from q63_delivery import LINKS, quoted
from q63_identity import predict
from q63_panel import PANELS, VIEWS, generate
from q63_predicate import AllVerbs
from q63_score import changes


def test_groups():
    rows = list(generate())
    assert len({r["text"] for r in rows}) == 2560
    groups = Counter((r["panel"], r["block"], r["position"], r["noise"]) for r in rows)
    assert groups == {
        (p, i, k, s): 16 for p in PANELS for i in range(16) for k, s in VIEWS
    }
    for i in range(0, len(rows), 10):
        g = rows[i : i + 10]
        assert all(r["gold"] == g[0]["gold"] for r in g)
        assert all(r["proposal"] != r["gold"]["verb"] for r in g)
        for lead, tail in ((1, 3), (2, 4), (6, 8), (7, 9)):
            a = g[lead]["text"].lower().strip(".").split(", ", 1)
            b = g[tail]["text"].lower().strip(".").rsplit(", ", 1)
            assert a == b[::-1]


def test_unpaired_rejected():
    with pytest.raises(ValueError, match="unpaired"):
        changes(
            [
                {
                    "noise": "yes",
                    "block": 0,
                    "form": 0,
                    "flip": False,
                    "neg": True,
                    "position": "first",
                }
            ],
            "q63_29",
            "flip",
        )


def test_carriers_from_original():
    rows = load(LINKS)
    assert len({r["text"] for r in rows}) == 72
    for r in rows:
        a, b = quoted(r["text"])
        assert parse(a) == parse(b)


def test_defer_keeps_offsets_and_ambiguity():
    class Cache:
        def get(self, texts):
            return {t: np.zeros(1024) for t in texts}

    class Generator:
        def propose(self, x):
            return {"route": "other", "options": []}

    text = "Hugo sold 2 coins to June. Hugo sold June 2 coins."
    result = decode_scoped(
        text,
        fit(),
        Generator(),
        Cache(),
        object(),
        candidates=AllVerbs,
        relation_reader=predict,
    )
    assert not result["verified"]
    assert result["identity"] == "unknown"
    assert result["possible_partitions"] == [[[0], [1]], [[0, 1]]]
    for m in result["mentions"]:
        a, b = m["span"]
        assert m["text"] == text[a:b] and not m["verified"]
        assert m["frame"] is None and not m["options"]
