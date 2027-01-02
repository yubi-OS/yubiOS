from collections import Counter
from itertools import product

import pytest
from q65d_precision import distribution, interval, summarize


@pytest.mark.parametrize("values", [(1,), (-1, 2, -1), (2, -3, 0, 2), (-2, 0, 1, 1, 0)])
def test_small_panel(values):
    draws = sorted(map(sum, product(values, repeat=len(values))))
    assert distribution(values) == Counter(draws)
    assert interval(distribution(values)) == [
        draws[(q * len(draws) - 1) // 40] for q in (1, 39)
    ]


def test_integer_mass_and_zero_width():
    assert distribution([0] * 16) == {0: 2**64}
    assert interval(distribution([0] * 16)) == [0, 0]
    with pytest.raises(ValueError):
        distribution([])
    with pytest.raises(ValueError):
        summarize({"registry_counts": [[0, 1, 32]] * 15}, 32)
