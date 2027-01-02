import json

import pytest

import q67_trace as trace


def test_recount():
    data = trace.run()
    assert data == json.loads((trace.OUT / "trace.json").read_text())
    family = data["family"]
    assert (family["rows"], family["selected"], family["receiver"]) == (143, 92, 88)
    assert (family["corrupted"], family["accidental"], family["outside"]) == (
        41,
        37,
        16,
    )
    for study, indices, changes in (
        ("first", 55, [89, 298, 339]),
        ("paired", 96, [13, 78]),
    ):
        assert data[study]["index_changes"] == indices
        assert [r["row"] for r in data[study]["sender_changes"]] == changes
    p = data["paired"]
    assert p["overlap"] == {"negative": 5, "roles": 51, "verb": 76}
    counts = p["totals"]["policy"]
    assert [counts[k] for k in ("faithful", "unrouted", "missed", "slots")] == [
        253,
        15,
        116,
        9161,
    ]


def test_commit_before_receiver():
    menu = ["Luca mailed 2 posters to Zane.", "Zane mailed 2 posters to Luca."]
    c = trace.commit(menu, 0)
    menu.reverse()
    assert c.caption == menu[1]
    assert trace.commit(menu, 1).menu_digest != c.menu_digest
    for i in (-1, 2, True, None):
        with pytest.raises(ValueError):
            trace.commit(menu, i)
    with pytest.raises(ValueError):
        trace.account(menu, "invented", None, menu[0])
    with pytest.raises(ValueError):
        trace.account(menu, None, menu[0], menu[0])
    loss = trace.account(menu, c.caption, None, c.caption)
    assert loss["corrupted"] == loss["missing_return"] == 1
    assert loss["faithful"] == 0
    assert trace.account(menu, menu[0], menu[1], menu[1])["accidental"] == 1
