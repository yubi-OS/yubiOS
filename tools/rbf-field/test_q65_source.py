"""Q65 source contracts independent of Q65 evaluation reports or embeddings."""

import itertools
import json

import pytest
import q64b_bind
import q65_source as source
from q55_frames import PAST
from q55b_generate import phrase


@pytest.fixture(scope="module")
def model():
    return source.fit()


def _proposals(model, text):
    trace = source.infer(model, text)
    proposals = []
    for entry in trace:
        start, end = entry["span"]
        assert set(entry) == {"span", "frame", "scope"}
        assert 0 <= start < end <= len(text)
        assert entry["scope"] in {"asserted", "defer"}
        if entry["scope"] == "asserted":
            frame = entry["frame"]
            assert frame["actor"] != frame["recipient"]
            for key in ("actor", "recipient", "item"):
                assert frame[key].lower() in text[start:end].lower()
            proposals.append(frame)
    return proposals


def _fact(a="Ravi", b="Cleo", v="give", n=6, item="coins", neg=False):
    return {
        "actor": a,
        "recipient": b,
        "verb": v,
        "count": n,
        "item": item,
        "negative": neg,
    }


def test_frozen_heads(model):
    assert model == q64b_bind.fit()
    receipt = source.receipt(model)
    assert receipt == source.receipt(json.loads(json.dumps(model, sort_keys=True)))
    assert receipt["rows"] == len(source.train_texts()) == 2416
    assert len(receipt["weights_sha256"]) == len(receipt["training_sha256"]) == 64


def test_role_and_sign_preservation(model):
    for verb, neg, variant, spelled in itertools.product(
        PAST,
        (False, True),
        ("active", "passive", "dative", "recipient"),
        (False, True),
    ):
        frame = _fact(v=verb, neg=neg)
        clause = phrase(frame, variant, spelled)
        text = "The release wasn't signed. " + clause + " The van never arrived."
        assert _proposals(model, text) == [frame]
        (mention,) = source.infer(model, text)
        a, b = mention["span"]
        assert text[a:b] == clause[:-1]


@pytest.mark.parametrize(
    "text",
    [
        "It was Cleo to whom Ravi gave 6 coins.",
        "Ravi, who had never been to the auction, gave Cleo six coins.",
        "Contrary to the rumor, Ravi gave 6 coins to Cleo.",
        "Whatever the witness said, I can confirm that Ravi gave Cleo six coins.",
        "An offer to lend the boxes expired when Ravi gave Cleo 6 coins.",
        "Ravi, unable to sell the shelf, gave Cleo 6 coins.",
        "The 6 coins that Ravi gave Cleo were not for sale.",
        "I saw Ravi give Cleo 6 coins.",
        "Their names were Ravi and Cleo. The former gave the latter 6 coins.",
        "My sister Cleo saw my brother Ravi. He gave her six coins.",
        "Ravi gave Cleo 6 coins, even if the receipt is missing.",
        "The café closed. Ravi gave Cleo 6 coins. The clerk didn't know.",
    ],
)
def test_assertions(model, text):
    assert _proposals(model, text) == [_fact()]


@pytest.mark.parametrize(
    "text",
    [
        "I deny that Ravi gave Cleo 6 coins.",
        "To Cleo, Ravi didn't give the 6 coins.",
        "Cleo wasn’t given six coins by Ravi.",
        "The report confirms that Ravi never gave Cleo six coins.",
        "The 6 coins were not given by Ravi to Cleo.",
    ],
)
def test_denials(model, text):
    assert _proposals(model, text) == [_fact(neg=True)]


@pytest.mark.parametrize(
    "text",
    [
        "I could not verify that Ravi never gave Cleo 6 coins.",
        "The contract says that Ravi gave Cleo six coins.",
        "The offer was a possibility, but no one confirmed that Ravi gave Cleo six coins.",
        "I do not deny that Ravi gave Cleo six coins.",
        "She wonders whether Ravi gave Cleo six coins.",
        "Does anybody know if Ravi gave Cleo six coins?",
        "Ravi gave Cleo 6 coins?",
        "If Ravi gave Cleo 6 coins, Hugo mailed Tess 4 maps.",
        "Ravi would not have given Cleo 6 coins.",
        "Ravi couldn't have given Cleo 6 coins.",
        "Ravi plans to give Cleo 6 coins.",
        "Had Ravi given Cleo 6 coins, the shop could have opened.",
        "It is possible, though not certain, that Ravi gave Cleo 6 coins.",
        "It was a rumor that Ravi gave Cleo 6 coins and Tess mailed Hugo 4 books.",
        "Ravi gave Cleo six coins, supposedly.",
        "“Ravi gave Cleo 6 coins.”",
        "“The line ‘Ravi gave Cleo 6 coins’ occurs twice.”",
        "Ravi gave Cleo around 6 coins.",
        "Ravi gave Cleo six coins, or perhaps eight.",
        "Ravi gave Cleo 3–6 coins.",
        "Ravi gave Cleo between two and six coins.",
        "Ravi gave Cleo six coins and ten keys.",
        "Ravi gave Cleo a dozen coins.",
        "Ravi gave Cleo 6 tokens.",
        "Ravi gave 6 coins to Rory for Cleo.",
        "Rory gave 6 coins to Cleo by Ravi.",
        "Ravi gave Rory 6 coins.",
        "Ravi gave Ravi six coins.",
        "Ravi donated 6 coins to Cleo.",
        "Cleo and Ravi attended. He gave her six coins.",
        "Ravi did not give Cleo 6 coins directly.",
        "Ravi did not personally give Cleo six coins.",
        "Ravi did not give Cleo 6 coins without a witness.",
        "On Thursday Ravi did not give Cleo 6 coins.",
    ],
)
def test_unresolved_is_neither_direction(model, text):
    assert _proposals(model, text) == []


def test_ambiguous_qualifier_retains_trace(model):
    text = "Cleo was not given 6 coins by Ravi in person."
    (mention,) = source.infer(model, text)
    assert mention["scope"] == "defer"
    assert mention["frame"] == _fact(neg=True)


def test_separate_subjects_and_coordinated_subject(model):
    first = _fact()
    second = _fact(a="Ravi", b="Hugo", v="send", n=9, item="keys", neg=True)
    for text in (
        "Ravi gave Cleo 6 coins but did not send Hugo 9 keys.",
        "Cleo was given six coins by Ravi. Hugo wasn't sent nine keys by Ravi.",
        "Ravi gave Cleo 6 coins and Ravi never sent 9 keys to Hugo.",
    ):
        assert _proposals(model, text) == [first, second]
    assert _proposals(
        model, "Ravi gave 6 coins to Cleo, who never sent Hugo 9 keys."
    ) == [first, {**second, "actor": "Cleo"}]
    for text in (
        "Ravi gave Cleo 6 coins but Rory did not send Hugo 9 keys.",
        "Ravi gave Cleo 6 coins. Did not send Hugo 9 keys.",
        "Ravi gave Cleo 6 coins. It is possible that Tess sent Hugo 9 keys.",
    ):
        assert _proposals(model, text) == [first]


@pytest.mark.parametrize("text", [None, "", "  ", 1, "x" * 4097])
def test_invalid(model, text):
    with pytest.raises(ValueError):
        source.infer(model, text)
