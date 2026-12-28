"""Training-only checks plus tiny invented name substitutions."""

import itertools
import json

import pytest
import ssm_cross_language as m
from ssm_cross_panel import panel


@pytest.fixture(scope="module")
def model():
    rows = list(itertools.islice(panel(), 128))
    assert all(r["split"] == "train" for r in rows)
    return json.loads(json.dumps(m.train(rows), sort_keys=True, allow_nan=False))


def example():
    return {
        "people": ["Adrienna", "Bryana"],
        "stations": ["Ashby", "Horn", "Colville"],
        "verb": "rerouted",
        "lines": [
            "At Ashby or Horn, Adrienna rerouted two crates to Bryana.",
            "At Horn or Colville, 2 crates were rerouted by Adrienna to Bryana.",
            "2 crates were rerouted to Bryana by Adrienna at Ashby or Colville.",
        ],
    }


def test_training_stats(model):
    assert (model["mentions"], model["positive_subsets"], model["subsets"]) == (
        640,
        768,
        3328,
    )
    assert len(model["actor"]) > 0 and len(model["group"]) == 4


def test_triangle_not_joint(model):
    pred = m.infer(example(), model)
    assert pred["actor"] == [0] * 3
    assert set(pred["groups"]) == {3, 5, 6, 7}
    assert pred["groups"][7] < 0 < min(pred["groups"][k] for k in (3, 5, 6))
    json.dumps(pred, allow_nan=False)


def test_role_exchange(model):
    case = example()
    a = m.infer(case, model)
    case["people"].reverse()
    b = m.infer(case, model)
    assert b["margin"] == [-s for s in a["margin"]]
    assert b["actor"] == [1 - y for y in a["actor"]]
    assert b["groups"] == a["groups"]


def test_rename_new_predicate(model):
    row = example()
    data = (
        json.dumps(row)
        .replace("Adrienna", "Leo")
        .replace("Bryana", "Cai")
        .replace("rerouted", "cross-shipped")
        .replace("Colville", "Marden")
    )
    assert m.infer(row, model) == m.infer(json.loads(data), model)


def test_quantity_role_and_duplicate(model):
    case = example()
    line = case["lines"][0]
    case["lines"] = [
        line,
        line,
        line.replace("two", "four"),
        line.replace("Adrienna", "tmp")
        .replace("Bryana", "Adrienna")
        .replace("tmp", "Bryana"),
    ]
    p = m.infer(case, model)
    assert p["actor"] == [0, 0, 0, 1]
    assert [k for k, v in p["groups"].items() if v > 0] == [3]


def test_invalid_scope(model):
    with pytest.raises(ValueError, match="training split"):
        m.train([{"split": "forbidden"}])
    row = example()
    row["lines"][1] = row["lines"][1].replace("2 crates", "3 or 4 crates")
    with pytest.raises(ValueError):
        m.infer(row, model)
