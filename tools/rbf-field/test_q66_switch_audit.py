"""Independent readback and signed decision checks for the Q66 comparison."""

import pytest
from q55b_generate import parse
from q66_switch_audit import ARMS, reason, verify
from q66_switch_run import orient


def test_sender_flip_exchanges_endpoints_and_is_an_involution():
    f = parse("Aria sent 3 maps to Hugo.")
    assert orient(f, "Aria") == f
    flipped = orient(f, "Hugo")
    assert flipped == parse("Hugo sent 3 maps to Aria.")
    assert orient(flipped, "Aria") == f
    with pytest.raises(ValueError):
        orient(f, "June")


def test_manual_switch_and_verb_error():
    f = parse("Aria sent 3 maps to Hugo.")
    alt = {**f, "verb": "mail"}
    assert reason(f, alt) == "verb"
    assert reason(orient(f, "Hugo"), alt) == "roles+verb"
    frames = [alt] + [f] * 28
    idx = dict.fromkeys(ARMS, 9)
    idx.update(q56_9=0, q65e_9=0, switch=0)
    trace = {key: {} for key in ARMS}
    step = {"indices": idx, "gains": {"switch": 0.15, "predicate": 0.05}}
    assert verify(frames, step, trace)["switch"] == alt
    step["indices"]["predicate"] = 0
    with pytest.raises(ValueError, match="gain disagrees"):
        verify(frames, step, trace)
    step["indices"]["q65e_9"] = 9
    with pytest.raises(ValueError, match="charged menu"):
        verify(frames, step, trace)


def test_missed_route_cannot_emit_feedback():
    missed = {"indices": {}, "gains": {}}
    assert verify([], missed, {}) == dict.fromkeys(ARMS)
    with pytest.raises(ValueError, match="missing route"):
        verify([], missed, {"q56_9": {}})


def test_audit_rejects_malformed_passive(tmp_path):
    from q53_data import save, sha
    from q66_switch_audit import audit

    text = "Aria sent 3 maps to Hugo."
    f = parse(text)
    stale = {**f, "actor": "Hugo"}
    rows = {
        "menu": [[text] * 29],
        "picks": [{"indices": dict.fromkeys(ARMS, 0), "gains": {}}],
        "delivery": [{key: {"passive": stale, "second": f} for key in ARMS}],
        "gold": [{"fact": f, "group": "example"}],
    }
    files = {}
    for name, data in rows.items():
        p = tmp_path / (name + ".json")
        save(p, data)
        files[p.name] = sha(p)
    save(tmp_path / "results.json", {"gold": files["gold.json"]})
    save(tmp_path / "receipts.json", {"files": files})
    with pytest.raises(ValueError, match="passive path"):
        audit(tmp_path)
