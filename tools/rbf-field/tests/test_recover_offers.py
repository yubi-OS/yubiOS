"""Check contrast order, incomplete evidence and independent archive failure paths."""

import numpy as np
import pytest
import recover_offers as r
from restore_early import join, single


def test_offsets_and_missing_rows(tmp_path):
    x = np.eye(2, 1024, dtype="<f4")
    receipt = r.record(
        tmp_path,
        "demo",
        [r.digest("one"), r.digest("two")],
        x,
        [[1, 0], []],
        x,
        ["A", "B"],
        ["test"],
        [[1], []],
        {},
    )
    assert receipt["empty"] == 1 and receipt["picks"] == 1
    with np.load(tmp_path / "demo.npz", allow_pickle=False) as data:
        a = dict(data)
    np.testing.assert_array_equal(a["delta"], [0, 1])
    np.testing.assert_array_equal(a["ptr"], [0, 2, 2])
    np.testing.assert_array_equal(a["pick"], [[1], [-1]])
    for key, value in [
        ("offer", -1),
        ("delta", 1),
        ("pick", 2),
        ("first", float("nan")),
    ]:
        changed = a[key].copy()
        changed[0] = value
        with pytest.raises(ValueError):
            r.check({**a, key: changed})


def test_reference_or_query_corruption():
    for b in [bytes(4096), np.full(1024, np.inf, "<f4").tobytes(), bytes(4095)]:
        with pytest.raises(ValueError):
            r.matrix(b)


def test_reassembly_rejects_missing_and_changed_parts(tmp_path):
    digest = r.sha(b"abc")
    (tmp_path / "kit.part-00").write_bytes(b"abc")
    sums = tmp_path / "sums"
    sums.write_text(f"{digest}  kit.part-00\n")
    assert join(tmp_path, "sums", "kit") == b"abc"
    (tmp_path / "kit.part-00").write_bytes(b"def")
    with pytest.raises(ValueError):
        join(tmp_path, "sums", "kit")
    sums.write_text(f"{digest}  kit.part-01\n")
    with pytest.raises(ValueError):
        join(tmp_path, "sums", "kit")
    with pytest.raises(ValueError):
        single("../kit")
