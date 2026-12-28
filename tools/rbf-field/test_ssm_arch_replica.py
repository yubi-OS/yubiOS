"""Confirmation vocabulary, matched grammar and independent receiver tally."""

import numpy as np
import pytest
from ssm_arch_replica import registries, tally, templates
from ssm_cross_panel import panel, read_fields


def test_disjoint_registries():
    regs = registries()
    assert [r["block"] for r in regs] == list(range(100, 112))
    prior = list(panel())
    for key, count in (("people", 24), ("stations", 48), ("verb", 12)):

        def vocab(rows, key=key):
            return {
                word.lower()
                for r in rows
                for word in ([r[key]] if key == "verb" else r[key])
            }

        assert len(vocab(regs)) == count
        assert not vocab(regs).intersection(vocab(prior))
    regs[0]["people"].reverse()
    assert regs[0] != registries()[0]


def test_matched_clauses():
    seen = set()
    for r in registries():
        a, b = r["people"]
        v = r["verb"]
        for j, s in enumerate(r["stations"]):
            q = 2 + j
            fwd, rev = templates(a, b, v, q, s), templates(b, a, v, q, s)
            assert len(fwd) == len(rev) == 8
            for k, (line, other) in enumerate(zip(fwd, rev, strict=True)):
                assert line.replace(a, "#").replace(b, a).replace("#", b) == other
                assert line.count(a) == line.count(b) == line.count(s) == 1
                assert line.count(" " + v + " ") == 1
                assert line.count(f"{q} crates") == 1
                assert (line.index(a) < line.index(b)) == (k % 2 == 0)
                assert (f"by {a}" in line) == (k % 4 >= 2)
                assert read_fields(r, line) == read_fields(r, other) == (q, [j])
                assert line not in seen and other not in seen
                seen.update([line, other])


def test_direct_distance_and_oracle_disagree():
    # Old keys read the horizontal axis. The two reference receipts differ
    # vertically. The two horizontal success intervals have disjoint interiors.
    refs = np.tile(np.repeat([[1, 0], [-1, 0]], 4, axis=0), (2, 1))
    anchor = [[3, 4], [3, -4]]
    queries = np.array([[[4, 3], [1, -3]], [[-1, 3], [-4, -3]]])
    expected = {"pairs": 2, "zero": 0, "offset": 1, "chord": 2, "oracle": 1}
    assert tally(queries, anchor, refs) == expected
    assert tally(queries * 2, anchor, refs) == expected
    assert tally(queries, anchor[::-1], refs) == dict(expected, chord=0)


def test_open_left_closed_right_and_inversions():
    refs = np.tile(np.repeat([[1, 0], [-1, 0]], 4, axis=0), (2, 1))
    anchor = [[0, 1], [0, -1]]
    pairs = [[[1, 0], [0, -1]], [[0, 1], [-1, 0]], [[-1, 0], [1, 0]]]
    counts = tally(pairs, anchor, refs)
    assert counts["oracle"] == counts["zero"] == counts["offset"] == 1
    assert counts["chord"] == 1


def test_invalid_inputs():
    x, a, r = np.ones((2, 2, 8)), np.eye(2, 8), np.ones((16, 8))
    for args in (
        (x[:, 0], a, r),
        (x[:0], a, r),
        (x, a[:, :-1], r),
        (x, a, r[:-1]),
        (x, np.ones_like(a), r),
        (x, a * 0, r),
        (x * np.nan, a, r),
        (x, a, r * np.inf),
    ):
        with pytest.raises(ValueError):
            tally(*args)
