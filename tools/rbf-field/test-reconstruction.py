import unittest
from itertools import permutations
import numpy as np
from fact_checks import controls, bindings, triple_status
from subword_bridge import improve


class Checks(unittest.TestCase):
    def test_rubric(self):
        self.assertEqual(controls()["source"], {"supported": 24})

    def test_bound(self):
        gold = {"A": (97, "m"), "B": (101, "m")}
        for text, status in [
            ("B=101 m; A=97 m", "supported"),
            ("A=101 m; B=97 m", "contradiction"),
            ("A=97 kg;B=101 m", "contradiction"),
            ("A=97 m", "unresolved"),
            ("A=97 m;A=101 m", "conflict"),
            ("A=-97 m; B=101 m", "contradiction"),
        ]:
            self.assertEqual(bindings(text, gold), status)

    def test_role(self):
        for s, expected in [
            ("Ari hired Bea", "supported"),
            ("Bea was hired by Ari", "supported"),
            ("Bea hired Ari", "contradiction"),
            ("Bea was not hired by Ari", "unresolved"),
            ("Ari hired Bea. Bea hired Ari.", "conflict"),
        ]:
            self.assertEqual(triple_status(s, "Ari", "hired", "Bea"), expected)

    def test_selection(self):
        table = {"ok": [0, 1], "bad": [1, 0], "better": [0.5, 0.5]}
        pick = lambda keys: improve(
            None,
            keys,
            np.array([1, 0]),
            lambda ss: [table[t] for t in ss],
            role=lambda s: float(s != "bad"),
        )
        for order in permutations(table):
            self.assertEqual(pick(order)[0], "better")
        self.assertIsNone(pick(["bad"]))

    def test_evidence(self):
        from semantic_packet import pack, unpack, render, fingerprint, ordered_heads

        x = np.ones(1024, dtype="<f4")
        a = dict(variable="X", unit="mm", value=97)
        b = dict(variable="Y", unit="mm", value=101)
        event = dict(
            actor="Jo Li", verb="helped", patient="Dev", negative=False, event="meeting"
        )
        e = dict(source="ledger", vector_sha256=fingerprint(x), claims=[a, b, event])
        blob = pack(x, e)
        z, obj, statement = unpack(blob)
        self.assertEqual(x.tobytes(), z.tobytes())
        self.assertIn("X < Y", statement)
        self.assertIn("Jo Li helped Dev", statement)
        self.assertEqual(render([event, b, a]), statement)
        self.assertIsNone(render([]))
        self.assertIn("false", render([dict(event, negative=True)]))
        self.assertNotIn("<", render([a, dict(b, unit="m")]))
        for bad in [
            [a, dict(a, value=101)],
            [event, dict(event, negative=True)],
            [event, dict(event, actor="Dev", patient="Jo Li")],
        ]:
            with self.assertRaises(ValueError):
                render(bad)
        with self.assertRaises(ValueError):
            unpack(blob[:-1])
        with self.assertRaises(ValueError):
            pack(x * 2, e)
        q = np.eye(2)
        t = np.vstack([q, [0, 0]])
        order = ordered_heads(t, [True, True, False], [1, 1, 0], q)
        swap = ordered_heads(t[[1, 0, 2]], [True, True, False], [1, 1, 0], q)
        self.assertEqual(order["late"], swap["late"])
        self.assertTrue(order["ordered"])
        self.assertFalse(swap["ordered"])
        self.assertNotEqual(order["moment"], swap["moment"])

    def test_abstention(self):
        from read_semantics import result
        from grounded import fingerprint
        from verified_packet import packet
        from vector_codec import encode

        x = np.ones(1024, dtype="<f4")
        blob = x.tobytes()
        for source in [blob, packet(x), encode(x[None])]:
            r = result(source, experimental=lambda v: ["unverified"])
            self.assertTrue(r["abstained"])
            self.assertIsNone(r["statement"])
            self.assertEqual(r["unverified_candidates"], ["unverified"])
        e = dict(
            source="known",
            vector_sha256=fingerprint(x),
            claims=[dict(variable="A", unit="m", value=-3)],
        )
        v = result(blob, e, experimental=lambda v: self.fail("generative overwrite"))
        self.assertEqual(v["statement"], "A = -3 m.")
        with self.assertRaises(ValueError):
            result(blob * 2)

    def test_gate(self):
        from semantic_gate import decision

        def arm(a, b, c=0):
            return dict(
                cards=dict(support=dict(supported=a, contradiction=c)),
                new=dict(supported=b),
            )

        base = arm(1, 1)
        for other in [arm(2, 1), arm(1, 2), arm(2, 2, 1)]:
            self.assertFalse(decision(base, other)["qualifiesForFurtherStudy"])
        self.assertTrue(decision(base, arm(2, 2))["qualifiesForFurtherStudy"])

    def test_ordered_loss(self):
        import importlib.util

        if importlib.util.find_spec("transformers") is None:
            self.skipTest("optional T5 parity")
        import torch
        from transformers import T5Config, T5ForConditionalGeneration

        torch.manual_seed(342)
        model = T5ForConditionalGeneration(
            T5Config(
                vocab_size=29,
                d_model=16,
                d_ff=32,
                d_kv=8,
                num_layers=1,
                num_heads=2,
                dropout_rate=0.0,
                decoder_start_token_id=0,
            )
        ).eval()
        from transformers.modeling_outputs import BaseModelOutput
        from ordered_train import ordered_loss

        h = torch.randn(2, 6, 16, requires_grad=True)
        target = torch.tensor([[7, 8, 2], [3, 2, -100]])
        original = model(
            encoder_outputs=BaseModelOutput(last_hidden_state=h), labels=target
        ).loss
        test = ordered_loss(model, h, target, None)
        torch.testing.assert_close(original, test)
        torch.testing.assert_close(
            torch.autograd.grad(original, h)[0], torch.autograd.grad(test, h)[0]
        )
        self.assertNotAlmostEqual(
            float(test.detach()),
            float(ordered_loss(model, h, target[:, [1, 0, 2]], None).detach()),
        )


if __name__ == "__main__":
    unittest.main()
