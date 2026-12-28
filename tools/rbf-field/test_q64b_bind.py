"""Source proposal invariants independent of Q64b evaluation reports and vectors."""

import itertools
import json

import pytest
import q64b_bind as binder
from q55_frames import PAST
from q55b_generate import phrase


@pytest.fixture(scope="module")
def fitted():
    return binder.fit()


def _read(model, text):
    return [m["frame"] for m in binder.infer(model, text) if m["scope"] == "asserted"]


def test_fit(fitted):
    receipt = binder.receipt(fitted)
    assert json.loads(json.dumps(receipt)) == binder.receipt(binder.fit())
    assert receipt["rows"] == len(set(binder.train_texts()))
    assert len(receipt["training_sha256"]) == 64
    for head in ("role", "sign", "scope"):
        assert "bias" in receipt[head]


def test_syntax(fitted):
    for verb, neg, style, spell in itertools.product(
        PAST, (True, False), ("active", "passive", "recipient", "dative"), (True, False)
    ):
        f = {
            "actor": "Luca",
            "recipient": "Tess",
            "verb": verb,
            "count": 5,
            "item": "cards",
            "negative": neg,
        }
        sentence = phrase(f, style, spell)
        for intro in (
            "An appendix was never signed. ",
            "No meeting took place. ",
            "The form was ready. ",
        ):
            text = intro + sentence
            assert _read(fitted, text) == [f]
            (mention,) = binder.infer(fitted, text)
            a, b = mention["span"]
            assert text[a:b] == sentence[:-1]


@pytest.mark.parametrize(
    "sentence",
    [
        "To Ravi, Kai sent seven photos.",
        "The 7 photos were sent by Kai to Ravi.",
        "The seven photos Kai sent Ravi were returned.",
        "Kai, under a new arrangement, sent Ravi 7 photos.",
        "Kai sent Ravi 7 photos but never found the bill.",
        "Kai sent Ravi 7 photos. The café didn't open.",
        "The clerk never signed, but Kai sent Ravi 7 photos.",
        "“Ravi gave Milo 6 books.” Kai sent Ravi 7 photos.",
    ],
)
def test_positive(fitted, sentence):
    assert _read(fitted, sentence) == [
        {
            "actor": "Kai",
            "recipient": "Ravi",
            "verb": "send",
            "count": 7,
            "item": "photos",
            "negative": False,
        }
    ]


@pytest.mark.parametrize(
    "sentence",
    [
        "Hugo didn’t lend 2 maps to Priya.",
        "Hugo never lent Priya two maps.",
        "The two maps weren't lent by Hugo to Priya.",
        "Priya had not been lent two maps by Hugo.",
        "At no time did Hugo lend Priya two maps.",
        "Hugo did not lend Priya two maps, though he signed the papers.",
    ],
)
def test_negated(fitted, sentence):
    assert _read(fitted, sentence) == [
        {
            "actor": "Hugo",
            "recipient": "Priya",
            "verb": "lend",
            "count": 2,
            "item": "maps",
            "negative": True,
        }
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Aria may have shown Milo 7 coins.",
        "Aria plans to show Milo 7 coins.",
        "The bookkeeper never verified that Aria showed Milo 7 coins.",
        "The audit did not confirm that Aria did not show Milo 7 coins.",
        "We couldn't establish that Aria showed Milo 7 coins.",
        "The assertion that Aria showed Milo 7 coins was not confirmed.",
        "“Aria showed Milo 7 coins.”",
        "Did Aria show Milo 7 coins?",
        "Aria showed Milo 7 coins, according to an unverified report.",
        "If Aria showed Milo 7 coins, call us.",
        "Supposedly, Aria showed Milo 7 coins.",
        "The rumor was that Aria showed Milo 7 coins and Iris sold Ravi 2 keys.",
        "Was it true that Aria showed Milo 7 coins?",
        "Someone claimed that Aria showed Milo 7 coins.",
        "Aria showed Milo at least 7 coins.",
        "Aria showed Milo almost 7 coins.",
        "Aria showed Milo 7 coins and 8 books.",
        "Aria showed Milo 1 coin.",
        "Aria showed Morgan 7 coins.",
        "Morgan showed Milo 7 coins for Aria.",
        "Aria lent Milo keys.",
        "Aria showed 7 coins.",
        "Milo showed Milo 7 coins.",
        "Milo shipped Ravi 2 keys.",
    ],
)
def test_defer(fitted, text):
    assert not _read(fitted, text)


def test_dual(fitted):
    f = {
        "actor": "Hugo",
        "recipient": "Tess",
        "verb": "sell",
        "count": 9,
        "item": "photos",
        "negative": False,
    }
    g = {
        "actor": "Hugo",
        "recipient": "June",
        "verb": "give",
        "count": 8,
        "item": "keys",
        "negative": True,
    }
    for sentence in (
        "Hugo sold Tess 9 photos and Hugo did not give June 8 keys.",
        "Hugo sold Tess 9 photos but did not give June 8 keys.",
        "Hugo sold Tess 9 photos while 8 keys were not given by Hugo to June.",
        "Hugo sold Tess 9 photos. June was never given 8 keys by Hugo.",
    ):
        assert _read(fitted, sentence) == [f, g]
        for m in binder.infer(fitted, sentence):
            a, b = m["span"]
            for k in ("actor", "recipient", "item"):
                assert m["frame"][k] in sentence[a:b]


def test_no_cross_borrowing(fitted):
    for text in (
        "Hugo sold Tess 9 photos. Did not give June 8 keys.",
        "Hugo sold Tess 9 photos but Morgan did not give June 8 keys.",
        "Hugo sold Tess 9 photos. No one confirmed that he gave June 8 keys.",
    ):
        assert len(_read(fitted, text)) == 1


@pytest.mark.parametrize("bad", ["", "  ", None, ("x",), "x" * 4097])
def test_invalid_source(fitted, bad):
    with pytest.raises(ValueError):
        binder.infer(fitted, bad)
