"""Algebra and held-out boundary checks. No network or experimental banks."""

import unittest
from pathlib import Path
import numpy as np
import tempfile, json, hashlib
from group_reader import suggest, load_bank
from group_transfer import sources as transfer_sources, CASES
from group_bank import prompts
from grounded import fingerprint
from read_semantics import result
from group_math import (
    H,
    split,
    unit,
    rotate,
    resolution,
    field,
    propagate,
    Representation,
)
from group_attention import relative, group_scores, Reader, decode
from group_bank import sources, TRAIN, TEST


class Test(unittest.TestCase):
    def setUp(self):
        self.r = np.random.default_rng(342)
        self.x = unit(self.r.normal(size=(16, 1024)))

    def test_split(self):
        self.assertFalse({z for t in TRAIN for z in t} & {z for t in TEST for z in t})
        lines = sum(sources().values(), [])
        self.assertEqual(len(set(lines)), 480)
        self.assertEqual(len(lines), 480)

    def test_walsh(self):
        x = self.x.reshape(4, 4, -1)
        z = split(x)
        np.testing.assert_allclose(H @ z, x, atol=1e-12)
        self.assertAlmostEqual((z * z).sum(), (x * x).sum() / 4)
        for i in range(4):
            np.testing.assert_allclose(
                split(x[:, np.arange(4) ^ i]), z * H[i, :, None], atol=1e-12
            )

    def test_operator(self):
        q = unit(self.r.normal(size=(3, 8, 4, 1024)))
        m = Representation(q)
        np.testing.assert_allclose(m.parts(self.x).sum(1), self.x, atol=1e-12)
        for i in range(4):
            for j in range(4):
                np.testing.assert_allclose(
                    m.apply(m.apply(self.x, i), j), m.apply(self.x, i ^ j), atol=1e-12
                )

    def test_lens(self):
        p = self.x[0]
        x = self.x[1:]
        np.testing.assert_allclose(
            resolution(resolution(x, p, 0.32), p, -0.48),
            resolution(x, p, -0.16),
            atol=1e-12,
        )
        h = 1e-5
        np.testing.assert_allclose(
            (resolution(x, p, h) - resolution(x, p, -h)) / (2 * h),
            (x @ p)[:, None] * x - p,
            atol=2e-10,
        )

    def test_rotation(self):
        q, k = self.x[:2]
        self.assertAlmostEqual(rotate(q, 0.7) @ rotate(k, -0.5), q @ rotate(k, -1.2))
        self.assertAlmostEqual(rotate(q, 0.7) @ rotate(q, 0.7), q @ q)
        self.assertAlmostEqual(q @ rotate(k, np.pi / 2), -k @ rotate(q, np.pi / 2))

    def test_transport(self):
        a = self.x[:3, :2]
        b = np.zeros_like(a)
        np.testing.assert_allclose(
            propagate(a, b, 1.7, 0.4), rotate(a, 0.68), atol=1e-12
        )
        d = np.array([[0.8, -1.2]] * 3)
        u = propagate(propagate(a, d, 1, 0.25), d, -1, 0.25)
        v = propagate(propagate(a, d, -1, 0.25), d, 1, 0.25)
        self.assertGreater(np.linalg.norm(u - v), 1e-6)

    def test_field(self):
        x = self.x[:3]
        r = self.x[3:, :12]
        a, g = field(x[:, :12], r, 10)
        np.testing.assert_allclose(a.sum(1), 1)
        for s, w in zip(g, a):
            y = r - w @ r
            self.assertAlmostEqual(
                s, np.linalg.eigvalsh(10 * y.T @ (w[:, None] * y)).max() - 1
            )

    def test_relative(self):
        k = relative(self.r.normal(size=(3, 4)))
        z = self.r.normal(size=(8, 7, 3, 4))
        for i in range(4):
            p = np.arange(4) ^ i
            np.testing.assert_allclose(
                group_scores(z[:, :, :, p], k), group_scores(z, k)[:, :, p], atol=1e-12
            )
        self.assertTrue((decode(np.zeros((5, 2, 4)), "relative")[0] == -1).all())

    def test_transfer(self):
        t = transfer_sources()
        self.assertEqual(len(CASES), 90)
        self.assertEqual(len(t["probe"]), 96)
        self.assertEqual(len(set(t["grida"] + t["gridb"])), 360)

    def test_bank(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            manifest = w / "toy.manifest"
            raw = self.x[:8].astype("<f4")
            raw.tofile(w / "toy.f32")
            cases = TEST[:2]
            info = dict(cases=cases, sha256=hashlib.sha256(raw.tobytes()).hexdigest())
            manifest.write_text(json.dumps(info))
            (w / "toy.json").write_text(json.dumps(prompts(cases, ["{}."])))
            call = lambda x: suggest(w, x, "mean", manifest)
            blob = raw[2].tobytes()
            out = result(blob, experimental=call)
            self.assertTrue(out["abstained"])
            self.assertIsNone(out["statement"])
            item = out["unverified_candidates"][0]
            self.assertFalse(item["verified"])
            self.assertEqual(item["actor"], cases[0][2])
            claim = dict(
                actor="Z", patient="Y", verb="called", event="e", negative=False
            )
            side = dict(
                source="unit", vector_sha256=fingerprint(raw[2]), claims=[claim]
            )
            trusted = result(blob, side, call)
            self.assertNotIn("unverified_candidates", trusted)
            self.assertIn("Z called Y", trusted["statement"])
            side["claims"].append(dict(claim, actor="A"))
            with self.assertRaises(ValueError):
                result(blob, side, call)
            manifest.write_text(json.dumps(dict(info, cases=cases[::-1])))
            with self.assertRaises(ValueError):
                load_bank(w, manifest)
            manifest.write_text(json.dumps(dict(info, sha256="wrong")))
            with self.assertRaises(ValueError):
                load_bank(w, manifest)
            manifest.write_text(
                json.dumps(dict(info, cases=[cases[0], cases[0][::-1]]))
            )
            with self.assertRaises(ValueError):
                load_bank(w, manifest)

    def test_average(self):
        q = self.x[:8].reshape(2, 4, 1024)
        from group_reader import Cosine

        values = Cosine().logits(self.x, q, "mean") / 100
        score = self.x @ q.reshape(8, 1024).T
        expected = score.reshape(16, 2, 2, 2).mean(3)
        np.testing.assert_allclose(values[:, :, ::2], expected, atol=1e-12)
        np.testing.assert_allclose(
            values,
            Cosine().logits(self.x, q[:, [1, 0, 3, 2]], "mean") / 100,
            atol=1e-12,
        )
        self.assertTrue(np.all(decode(values, "mean")[0][:8] == np.arange(8) // 2))


if __name__ == "__main__":
    unittest.main()
