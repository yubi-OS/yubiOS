import numpy as np
import pytest
import ssm_pi_cuts as cuts
import ssm_pi_phi as audit
from q53_data import load
from ssm_information import channel, intervention
from ssm_pi_stages import reference_shift, stage_metrics


def test_directed_search_and_early_cut():
    c = cuts.controls()
    assert (c["assignments"], c["masks"]) == (54, 22)
    for state in c["chain"]:
        independent = c["copy"][state]
        assert independent["zero_cuts"] == 22
        v = c["chain"][state]
        assert v["zero_cuts"] == 2
        assert v["directional"] == 0
        assert v["early_loss"] == pytest.approx(0.3901596952836)
        assert v["effective"] == pytest.approx(independent["effective"])
        assert c["ring"][state]["directional"] == pytest.approx(1.172634128758)
        assert c["ring"][state]["normalized"] == pytest.approx(1.172634128758 / 5)
    assert intervention(True)["min_point_bits"] == pytest.approx(0.556352, abs=1e-6)


def test_wires_randomized_independently():
    # The last input is copied into two different output slots.
    t = np.eye(8)[[0, 7] * 4]
    law = cuts.directed_channels(t)
    i = cuts.MASKS.index(((2, 0), (2, 1)))
    for j, r in enumerate(law[i]):
        assert np.allclose(r[j % 2 :: 2], 0.25)
        assert np.isclose(r.sum(), 1)
    assert np.allclose(cuts.directed_channels(channel(False)), channel(False))


def test_unreachable_and_nonsymmetric_transition():
    t = np.eye(8)[[0, 0, 0, 0, 4, 4, 4, 4]]
    r = cuts.evaluate(t)
    assert set(r) == {"000", "100"}
    for v in r.values():
        assert (
            v["p"] == 0.5
            and v["effective"] == 1
            and v["intrinsic_cause"] == 0.25
            and v["intrinsic_effect"] == 1
        )
        assert v["directional"] == 0


def test_invalid_channels():
    for t in [np.eye(7), np.eye(8) * 2, np.eye(8) * np.nan]:
        with pytest.raises(ValueError):
            cuts.evaluate(t)
    with pytest.raises(ValueError, match="independent"):
        cuts.evaluate(np.tile([0.5, 0, 0, 0, 0, 0, 0, 0.5], (8, 1)))


def test_context_only_offset():
    z = np.array([[7.0, 6.0], [9.0, -1.0], [-5.0, -6.0], [2.0, -1.0]])
    keys = [(str(x), str(x + 5)) for x in range(4)]
    y = reference_shift(z, keys)
    alternate = z.copy()
    alternate[1, 1] += 7
    assert reference_shift(alternate, keys)[1, 0] == y[1, 0]
    assert np.allclose(np.diff(z), np.diff(y))
    assert np.allclose(reference_shift(z[::-1], keys[::-1]), y[::-1])
    with pytest.raises(ValueError):
        reference_shift(z, [keys[0]] * 4)


def test_sender_bit_information_is_unsigned():
    gold = np.repeat([0, 1], 5)
    for sign, hits in [(1, 10), (-1, 0)]:
        result = stage_metrics(gold, sign * (1 - 2 * gold), True)
        assert result["correct"] == hits
        assert result["mi"] == result["conditional_bits"] == 1
    assert stage_metrics(gold, np.full(10, 1), True)["conditional_bits"] == 0


def test_source_check_and_aggregate_identity(tmp_path):
    path = tmp_path / "pi_phi.md"
    path.write_text("$$x$$\n" * 24)
    with pytest.raises(ValueError):
        audit.check_source(path)
    s, g, c = [
        load(audit.ARCHIVE / (a + ".json")) for a in ["stages", "geometry", "corpus"]
    ]
    audit.audit(s, g, c)
    assert (
        sum(
            x["calibration"]["cosine"]["other_receipts"]["both_correct"]
            for x in s.values()
        )
        == 324
    )
    assert sum(x["channels"]["separate"]["assignments"] for x in s.values()) == 41760
    g["primary"]["readers"]["field"]["correct"] += 1
    with pytest.raises(ValueError, match="receiver"):
        audit.audit(s, g, c)


def test_single_query_receiver():
    from ssm_cross_route import Y
    from ssm_pi_stages import fixed_receiver

    keys = np.column_stack([Y, np.ones(16)])
    anchor = np.array([[1.0, 0.0], [0.0, 1.0]])
    read = fixed_receiver(keys, anchor)
    assert read([4.0, 3.0]) > 0 and read([1.0, 5.0]) < 0
    assert read([40.0, 30.0]) == pytest.approx(read([4.0, 3.0]))
    swapped = fixed_receiver(keys, anchor[::-1])
    assert read([1.0, 2.0]) == pytest.approx(swapped([1.0, 2.0]))
    with pytest.raises(ValueError):
        read(anchor)
    with pytest.raises(ValueError):
        read(np.zeros(2))
