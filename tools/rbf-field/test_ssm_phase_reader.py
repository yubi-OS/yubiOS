import numpy as np
import pytest
import ssm_phase_reader as r


def test_masks():
    assert np.array_equal(r.H @ r.H, np.eye(8) * 8)
    assert np.array_equal(r.SIDE[r.FLIP], 1 - r.SIDE)
    h = np.random.default_rng(5).normal(size=(20, 20))
    a, b = r.components(h), r.components(h[:, r.FLIP])
    for k in ("raw", "V", "D", "direct", "odd"):
        np.testing.assert_allclose(a[k], -b[k], atol=1e-13)
    np.testing.assert_allclose((a["gold"] - b["gold"]) / 2, a["odd"], atol=1e-13)
    np.testing.assert_allclose(a["gold"], a["U"] + a["odd"])
    for x in r.components(np.ones((1, 20))).values():
        assert np.all(x == 0)


def test_single_probe():
    ref = np.eye(40).reshape(1, 2, 20, 40)
    q = ref[:, 1, 9:11, :]
    e, h = r.retrieve(ref, q)
    assert list(e) == [1, 1]
    np.testing.assert_array_equal(h[:1], r.retrieve(ref, q[:, :1])[1])
    with pytest.raises(ValueError):
        r.retrieve(ref, q * np.nan)
    with pytest.raises(ValueError):
        r.retrieve(ref[:, :, :10], q)
