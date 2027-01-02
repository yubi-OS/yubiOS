"""Independent synthetic controls for the axis replication."""

import unittest
from itertools import product

import numpy as np
import torch
from axis_data import OUT, N, digest, encode, rows
from axis_freeze import characters, choices, unit


class Axis(unittest.TestCase):
    def test_design(self):
        import json

        lock = json.loads((OUT / "manifest.json").read_text())
        seen = set()
        for i in range(N):
            row = rows(i)
            self.assertEqual(digest(encode(row)), lock["texts"][i])
            self.assertFalse(seen.intersection(row))
            seen.update(row)
            for j in range(5):
                x = row[54 * j : 54 * j + 54]
                a, _, b = x[0].split()
                for n, (repeat, y, opening, passive, last) in enumerate(
                    product(range(2), repeat=5)
                ):
                    agent, patient = (a, b) if not y else (b, a)
                    message = x[22 + n]
                    self.assertEqual(message.index(agent) > message.index(patient), bool(last))
                    tail = message.split("met, and ")[1]
                    if not repeat:
                        agent, patient = (
                            ("the latter", "the former") if last else ("the former", "the latter")
                        )
                    self.assertEqual(tail.index(agent) > tail.index(patient), bool(passive))
        self.assertEqual(len(seen), 10800)

    def test_product(self):
        # Two coordinates can jointly specify a bit absent from every role mean.
        basis = torch.eye(4, dtype=torch.double)
        cells = torch.stack(
            [basis[2] + (a * b) * basis[0] + b * basis[1] for a, b in product([1, -1], repeat=2)]
        )
        role, order, pointer = characters(cells.reshape(1, 2, 2, 4))
        self.assertEqual(role.norm(), 0)
        torch.testing.assert_close(order[0], basis[0])
        torch.testing.assert_close(pointer[0], basis[1])
        maps = {
            "W": torch.zeros(4, 4, dtype=torch.double),
            "full_L": torch.zeros(4, 4, 1, dtype=torch.double),
            "full_R": torch.zeros(4, 1, 4, dtype=torch.double),
            "full_coef": torch.zeros(28, dtype=torch.double),
            "full_w": torch.tensor([1.0, 0.0], dtype=torch.double),
        }
        ref = unit(cells).reshape(1, 2, 1, 2, 4).repeat(1, 1, 2, 1, 1)
        bank = basis[:2, None, :].repeat(1, 2, 1)[None]
        for reverse in (False, True):
            k, c = (bank.flip(1), ref.flip(1)) if reverse else (bank, ref)
            winners, _ = choices(unit(cells), k, maps, c)
            self.assertEqual(winners["product"].tolist(), [i ^ int(reverse) for i in [0, 0, 1, 1]])
            self.assertEqual(winners["role"].tolist(), [-1] * 4)
            self.assertEqual(winners["residual"].tolist(), [-1] * 4)

    def test_projectors(self):
        v = torch.tensor([1.0, 2.0, 3.0], dtype=torch.double)
        for w in [v, -v, torch.tensor([2.0, -1.0, 0.0], dtype=torch.double)]:
            p = torch.outer(unit(v), unit(v))
            q = torch.outer(unit(w), unit(w))
            self.assertAlmostEqual(
                torch.trace(p @ q).item(), (1 - (unit(v) - unit(w)).square().sum().item() / 2) ** 2
            )

    def test_orthogonal_residual(self):
        x = np.array([2.0, 7.0, 0.0])
        r = np.array([0.0, 1.0, 0.0])
        np.testing.assert_allclose(x - r * (x @ r), [2.0, 0.0, 0.0])

    def test_quartet(self):
        from axis_audit import compare, components, planes

        vec = np.eye(4)
        samples = np.array(
            [
                vec[0] + a * vec[1] + a * b * vec[2] + b * vec[3]
                for a, b in product([1, -1], repeat=2)
            ]
        ).reshape(1, 2, 2, 4)
        r, o, p = components(samples)
        np.testing.assert_allclose(np.vstack([r, o, p]), vec[1:])
        test = np.broadcast_to(samples, (5, 3, 2, 2, 2, 4))
        self.assertEqual(components(test)[0].shape, (5, 3, 2, 4))
        self.assertEqual(compare(o, -o)["square"], 1)
        self.assertEqual(compare(o, -o)["negative"], 1)
        self.assertEqual(compare(o, o * 0)["defined"], 0)
        self.assertEqual(planes((o, p), (p, -o))["low"], 1)
        self.assertEqual(planes((o, p), (o, r))["low"], 0)
        self.assertEqual(planes((o, p), (o, o))["valid"], 0)

    def test_pair_counts(self):
        from axis_audit import tally

        v = np.repeat(np.arange(10), 8)
        v[0], v[8], v[1], v[2], v[3] = 1, 0, 1, -1, 4
        result = tally(v)
        self.assertEqual(
            [result[k] for k in ["complete", "collapse", "swap", "other", "ties"]], [36, 1, 1, 2, 1]
        )


if __name__ == "__main__":
    unittest.main()
