"""Synthetic reversals with known integer statistics, including ties."""

import itertools
import json

import pytest
from q55_freeze import digest
from q55b_generate import parse, phrase
from q63_recount import paired, recount


@pytest.fixture
def files(tmp_path):
    gold = parse("Iris sent 4 books to June.")
    other = dict(gold, actor="June", recipient="Iris")
    bank = [phrase(other), phrase(dict(gold, negative=True))]
    bank.extend(
        phrase(dict(gold, count=n, verb=v))
        for n, v in itertools.product(range(2, 11), ("give", "show", "sell"))
    )
    bank[28] = phrase(gold, "recipient")
    rows, menus, picks = [], {}, {}
    for i in range(17):
        text = f"Report {i}."
        noise = ("yes", "no")[i % 2] if i < 16 else "clean"
        rows.append(
            {"text": text, "panel": "test", "block": i, "noise": noise, "gold": gold}
        )
        k = digest(text)
        menus[k] = list(range(29))
        picks[k] = {
            "q56_13": 0,
            "matched_13": 1,
            "q62b_13": 1,
            "q62b_29": 1,
            "matched_29": 1,
            "q56_29": 0,
            "q63_29": 28,
        }

    def write():
        for name, value in {
            "panel": rows[::-1],
            "captions": bank,
            "menu": menus,
            "picks": picks,
        }.items():
            (tmp_path / (name + ".json")).write_text(json.dumps(value))
        return tmp_path

    return write, rows, menus, picks


def test_unchanged_and_all_wins(files):
    path = files[0]()
    counts = recount(path)["test"]
    assert counts["q56_13"] == {
        "fact": 0,
        "direction": 0,
        "verb": 16,
        "polarity": 16,
        "offered": 0,
    }
    assert counts["q62b_13"] == {
        "fact": 0,
        "direction": 16,
        "verb": 16,
        "polarity": 0,
        "offered": 0,
    }
    assert counts["q63_29"] == {
        "fact": 16,
        "direction": 16,
        "verb": 16,
        "polarity": 16,
        "offered": 16,
    }
    effects = paired(path)["test"]
    assert len(effects) == 6
    assert effects["q63_29-vs-q62b_13"] == {"fact": 2 / 65536, "direction": 1}
    assert effects["q62b_13-vs-q56_13"] == {"fact": 1, "direction": 2 / 65536}


def test_deferral_and_tied_blocks(files):
    write, rows, menus, picks = files
    key = digest(rows[0]["text"])
    menus[key] = []
    picks[key] = dict.fromkeys(picks[key])
    key = digest(rows[1]["text"])
    picks[key]["q62b_29"], picks[key]["q63_29"] = 28, 1
    path = write()
    assert recount(path)["test"]["q63_29"] == {
        "fact": 14,
        "direction": 15,
        "verb": 15,
        "polarity": 14,
        "offered": 15,
    }
    # Fifteen nonzero differences, one loss. Include ties at +/-13.
    assert paired(path)["test"]["q63_29-vs-q62b_29"]["fact"] == 2 * (15 + 1) / 32768


@pytest.mark.parametrize("choice", [True, -1, 13, None])
def test_invalid_short_list_choice(files, choice):
    write, rows, _, picks = files
    picks[digest(rows[0]["text"])]["q56_13"] = choice
    with pytest.raises(ValueError, match="width"):
        recount(write())


def test_block_mismatch(files):
    write, rows, _, _ = files
    rows[0]["block"] = 1
    with pytest.raises(ValueError, match="unequal"):
        paired(write())


def test_duplicate_menu_index(files):
    write, rows, menus, _ = files
    menus[digest(rows[0]["text"])][28] = 5
    with pytest.raises(ValueError, match="menu"):
        recount(write())
