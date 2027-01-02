"""Lexical extension boundaries, input rejection and legacy interoperability."""

import hashlib
import math
import struct

import numpy as np
import pytest
import q66d_lexical as l
import ssm_codec as old
import vector_codec as rbf

VECTOR = np.random.default_rng(263).uniform(-0.2, 0.2, 1024).astype("<f4")
TEXT = "Δ. 4 maps to Jo.\nJo → Nia"
EXAMPLE = l.Evidence("test/v1", "ids:1", ((0, 1.0), (2**32 - 1, 0.5), (0, 0.25)))


@pytest.mark.parametrize("compact", [False, True])
def test_legacy_absent_empty_and_repeated(compact):
    baseline = old.pack(TEXT, VECTOR, compact)
    assert l.pack(TEXT, VECTOR, compact) == baseline
    assert l.unpack(baseline)[2] is None
    for evidence in (EXAMPLE, EXAMPLE._replace(terms=()), l.proxy(TEXT)):
        packet = l.pack(TEXT, VECTOR, compact, lexical=evidence)
        text, x, returned = l.unpack(packet)
        assert text == TEXT and returned == evidence
        assert x.tobytes() == old.unpack(baseline)[1].tobytes()
        assert l.HEADER.unpack_from(packet)[2] == 1
        with pytest.raises(ValueError):
            old.unpack(packet)


def test_float_and_armored_rbf1():
    for packet in (rbf.encode(VECTOR[None]), old.armor(VECTOR)):
        text, x, terms = l.unpack(packet)
        assert text is None and terms is None and x.tobytes() == VECTOR.tobytes()
    with pytest.raises(ValueError):
        l.unpack(rbf.encode(np.vstack([VECTOR, VECTOR])))


@pytest.mark.parametrize(
    "bad",
    [
        ((-1, 1.0),),
        ((True, 1.0),),
        ((2**32, 1.0),),
        ((0, math.nan),),
        ((1, -1.0),),
        ((1, math.inf),),
        ((1, 0.0),),
        ((1, 1e-60),),
        ((1, 1e39),),
        ((1, 0.1),),
        ((1, True),),
        ((1, 0.5),) * (l.MAX_TERMS + 1),
        [1],
        ((1,),),
    ],
)
def test_invalid_pairs(bad):
    with pytest.raises(ValueError):
        l.pack(TEXT, VECTOR, lexical=EXAMPLE._replace(terms=bad))


@pytest.mark.parametrize("bad", ["", "bad name", "名", "x" * 129, "x\n"])
def test_invalid_identity(bad):
    for key in ("tokenizer", "model"):
        with pytest.raises(ValueError):
            l.pack(TEXT, VECTOR, lexical=EXAMPLE._replace(**{key: bad}))


def test_malformed_or_inconsistent_sidecar():
    packet = l.pack(TEXT, VECTOR, lexical=EXAMPLE)
    body = bytearray(packet[: -old.TAG])
    for invalid in (
        packet[:-1],
        packet + b"x",
        packet[:8],
        packet[3:],
        bytes(body) + bytes(old.TAG),
    ):
        with pytest.raises(ValueError):
            l.unpack(invalid)
    for index, value in [
        (4, 3),
        (4, 4),
        (5, 2),
        (10, 0),
        (14, 255),
        (l.HEADER.size + 10, 0),
    ]:
        tampered = body.copy()
        tampered[index] = value if value != body[index] else 1
        with pytest.raises(ValueError):
            l.unpack(bytes(tampered) + hashlib.sha256(tampered).digest())
    body[-4:] = struct.pack("<f", math.nan)
    with pytest.raises(ValueError):
        l.unpack(bytes(body) + hashlib.sha256(body).digest())


def test_boundaries_and_proxy_limit():
    with pytest.raises(ValueError):
        l.proxy("word " * (l.MAX_TERMS + 1))
    full = EXAMPLE._replace(terms=((17, 2**-149),) * l.MAX_TERMS)
    assert l.unpack(l.pack("", VECTOR, lexical=full))[2] == full


def test_proxy_order_is_preserved_but_bag_cosine_loses_it():
    one = l.proxy("Aria sent 2 maps to Hugo.")
    two = l.proxy("Hugo sent 2 maps to Aria.")
    assert one != two and l.similarity(one, two) == pytest.approx(1.0)
    assert l.similarity(one, None) is None
    assert l.similarity(one, l.proxy("!!!")) is None
    with pytest.raises(ValueError):
        l.similarity(one, EXAMPLE)


def test_receipt_has_only_score_differences_and_known_modes():
    from pathlib import Path

    from q53_data import load, sha

    root = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66d"
    path = root / "lexical-differences.json"
    saved = load(root / "lexical.json")
    assert saved["differences"] == sha(path)
    rows = load(path)
    assert len(rows) == 224
    fields = {
        "one_minus_compact_cosine",
        "max_absolute_archive_shift",
        "compact_minus_original_at_q65e",
        "max_absolute_menu_shift",
        "compact_winner_minus_q65e",
        "dense_gap_for_fused_choice",
        "lexical_gap_for_fused_choice",
    }
    for row in rows.values():
        assert set(row) in (fields, {"one_minus_compact_cosine"})
        assert all(
            type(x) is float and math.isfinite(x) and abs(x) <= 2 for x in row.values()
        )
        assert row.get("dense_gap_for_fused_choice", 0) <= 1e-10
        assert (
            row.get("dense_gap_for_fused_choice", 0)
            + 0.1 * row.get("lexical_gap_for_fused_choice", 0)
            >= -1e-10
        )
    assert sum(len(r) > 1 for r in rows.values()) == 216
    for mode, stats in saved["packets"].items():
        assert stats["records"] == stats["exact_text"] == 224
        if mode.startswith("lossless"):
            assert stats["exact_cls"] == 224
        if mode.endswith("_lexical"):
            assert stats["exact_terms"] == 224
