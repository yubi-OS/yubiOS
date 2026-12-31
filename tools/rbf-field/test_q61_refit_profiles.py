"""The CPU profile can select only an exact, precomputed weight digest."""

import json

import pytest
import refit_profiles as refs
from nexus_replay import compare


def test_select_before_refitting():
    cpu = {"AVX2": True, "FMA3": True, "AVX512_SKX": True}
    assert refs.profile(cpu, "AVX512_SKX") == "avx512"
    assert refs.profile(cpu, "AVX2") == "avx2"
    with pytest.raises(RuntimeError):
        refs.profile(cpu, "unknown")
    with pytest.raises(RuntimeError):
        refs.profile(dict(cpu, AVX512_SKX=False), "AVX512_SKX")
    with pytest.raises(RuntimeError):
        refs.profile(dict(cpu, FMA3=False), "AVX2")


def test_only_fitted_weight_digests_can_differ():
    pairs = refs.PINS["weights"]
    seen = set()
    for name, spec in refs.PINS["records"].items():
        path = refs.DATA / name
        archived = path.read_bytes()
        assert refs.reference(path) == archived
        other = refs.reference(path, avx2=True)
        for key in spec["weights"]:
            pair = pairs[key]
            before, after = pair["avx512"].encode(), pair["avx2"].encode()
            assert before != after and other.count(after) == 1
            assert len(bytes.fromhex(pair["avx2"])) == 32
            other = other.replace(after, before)
            seen.add(key)
        assert other == archived == path.read_bytes()
    assert seen == set(pairs) and len(seen) == 7


def test_changed_archive_rejected_on_both_profiles(monkeypatch, tmp_path):
    path = tmp_path / "q61/audit.json"
    path.parent.mkdir()
    original = (refs.DATA / "q61/audit.json").read_bytes()
    path.write_bytes(original.replace(b'"rows":704', b'"rows":703'))
    monkeypatch.setattr(refs, "DATA", tmp_path)
    for avx2 in (False, True):
        with pytest.raises(ValueError, match="Changed archived"):
            refs.reference(path, avx2=avx2)


def test_wrong_weight_or_changed_prediction_fails():
    path = refs.DATA / "q61/challenge-results.json"
    avx2 = json.loads(refs.reference(path, avx2=True))
    for other in (
        json.loads(refs.reference(path)),
        dict(avx2, weights_sha256="0" * 64),
        dict(avx2, predictions={}),
    ):
        with pytest.raises(ValueError):
            compare(other, avx2, "challenge")
