"""Controlled signed source verification and decoder handoff for Q59."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from q55_freeze import digest
from q59m_verify import _pairs, _source_checks, evaluate, judge, parse_source, replay

AFFIRM = "Esme had lent 7 tickets to Iris since the bell rang."
DENY = AFFIRM.replace("had ", "had not ")
A = "Esme lent 7 tickets to Iris."
B = "Esme did not lend 7 tickets to Iris."
C = "Iris lent 7 tickets to Esme."
D = "Iris did not lend 7 tickets to Esme."


class SourceVerification(unittest.TestCase):
    def test_full_archive(self):
        folder = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q59/full"
        panel = json.loads((folder / "panel.json").read_text())
        texts = [r["text"] for r in reversed(panel)]
        self.assertEqual(len(texts), 512)
        self.assertEqual(
            list(map(parse_source, texts)), [r["gold"] for r in reversed(panel)]
        )
        pairs = _pairs(texts)
        self.assertEqual(len(pairs), 256)
        source, checks = _source_checks(texts, pairs)
        self.assertEqual(
            source,
            {
                "contradictions": 256,
                "reverse_order_contradictions": 256,
                "replays": 256,
                "inconsistent_together": 256,
            },
        )
        self.assertEqual(
            checks,
            {
                "missing_deferred": 512,
                "missing_replay_rejected": 512,
                "different_clock_deferred": 256,
                "quoted_deferred": 256,
                "deleted_negation_replay_rejected": 256,
                "role_swap_unknown": 256,
                "role_swap_replay_rejected": 256,
            },
        )

    def test_unsupported_text(self):
        for bad in (
            None,
            "",
            DENY + "\n",
            DENY + AFFIRM,
            '"' + AFFIRM + '"',
            "If " + DENY,
            DENY.replace("not", "not not"),
            DENY.replace("lent", "borrowed"),
            DENY.replace("7", "seventy"),
            AFFIRM.replace("tickets", "apples"),
            AFFIRM.replace("Esme", "Iris"),
            AFFIRM.replace("Iris", "Ida"),
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(parse_source(bad))
                self.assertIsNone(judge(AFFIRM, bad))
        self.assertIsNone(
            judge(AFFIRM, DENY.replace("Esme had", "Esme is the person who has"))
        )

    def test_signed_scope(self):
        # Denying one count leaves all other counts open.
        other = AFFIRM.replace("7", "8")
        self.assertEqual(judge(DENY, other)["prediction"], "unknown")
        self.assertEqual(judge(AFFIRM, other)["prediction"], "contradicted")
        self.assertEqual(judge(DENY, DENY)["prediction"], "supported")
        passive = "Seven tickets had not been lent to Iris by Esme since the bell rang."
        self.assertEqual(judge(AFFIRM, passive)["prediction"], "contradicted")

    def test_receipts(self):
        proof = judge(AFFIRM, DENY, captions=(A, B))
        self.assertTrue(replay(json.loads(json.dumps(proof)), AFFIRM, DENY))
        self.assertFalse(replay(proof, DENY, AFFIRM))
        self.assertFalse(replay(proof, None, DENY))
        for bad in (1, (), (A,), (A, A), (C, D), (A, None), (A, B, B)):
            self.assertIsNone(judge(AFFIRM, DENY, captions=bad))
            self.assertFalse(replay(dict(proof, captions=bad), AFFIRM, DENY))
        proof["records"][1]["spans"]["negative"][0] -= 1
        self.assertFalse(replay(proof, AFFIRM, DENY))

    def test_recheck_at_receiver(self):
        with TemporaryDirectory() as path:

            def save(name, data):
                (Path(path) / (name + ".json")).write_text(json.dumps(data))

            rows = [{"text": s, "gold": parse_source(s)} for s in (DENY, AFFIRM)]
            save("panel", rows)
            x, y = digest(AFFIRM), digest(DENY)
            proposals = {
                x: {"options": [{"text": C}, {"text": A}]},
                y: {"options": [{"text": D}, {"text": B}]},
            }
            save("proposals", proposals)
            choices = {x: {"correct": A, "swapped": C}, y: {"correct": B, "swapped": D}}
            save("selected", choices)
            save("received", {s: {"text": D if s == B else s} for s in (A, B, C, D)})
            out = evaluate(path)
            self.assertEqual(out["source"]["correct_frames"], 2)
            self.assertEqual(out["all_list"]["verified"], 2)
            good = out["readers"]["correct"]
            self.assertEqual(good["selected"]["verified_contradictions"], 1)
            self.assertEqual(good["returned"]["verified_negative"], 0)
            self.assertEqual(good["returned"]["deferred"], 1)
            # Both reversed reports still contradict each other, on a different key.
            bad = out["readers"]["swapped"]["selected"]
            self.assertEqual(bad["mismatches"], 2)
            self.assertEqual(bad["unsupported_raw_contradictions"], 1)
            self.assertEqual(bad["verified_contradictions"], 0)
            self.assertEqual(bad["wrong_deliveries"], 0)
            save("panel", [dict(r, gold=None) for r in rows])
            out["source"]["correct_frames"] = 0
            self.assertEqual(evaluate(path), out)
            proposals[y]["options"].pop()
            save("proposals", proposals)
            with self.assertRaisesRegex(ValueError, "left frozen list"):
                evaluate(path)
            choices[y]["correct"] = D
            save("selected", choices)
            self.assertEqual(evaluate(path)["all_list"]["deferred"], 1)
