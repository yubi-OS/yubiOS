"""Offline checks for both Q44 routes, including a one-query replay."""

import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import numpy as np

import transport_data as d
import transport_free as free
import transport_review as review
from transport import axis_write, protect
from transport_roles import Transport, select


def get(name):
    return d.data.read(d.ROOT / (name + ".json"))


class TransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Transport(prior="empirical")

    def test_axis(self):
        rng = np.random.default_rng(44)
        pair = rng.normal(size=(9, 2, 16))
        a = rng.normal(size=16)
        a /= np.linalg.norm(a)
        target = rng.normal(size=9)
        out = axis_write(pair, a, target)
        np.testing.assert_allclose((out[:, 0] - out[:, 1]) @ a, target)
        np.testing.assert_allclose(out.mean(1), pair.mean(1))
        np.testing.assert_allclose(
            (out - pair) @ (np.eye(16) - np.outer(a, a)), 0, atol=1e-14
        )
        np.testing.assert_allclose(axis_write(pair[:, ::-1], a, -target), out[:, ::-1])

    def test_gain(self):
        g = np.array([-1.0, 3.0, 3.0])
        carried = protect(
            np.array([5.0, 5.0, -3.0]), np.ones(3), g, 0.25 / (1 + g.clip(0))
        )
        np.testing.assert_allclose(carried, [5.0, 1.25, 0.75])

    def test_mass(self):
        f = self.model.field
        x = f.R[:4]
        w, p = f.weights(x)
        self.assertTrue((w >= 0).all() and (p >= 0).all())
        np.testing.assert_allclose(w.sum(1), 1)
        np.testing.assert_allclose(p.sum(1), 1)
        np.testing.assert_allclose(np.linalg.norm(f.T(x), axis=1), 1)
        _, g, _ = f.observe(x)
        centered = f.Y - w[0] @ f.Y
        top = np.linalg.svd(np.sqrt(w[0, :, None]) * centered, compute_uv=False)[0] ** 2
        self.assertAlmostEqual(g[0], f.s * top - 1, places=6)

    def test_projector_and_zero_write(self):
        reader = free.c.Reader(free.c.ARCHIVE, "D")
        aux = free.axes(reader)
        for centers, P in aux:
            np.testing.assert_allclose(P, P.transpose(0, 2, 1))
            np.testing.assert_allclose(P @ P, P, atol=1e-12)
            np.testing.assert_allclose(P.trace(axis1=1, axis2=2), 5)
        x = free.bank()[:16]
        p = self.model.field.weights(x)[1]
        self.assertEqual(
            free.generate(reader, x, aux, p, np.zeros(16)), free.archived("D")[0][:16]
        )

    def test_reject(self):
        for q in [
            "Bryn might help Nora.",
            "Bryn helps Bryn.",
            "Bryn helps Nora. Nora helps Bryn.",
        ]:
            with self.assertRaises(ValueError):
                review.one(
                    self.model, q, d.NAMES, lambda _: self.fail("unsafe query escaped")
                )

    def test_labels_and_partner_absent(self):
        with patch.object(d, "records", side_effect=AssertionError):
            qs, x, bank, A, names = d.inputs("new")
            i = 7
            q = qs[i]
            two = {t: bank[t] for t in d.r.probes(q, d.r.bind(q, names))}
            row = self.model.infer([q], x[i : i + 1], two, A, names)[0]
            self.assertEqual(
                row["proposals"]["full"], get("new-decisions")[i]["proposals"]["full"]
            )
            self.assertIsNone(row["proposals"]["erase"])

    def test_wording(self):
        t = ["A", "v", "B"]
        self.assertEqual(select(t, [t, None, t, t], True), 0)
        self.assertEqual(select(t, [t, None, t, t], False), 2)
        self.assertEqual(select(t, [None] * 4, True), 0)
        self.assertIsNone(select(None, [None] * 4, True))

    def test_readback(self):
        for panel in d.PANELS:
            i = 0
            row = review.replay(panel, i)
            self.assertFalse(row["verified"])
            self.assertEqual(row["text"], get(panel + "-decisions")[i]["text"]["full"])
            audit = get(panel + "-audit")[i]
            self.assertEqual(row["pooled"], audit["returned"]["full"])
            self.assertEqual(row["nearest"], audit["nearest"]["full"])

    def test_optional_retry(self):
        for a in get("retry-audit"):
            z = review.replay(a["panel"], a["i"], retry=True)
            self.assertFalse(z["verified"])
            self.assertNotEqual(z["initial_conflict"]["pooled"], z["proposal"])
            if a["text"]:
                self.assertEqual(z["text"], a["text"])
                self.assertEqual(z["pooled"], a["pooled"])
                self.assertEqual(z["nearest"], a["nearest"])
            else:
                self.assertEqual(z["status"], "return_conflict")
        self.assertIsNone(review.replay("new", 0, retry=True)["initial_conflict"])

    def test_joint(self):
        for panel in d.PANELS:
            audit = get(panel + "-audit")
            dec = get(panel + "-decisions")
            self.assertEqual(len(audit), 96)
            for arm, stats in get("results")[panel]["arms"].items():
                n = sum(
                    a["returned"][arm] == a["expected"]
                    and z["text"][arm] in d.surfaces(a["expected"])
                    for a, z in zip(audit, dec, strict=True)
                )
                self.assertEqual(n, stats["preserved"])
                self.assertEqual(stats["returned"], n + stats["lucky"])
                self.assertEqual(stats["decoded"], n + stats["lost"])
        audit = get("open-audit")["items"]
        self.assertEqual(len(audit), 254)
        for arm, stats in get("results")["open"]["arms"].items():
            self.assertEqual(
                stats["preserved"],
                sum(a["source"] == a["expected"] == a["returned"][arm] for a in audit),
            )

    def test_corrupt(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            rec = get("echo-receipt")
            d.data.save(folder / "echo-receipt.json", rec)
            raw = (d.ROOT / "echo.f32").read_bytes()
            (folder / "echo.f32").write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
            with self.assertRaises(ValueError):
                d.r.read_bank(folder, "echo", rec["texts"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
