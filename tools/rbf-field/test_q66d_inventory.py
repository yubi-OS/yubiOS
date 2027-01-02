"""Reported routing and inventory limits are separate from correctness."""

import pytest
import q66d_inventory as audit
from q53_data import load

BASE = {
    "actor": "Hugo",
    "recipient": "Aria",
    "verb": "send",
    "item": "maps",
    "negative": False,
    "count": 2,
}


@pytest.mark.parametrize(
    "edit",
    [
        {"actor": "Hugo Brown"},
        {"recipient": "Hugo"},
        {"item": "crates"},
        {"day": "2032-02-02"},
        {"verb": "ship"},
        {"count": 0},
        {"count": 1},
        {"count": 25},
        {"count": 2.0},
        {"negative": 1},
    ],
)
def test_outside_vocabulary(edit):
    assert audit.supported(BASE)
    assert not audit.supported({**BASE, **edit})


def test_empty_menu_is_not_absence():
    assert audit.score([], [], None)["whole_exact"] == 0
    assert audit.score([], [BASE], 0)["false_event_on_empty"] == 1
    assert audit.score([BASE], [], None)["missed_supported_single"] == 1
    with pytest.raises(ValueError):
        audit.score([BASE], [], 0)


def test_verb_substitution_versus_selector_error():
    other = dict(BASE, verb="give")
    unseen = audit.score([dict(BASE, verb="ship")], [BASE, other], 0)
    assert unseen["unsupported_verb_replaced"] == unseen["verb_only"] == 1
    assert unseen["offered"] == unseen["wrong_despite_offer"] == 0
    known = audit.score([BASE], [BASE, other], 1)
    assert known["wrong_despite_offer"] == 1 and known["unsupported_verb_replaced"] == 0
    partial = audit.score([BASE, other], [BASE, other], 1)
    assert partial["whole_exact"] == 0 and partial["passive_literal"] == 1


def test_public_accounts():
    report = load(audit.RESULT)
    audit.validate(report)
    assert report["routes"]["all"] == {"event": 1955, "prose": 5}
    assert report["auxiliary_streams_excluded"] == 823
    v = report["counts"]["open"]
    assert v["reports"] == v["routed"] == v["verb_only"] == 8
    assert (
        v["representable"] == v["offered"] == v["selected"] == v["passive_literal"] == 0
    )
    report["counts"]["open"]["selected"] += 1
    with pytest.raises(ValueError):
        audit.validate(report)
