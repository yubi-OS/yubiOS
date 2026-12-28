"""Check the held-out named relative independently from the primary panels."""

import hashlib
import json
import unittest

from q60_panel import ROOT
from q60_replica import check
from q60_verify import controls, pairs_for, read


class Replica(unittest.TestCase):
    def test_replica(self):
        path = ROOT / "replica"
        data = (path / "panel.json").read_bytes()
        audit = json.loads((path / "audit.json").read_text())
        rows = json.loads(data)
        check(rows)
        self.assertEqual(hashlib.sha256(data).hexdigest(), audit["sha256"])
        self.assertFalse(any(audit["overlap"].values()))
        self.assertEqual(audit["q59_and_primary_pair_overlap"], 0)
        dyads = {r["group"] for r in rows}
        for archive in (ROOT, ROOT.parent / "q59", ROOT.parent / "q59/full"):
            old = json.loads((archive / "panel.json").read_text())
            self.assertFalse(dyads.intersection(r["group"] for r in old))
        j = 138
        rows[j]["text"] = rows[j]["text"].replace(" not ", " ", 1)
        with self.assertRaises(ValueError):
            check(rows)

    def test_source(self):
        rows = json.loads((ROOT / "replica/panel.json").read_text())
        texts = [r["text"] for r in rows]
        records = list(map(read, texts))
        self.assertEqual([r["frame"] for r in records], [r["gold"] for r in rows])
        c = controls(texts, records, pairs_for(texts, records))
        self.assertEqual(c["background_edit_preserved_frame"], 256)
        self.assertEqual(c["matched_contradiction"], 128)
        self.assertEqual(c["reverse_query"], 128)
        self.assertEqual(c["global_not_correct"], 192)
        self.assertEqual(c["global_both_correct"], 64)
        self.assertEqual(c["parity_correct"], 128)
        self.assertEqual(c["missing_deferred"], 256)
        self.assertEqual(c["quoted_deferred"], 128)
        self.assertEqual(c["swap_unknown"], 128)
        self.assertEqual(c["predicate_unknown"], 128)
