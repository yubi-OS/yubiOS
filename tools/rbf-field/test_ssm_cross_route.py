import numpy as np
import pytest
import ssm_cross_fit as fit
import ssm_cross_route as route
from ssm_cross_panel import panel


def test_blind():
    rng = np.random.default_rng(41)
    x = rng.normal(size=(24, 128))
    k, a, info = route.route(x[:16], x[16:])
    k0, b, _ = route.route(x[:16], x[16:17])
    assert k.shape == (8, 11, 16)
    np.testing.assert_allclose(k[:1], k0, atol=1e-12)
    np.testing.assert_allclose(a[:1], b, atol=1e-12)
    assert info["walsh_error"] < 1e-12
    np.testing.assert_allclose(k[:, 7], k[:, 8], atol=1e-12)
    np.testing.assert_allclose(k[:, 9:].sum(2), 1)
    with pytest.raises(ValueError):
        route.route(x[:16] * 0, x[16:])


def test_symmetry_and_real_twin():
    rng = np.random.default_rng(52)
    x = rng.normal(size=(30, 16))
    m = route.train(x, np.arange(len(x)) % 2)
    a = route.read(x, m)
    b = route.read(x[:, route.SWAP], m)
    np.testing.assert_allclose(a["adaptive"], a["explicit"], atol=1e-12)
    for arm in ["linear", "adaptive", "real_gate"]:
        np.testing.assert_allclose(a[arm], -b[arm], atol=1e-12)
    np.testing.assert_allclose(a["magnitude"], b["magnitude"])
    assert np.isfinite(route.observe(x * 0, m)).all()


def test_population():
    assert fit.fixture() == 4840
    bad = [r for r in panel() if r["split"] != "train"]
    with pytest.raises(ValueError):
        fit.fit(bad, {})
