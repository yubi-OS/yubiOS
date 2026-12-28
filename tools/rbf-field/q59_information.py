"""Post-lock value of free, verified metadata. Each other fetch costs one slot.

The recursion only sees a bit set of still possible bundles. There is no access
to the particular hidden row. Values are uniform total costs, not averages
over equally weighted branches.
"""

from collections import defaultdict
from functools import cache

from q59_joint import design, reference


def tags(row):
    return {
        "none": (),
        "directions": tuple(c % 2 for c in row[:3]),
        "sites": tuple(c // 2 for c in row[:3]),
        "locator": tuple(c // 3 for c in row[3:]),
        "actual_limits": (0 in row[3:], 3 in row[3:]),
    }


def price():
    answers = []
    buckets = [defaultdict(int) for _ in range(6)]
    masks = defaultdict(int)
    starts = defaultdict(lambda: defaultdict(int))
    for i, row in enumerate(design()):
        answer = reference(row[:3], 0 in row[3:], 3 in row[3:])[2]
        answers.append(answer)
        bit = 1 << i
        masks[answer] |= bit
        for j, x in enumerate(row):
            buckets[j][x] |= bit
        for name, key in tags(row).items():
            starts[name][key] |= bit

    @cache
    def total(s):
        # Stop only when all remaining bundles have the same exact joint answer.
        first = (s & -s).bit_length() - 1
        if s & masks[answers[first]] == s:
            return 0
        costs = []
        for bucket in buckets:
            parts = [s & subset for subset in bucket.values() if s & subset]
            if len(parts) > 1:
                costs.append(sum(total(p) for p in parts))
        return s.bit_count() + min(costs)

    result = {}
    for name, states in starts.items():
        cost = sum(total(s) for s in states.values())
        result[name] = {
            "states": len(states),
            "total": cost,
            "mean": cost / len(answers),
        }
        total.cache_clear()
    return result


if __name__ == "__main__":
    from q59_results import ROOT, dump

    dump(ROOT, "information", price())
