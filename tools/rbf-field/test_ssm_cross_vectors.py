import json

import numpy as np
import pytest
import ssm_cross_route as geom
import ssm_cross_vectors as vectors
from q53_data import load, save
from ssm_cross_panel import ROOT, keys, panel, receipt, texts


def _complex(a):
    v = np.asarray(a)
    return v[..., 0] + 1j * v[..., 1]


def test_independent_trace_and_both_receipts():
    # Strip everything but the public routing fields. Interleave banks and
    # repeat one journal to check that indexing respects report multiplicity.
    stream = (r for r in panel() if r["split"] == "prose")
    fields = ("block", "split", "people", "stations", "verb", "lines")
    a, b = [{f: row[f] for f in fields} for row in (next(stream), next(stream))]
    c = {**a, "lines": a["lines"][::-1]}
    rows = [a, b, c, a]
    rng = np.random.default_rng(52)
    bank = {t: rng.normal(size=128) for t in texts(rows)}
    model = load(ROOT / "fit.json")
    out = vectors.packets([{"split": "train"}, *rows], bank, model)
    assert set(out) == {"prose"}
    assert out["prose"][0] == out["prose"][-1]
    for r, packet in zip(rows, out["prose"], strict=True):
        ref = keys(r)
        x = np.stack([bank[t] for t in ref])
        for i, line in enumerate(r["lines"]):
            t = [line, receipt(r, line, 0), receipt(r, line, 1)]
            k, erased, _ = geom.route(x, np.stack([bank[s] for s in t]))
            field = model["field"]
            lex = geom.observe(geom.lexical(ref, t), field)
            trace = _complex(packet["z"][i])
            np.testing.assert_allclose(trace[0], lex[0])
            np.testing.assert_allclose(trace[1:12], geom.observe(k[0], field))
            assert trace[12] == trace[11]
            np.testing.assert_allclose(_complex(packet["lex"][i]), lex[1:])
            np.testing.assert_allclose(
                _complex(packet["return"][i]), geom.observe(k[1:, -1], field)
            )
            scores = packet["scores"]
            assert scores["native_gibbs"][i] == pytest.approx(
                (geom.soft(64 * k[:1, 0]) @ geom.Y)[0]
            )
            assert scores["erased"][i] == pytest.approx(
                geom.observe(erased[0, -1], field).real
            )
            assert scores["swap"][i] == -trace[-1].real


@pytest.mark.parametrize("split", ["primary", "replica", "prose"])
def test_packet_format(split):
    model = load(ROOT / "fit.json")
    rows = [r for r in panel() if r["split"] == split][:3]
    rng = np.random.default_rng(416)
    bank = {t: rng.normal(size=128) for t in texts(rows)}
    packets = vectors.packets(rows, bank, model)[split]
    for row, p in zip(rows, packets, strict=True):
        n = len(row["lines"])
        z = _complex(p["z"])
        assert z.shape == (n, 13)
        assert _complex(p["lex"]).shape == _complex(p["return"]).shape == (n, 2)
        expected = geom.observe(geom.lexical(keys(row), row["lines"]), model["field"])
        np.testing.assert_allclose(z[:, 0], expected)
        np.testing.assert_array_equal(z[:, 11], z[:, 12])
        s = p["scores"]
        assert len(s) == 13 and all(len(x) == n for x in s.values())
        np.testing.assert_array_equal(s["field_adaptive"], z[:, 12].real)
        np.testing.assert_array_equal(s["swap"], -z[:, 12].real)
        for h in ("native", "field"):
            np.testing.assert_allclose(
                s[f"{h}_adaptive"], s[f"{h}_explicit"], atol=1e-12
            )
        assert all(
            p["check"][k] < 1e-12 for k in ("walsh_error", "equivariance", "explicit")
        )
        json.dumps(p, allow_nan=False)


def test_capture_guards(monkeypatch, tmp_path):
    save(tmp_path / "fit.json", {})
    save(tmp_path / "capture.json", load(ROOT / "capture.json"))
    monkeypatch.setattr(vectors, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="changed fit"):
        vectors.generate(tmp_path, tmp_path)
    (tmp_path / "fit.json").write_bytes((ROOT / "fit.json").read_bytes())
    monkeypatch.setattr(vectors.fit, "load_bank", lambda _: ([], ({}, {})))
    with pytest.raises(ValueError, match="changed capture"):
        vectors.generate(tmp_path, tmp_path)
    assert not list(tmp_path.glob("vectors-*"))
