"""Test the registered sender exception without any evaluation reports."""

import numpy as np
import pytest
import q65d_confirm_reader as confirmation
import q65d_dual_reader as dual
import q65d_reader as primary
import ssm_weights
from q65_run import DEFAULT
from test_q65_reader import menu


@pytest.mark.parametrize("order", [-10.0, 0.0, 10.0])
def test_release_needs_strict_sum(order):
    assert not dual.release((-0.25, 0.25, order))
    assert not dual.release((0.25, -0.2, order))
    assert dual.release((-0.5, 0.2, order))


@pytest.mark.parametrize("width", [9, 29])
def test_preserve_or_release(tmp_path, width):
    path = tmp_path / "weights"
    ssm_weights.install(path, replay=True)
    original, free, guarded = [
        m.Reader(path, DEFAULT.root / "q65.npz") for m in (primary, confirmation, dual)
    ]
    for model in (original, free, guarded):
        model.fields[:, 40:] = 0
        model.intercept[40:] = [1, 0, 0, 0, 0, 0]
    rng = np.random.default_rng(65342)
    options = menu(width)
    paths = set()
    for _ in range(96):
        row = rng.normal(size=1024)
        keys = rng.normal(size=(width, 1024))
        old = original.select(row, options, keys)
        new = guarded.select(row, options, keys)
        ref = free.select(row, options, keys)
        allowed = width == 29 and sum(old["stock_margins"][:2]) < 0
        expected = ref if allowed else old
        assert new == dict(expected, selector="q65d-dual")
        if old["sender_locked"] and not ref["sender_locked"]:
            paths.add(allowed)
    assert paths == ({True, False} if width == 29 else set())
