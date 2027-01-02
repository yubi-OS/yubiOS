"""Q59 transport invariants with synthetic vectors, no private cache required."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import numpy as np
import q59p_transport as transport


def rows(texts):
    return {t: np.full(1024, i + 1, dtype="<f4") for i, t in enumerate(texts)}


class Transport(unittest.TestCase):
    def test_proof_replay_and_mutations(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertEqual(
                transport.prepare(folder),
                transport.load(transport.ROOT / "citation-lock.json"),
            )
            data = rows(transport.load(folder / "citation0.json"))
        self.assertEqual(
            transport.proof_transport(data),
            {
                "roundtrips": 18,
                "proofs_preserved": 4,
                "citation_edit_rejected": 14,
                "citation_delete_rejected": 14,
                "query_edits_rejected": 4,
                "proof_omissions_rejected": 11,
            },
        )
        data.popitem()
        with self.assertRaisesRegex(ValueError, "citation drift"):
            transport.proof_transport(data)

    def test_null_is_not_a_frame(self):
        panel = transport.load(transport.ROOT / "panel.json")
        bank = rows(r["text"] for r in panel)
        model = Mock()
        model.propose.return_value = {
            "route": "prose",
            "options": [{"text": "?", "frame": None}],
        }
        result = transport.prose_transport(bank, model)
        self.assertEqual(result["roundtrips"], 48)
        self.assertEqual(result["source_assertions"], 28)
        self.assertEqual(result["gold_offered"], 0)
        self.assertEqual(result["guards_with_frame"], 0)
        self.assertEqual(model.propose.call_count, 96)
        model.propose.side_effect = [model.propose.return_value, {}]
        with self.assertRaisesRegex(ValueError, "replay failed"):
            transport.prose_transport(bank, model)
