"""Check holdout text/label alignment and cluster-level feasibility independently."""

import re
from itertools import combinations, product

import pytest
from ssm_cross_challenge import NUMBER, independent, oracle, render


def _check_text(line, a, b, verb, q, sites, stations):
    tokens = re.findall(r"\w+", line)
    assert line.endswith(".") and line.count(".") == 1
    assert all(tokens.count(t) == 1 for t in (a, b, verb, "crates"))
    numbers = {str(v): v for v in NUMBER} | {s: k for k, s in NUMBER.items()}
    assert [numbers[t.lower()] for t in tokens if t.lower() in numbers] == [q]
    assert sorted(t for t in tokens if t in stations) == sorted(sites)
    # Named active subject or explicit passive agent. Never infer the
    # sender from order alone on a receiver-led entry.
    assert f"by {a}" in line or tokens.index(a) < tokens.index(verb)
    assert f"by {b}" not in line and f"to {a}" not in line


def test_holdout_covers_role_reversal_and_station_domains():
    stations = ["Dale", "Wick", "Aven"]
    lines = set()
    for style, slot, q, size, actor in product(
        range(2), range(6), NUMBER, range(1, 4), range(2)
    ):
        a, b = ("Cory", "Giles")[:: 1 if actor == 0 else -1]
        sites = stations[:size]
        line = render(a, "mailed", b, q, sites, slot, style)
        _check_text(line, a, b, "mailed", q, sites, stations)
        assert line not in lines
        lines.add(line)
    assert len(lines) == 288
    for sites in ([], ["Dale", "Dale"], [*stations, "Root"]):
        with pytest.raises(ValueError):
            render("Cory", "mailed", "Giles", 4, sites, 0, 0)


def test_independent_journals():
    entries = list(independent())
    assert len(entries) == 13
    assert (
        len({word for item in entries for word in item["people"] + item["stations"]})
        == 78
    )
    assert len({item["verb"] for item in entries}) == 13
    assert len({line for item in entries for line in item["lines"]}) == 60
    for item in entries:
        assert 4 <= len(item["lines"]) <= 5
        for line, (actor, q, idx) in zip(item["lines"], item["facts"], strict=True):
            a, b = item["people"][:: 1 if actor == 0 else -1]
            sites = [item["stations"][i] for i in idx]
            _check_text(line, a, b, item["verb"], q, sites, item["stations"])
        assert list(oracle(item["facts"])) == sorted(set(oracle(item["facts"])))
        # Reference by assigning actual sites before grouping. Splitting
        # identical signatures remains allowed, independent of site choice.
        facts = item["facts"]
        len(facts)
        possible = set()
        for chosen in product(*(s for _, _, s in facts)):
            signatures = [(a, q, chosen[i]) for i, (a, q, _) in enumerate(facts)]
            partial = {()}
            for i, x in enumerate(signatures):
                partial = {
                    p + (k,)
                    for p in partial
                    for k in {p[j] for j in range(i) if signatures[j] == x}
                    | {len(set(p))}
                }
            possible.update(partial)
        assert oracle(facts) == sorted(possible)
    assert [len(oracle(item["facts"])) for item in entries] == [
        4,
        7,
        3,
        15,
        1,
        4,
        8,
        7,
        9,
        6,
        5,
        9,
        4,
    ]


def test_higher_order_conflict_and_star():
    journals = list(independent())
    tri = journals[0]["facts"][:3]
    assert all((0, 0) in oracle(pair) for pair in combinations(tri, 2))
    assert (0, 0, 0) not in oracle(tri)
    star = journals[-1]["facts"]
    assert oracle(star) == [(0, 0, 1, 2), (0, 1, 0, 2), (0, 1, 2, 0), (0, 1, 2, 3)]


def test_oracle_scope():
    assert oracle([]) == [()]
    mention = [1, 3, [1]]
    assert len(oracle([mention] * 6)) == 203
    assert oracle([mention, [1, 4, [1]], [0, 3, [1]]]) == [(0, 1, 2)]
    for facts in ([mention] * 7, [[0, 2, []]], [[0, -2, [1]]], [[2, 3, [0]]]):
        with pytest.raises(ValueError):
            oracle(facts)
