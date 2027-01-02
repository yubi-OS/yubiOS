"""Only invented, token-spaced fragments. Never read the evaluation set."""

import pytest
import q67e_partial as part
import q67e_propbank as pb


@pytest.mark.parametrize(
    "text,lemma",
    [
        ("Alix sent the maps to Jo .", "send"),
        ("Alix has not given Jo the maps .", "give"),
        ("Jo was lent the maps by Alix .", "lend"),
        ("the maps were shown to Jo by Alix .", "show"),
        ("Alix may sell Jo the maps .", "sell"),
        ("the maps could have been mailed by Alix to Jo .", "mail"),
        ("Jo received the maps from Alix .", "receive"),
        ("the maps were received from Alix by Jo .", "receive"),
    ],
)
def test_exact_substrings_only(text, lemma):
    (p,) = part.infer(text)
    assert p["verb"] == lemma
    assert p["roles"] == {"actor": "Alix", "recipient": "Jo", "item": "the maps"}
    assert not {"scope", "count", "negative", "frame", "day", "truth"} & p.keys()
    for k, (a, b) in p["role_spans"].items():
        assert text[a:b] == p["roles"][k]
    assert part.FORMS == pb.FORMS


def test_no_placeholder_and_independent_mentions():
    a, b = part.infer("Alix gave her a cap and Jo lent him two pens .")
    assert a["roles"] == {"actor": "Alix", "item": "a cap", "recipient": "her"}
    assert b["roles"] == {"actor": "Jo", "item": "two pens", "recipient": "him"}
    assert part.infer("a draft was sent to me .")[0]["roles"] == {
        "item": "a draft",
        "recipient": "me",
    }
    assert part.infer("the maps were given .")[0]["roles"] == {}
    assert part.infer("an old record sent by Jo .")[0]["roles"] == {}
    assert part.infer("Jo received .")[0]["roles"] == {"recipient": "Jo"}
    assert not part.infer("Alix requested an update .")


def test_unmarked_abstentions_mismatches_and_joint_roles():
    target = {
        "span": [5, 9],
        "roles": {"actor": {"alix"}, "recipient": {"jo"}, "item": set()},
    }
    (p,) = part.infer("Alix sent packages to Jo .")
    result = part._measure(target, p)
    assert result["direction_matches"] == 1
    assert (
        result["triple_visible"]
        == result["triple_matches"]
        == result["mismatches"]
        == 0
    )
    assert result["triple_unscored"] == result["unmarked_emitted"] == 1
    (q,) = part.infer("Jo sent packages .")
    result = part._measure(target, q)
    assert (
        result["mismatches"]
        == result["abstentions"]
        == result["direction_abstentions"]
        == 1
    )
    assert result["matches"] == result["direction_mismatches"] == 0
    assert part._measure(target, None)["abstentions"] == 2


def test_primary_token_link_and_duplicate_propositions(monkeypatch):
    text = "Alix sent packages to Jo and Siri sent maps ."
    t = {
        "span": (5, 9),
        "verb": "send",
        "roles": {"actor": {"alix"}, "recipient": {"jo"}, "item": {"packages"}},
    }
    u = dict(t, roles=dict(t["roles"], recipient={"toni"}))
    monkeypatch.setattr(pb, "_data", lambda _: ([({"text": text}, [t, u])], {}))
    r = part.score(None, [part.infer(text)])
    c = r["candidates"]
    assert c["lexical_candidates"] == 2
    assert c["linked_anchors"] == c["unscored_candidates"] == 1
    d = r["propositions"]
    assert d["direction_matches"] == d["direction_mismatches"] == 1
    assert d["records"] == d["linked"] == 2
    assert d["visible"] == d["matches"] + d["mismatches"] + d["abstentions"]
    assert d["emitted"] == d["matches"] + d["mismatches"] + d["unmarked_emitted"]
    assert part.score(None, [part.infer(text)[1:]])["propositions"]["matches"] == 0
    with pytest.raises(ValueError):
        part.score(None, [])


def test_invalid_input_or_spans():
    text = "Alix sent packages ."
    (p,) = part.infer(text)
    for seq in (
        [p, p],
        [dict(p, verb="give")],
        [dict(p, roles=dict(p["roles"], actor="J"))],
    ):
        with pytest.raises(ValueError):
            part._index(text, seq)
