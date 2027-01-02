"""No held-out examples. Verify the disagreement rule and the original path."""

import numpy as np
import pytest
import q65d_confirm_reader as confirm
import q65d_guard_audit as audit
import q65d_reader
import ssm_weights
from q65_run import DEFAULT
from test_q65_reader import menu


@pytest.fixture(scope="module")
def readers(tmp_path_factory):
    path = tmp_path_factory.mktemp("kit") / "weights"
    ssm_weights.install(path, replay=True)
    return tuple(
        t.Reader(path, DEFAULT.root / "q65.npz") for t in (q65d_reader, confirm)
    )


@pytest.mark.parametrize("mass", [0.0, 1.0])
@pytest.mark.parametrize("width", [9, 29])
def test_veto_only_on_agreement(readers, mass, width):
    a, b = readers
    for r in readers:
        r.fields[:, 40:] = 0
        r.intercept[40:] = [mass, 0, 0, 0, 0, 0]
    rng = np.random.default_rng(6432211)
    proposal = menu(width)
    full = menu(29)
    assert proposal["options"] == full["options"][:width]
    frames = [o["frame"] for o in full["options"]]
    exercised = 0
    for _ in range(32):
        row = rng.normal(size=1024)
        vectors = rng.normal(size=(29, 1024))
        old = a.select(row, proposal, vectors[:width])
        new = b.select(row, proposal, vectors[:width])
        assert new["selector"] == "q65d-confirm" and not new["verified"]
        if width == 9 or not old["sender_locked"]:
            assert new == dict(old, selector="q65d-confirm")
            continue
        ref = b.refit.select(row, proposal, vectors)
        same = ref["frame"]["actor"] == old["frame"]["actor"]
        assert new["sender_locked"] == same
        if same:
            assert old["index"] == new["index"]
            continue
        exercised += 1
        _, results, _ = list(audit.variants(a, row, frames, vectors))[-1]
        assert results["unlocked"] == new["index"]
    if width == 29 and mass == 1:
        assert exercised > 0
