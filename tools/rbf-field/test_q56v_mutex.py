"""Independent checks for per-input locking, explicit pair metadata and resampling."""

import unittest

import numpy as np
from q55_frames import PEOPLE
from q55b_generate import phrase
from q56_select import Selector
from q56v_gate import admit
from q56v_mutex import choose_one, joint
from q56v_stats import order_contrast, paired


def group(a, b):
    frames = [
        {
            "actor": x,
            "recipient": y,
            "verb": "sell",
            "item": "maps",
            "count": 4,
            "negative": False,
        }
        for x, y in ((a, b), (b, a))
    ]
    return {
        "route": "event",
        "options": [{"text": phrase(f), "frame": f} for f in frames],
    }


def endpoint(scores, names=PEOPLE[:2]):
    return group(*names), {"score": scores}


class ConstraintTests(unittest.TestCase):
    def test_opposite_competition(self):
        strong = endpoint([0.91, 0.80])
        weak = endpoint([0.83, 0.81])
        self.assertEqual(joint(strong, weak, "opposite"), (0, 1))
        self.assertEqual(joint(weak, strong, "opposite"), (1, 0))
        self.assertEqual(joint(strong, weak, "same"), (0, 0))
        # A reversed option list retains its meaning regardless of indices.
        other = endpoint([0.81, 0.83], PEOPLE[1::-1])
        self.assertEqual(joint(strong, other, "opposite"), (0, 0))
        self.assertEqual(joint(strong, other, "same"), (0, 1))

    def test_no_exclusion_without_assignment(self):
        strong = endpoint([0.91, 0.80])
        self.assertIsNone(joint(strong, strong, "opposite"))
        self.assertIsNone(joint(strong, endpoint([1, 0], PEOPLE[2:4]), "same"))
        self.assertIsNone(joint(strong, ({"route": "prose"}, {}), "opposite"))
        with self.assertRaises(ValueError):
            joint(strong, strong, "default")

    def test_role_lock_can_destroy_cosine_support(self):
        x = np.eye(1, 1024)[0]
        v = np.zeros((2, 1024))
        v[:, 0] = [0.90, 0.75]
        v[:, 1] = (1 - v[:, 0] ** 2) ** 0.5
        model = object.__new__(Selector)
        model.mean = model.voice = np.zeros(1024)
        model.offset = np.array(0.0)
        model.axes = np.zeros((2, 1024, len(PEOPLE)))
        model.axes[0, 0, :2] = [-0.5, 0.5]
        obs = choose_one(model, x, group(*PEOPLE[:2]), v)
        self.assertEqual([obs[k] for k in ("cosine", "q56", "hard")], [0, 0, 1])
        self.assertFalse(obs["agree"])
        self.assertAlmostEqual(obs["gap"], 0.10)
        self.assertTrue(admit(obs, 0.09))
        self.assertFalse(admit(obs, 0.11))
        self.assertFalse(admit({"gap": None}, 0.1))
        v[0] = x
        self.assertEqual(choose_one(model, x, group(*PEOPLE[:2]), v)["hard"], 0)

    def test_different_surfaces_same_orientation(self):
        left = endpoint([0.85, 0.80, 0.93])
        left[0]["options"].append(left[0]["options"][0])
        self.assertEqual(joint(left, endpoint([0.7, 0.8]), "opposite"), (2, 1))

    def test_bootstrap_uses_all_members(self):
        data = [{"group": "A"}, {"group": "A"}, {"group": "B"}]
        values = paired(data, np.array([1, 1, 0]), np.array([0, 0, 1]))
        self.assertEqual(values["interval"], [-1.0, 1.0])
        self.assertAlmostEqual(values["estimate"], 1 / 3)
        self.assertEqual((values["fixed"], values["broken"]), (2, 1))

    def test_crossing_resamples_matched_orders_together(self):
        base = group(*PEOPLE[:2])["options"]
        right, wrong = [o["text"] for o in base]
        rows = [
            {
                "gold": base[0]["frame"],
                "q56": right,
                "cosine": wrong if i % 2 else right,
                "group": i,
                "order": order,
            }
            for i in range(5)
            for order in ("actor_first", "recipient_first")
        ]
        self.assertEqual(order_contrast(rows)["interval"], [0.0, 0.0])
        with self.assertRaises(ValueError):
            order_contrast(rows[:-1])


if __name__ == "__main__":
    unittest.main()
