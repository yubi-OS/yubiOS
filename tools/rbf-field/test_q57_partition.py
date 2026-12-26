"""Exhaustive small-graph checks independent of the Q57 subset solver."""

import itertools
import json
import random
import unittest

from q57_partition import parity_conflict, partition


def assignments(n, prefix=()):
    """Restricted growth strings generate each partition exactly once."""
    if len(prefix) == n:
        yield prefix
        return
    for value in range(max(prefix, default=-1) + 2):
        yield from assignments(n, (*prefix, value))


def value(labels, edges):
    inside = [
        (i, j)
        for i, j in itertools.combinations(range(len(labels)), 2)
        if labels[i] == labels[j]
    ]
    if any(e not in edges for e in inside):
        return (-float("inf"), 0, 0)
    return (sum(edges[e] for e in inside), len(set(labels)), -len(inside))


class PartitionTests(unittest.TestCase):
    def test_reference_enumeration(self):
        rng = random.Random(5757)
        for n in range(1, 7):
            for _ in range(24):
                edges = {
                    e: rng.randint(-2, 3)
                    for e in itertools.combinations(range(n), 2)
                    if rng.random() < 0.85
                }
                labels, stats = partition(n, edges)
                self.assertEqual(
                    value(labels, edges), max(value(p, edges) for p in assignments(n))
                )
                self.assertEqual(set(labels), set(range(stats["clusters"])))
                self.assertEqual(stats["objective"], value(labels, edges)[0])
                self.assertEqual(stats["fallback_components"], 0)
                json.dumps(stats, allow_nan=False)

    def test_missing_edge_is_distinct_from_soft_negative(self):
        chain = {(0, 1): 4, (1, 2): 3}
        self.assertEqual(partition(3, chain)[0], [0, 0, 1])
        self.assertEqual(partition(3, chain | {(0, 2): -1})[0], [0, 0, 0])
        self.assertEqual(partition(3, chain | {(0, 2): -3})[0], [0, 0, 1])
        self.assertEqual(partition(3, {(0, 1): 0, (1, 2): -1})[0], [0, 1, 2])
        self.assertEqual(partition(0, {})[0], [])

    def test_large_connected_component_and_independent_small_one(self):
        chain = {(i, i + 1): 1 for i in range(8)}
        edges = chain | {(9, 10): 4, (10, 11): 3, (9, 11): -1}
        labels, stats = partition(13, edges)
        self.assertEqual(stats["fallback_components"], 1)
        self.assertEqual(stats["exact_components"], 2)
        self.assertEqual(stats["largest_component"], 9)
        self.assertEqual(len(set(labels[9:12])), 1)
        self.assertFalse(any(labels[i] == labels[i + 2] for i in range(7)))
        self.assertEqual(partition(13, dict(reversed(list(edges.items()))))[0], labels)

    def test_parity_exhaustive_four_vertices(self):
        keys = list(itertools.combinations(range(4), 2))
        for values in itertools.product((-1, 0, 1), repeat=len(keys)):
            edges = {e: v for e, v in zip(keys, values) if v}
            satisfiable = any(
                all(d[i] * d[j] == w for (i, j), w in edges.items())
                for d in itertools.product((-1, 1), repeat=4)
            )
            self.assertEqual(parity_conflict(4, edges), not satisfiable)

    def test_invalid_contract(self):
        for bad in ({(0, 0): 1}, {(1, 0): 1}, {(0, 3): 1}, {(0, 1): float("nan")}):
            with self.assertRaises(ValueError):
                partition(3, bad)
        with self.assertRaises(ValueError):
            parity_conflict(3, {(0, 1): 0})


if __name__ == "__main__":
    unittest.main()
