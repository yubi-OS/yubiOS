import numpy as np
import ssm_phase_q50 as m
from q53_data import load
from ssm_golden_panel import ROOT


def test_centered_parities():
    rng = np.random.default_rng(42)
    ref = m.old.unit(rng.normal(size=(3, 20, 32)))
    q = m.old.unit(rng.normal(size=(7, 32)))
    e, f, _ = m.features(q, ref)
    new, h, _ = m.features(q, ref[:, m.reader.FLIP])
    np.testing.assert_array_equal(e, new)
    for k in ("circle", "gated", "raw", "direct"):
        np.testing.assert_allclose(f[k], -h[k], atol=1e-12)
    np.testing.assert_allclose(f["gold"] - h["gold"], -f["circle"], atol=1e-12)
    assert f["gold"].shape == (7, 54)
    assert f["free"].shape == (7, 28)


def test_original_archive_and_blocks():
    z = load(ROOT / "centered.json")
    assert z["archive"]["primary"]["gated"]["pairs"] == 1195
    for name, b in z["fresh"].items():
        assert name in ("cleft", "entrant")
        assert b["gated"]["relabel_failures"] == 0
        assert b["gold"]["relabel_failures"] > 0
        for r in b.values():
            assert len(r["by_block"]) == 24 and r["pairs"] == sum(r["by_block"])
