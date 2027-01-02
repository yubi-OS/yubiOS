import json
import unittest
from dataclasses import replace

from q59p_measure import ROOT, audit, inspect, report
from q59p_source import read, verify


class SourceChecks(unittest.TestCase):
    def test_inventory_and_receipts(self):
        rows = json.loads((ROOT / "panel.json").read_text())
        audit(rows)
        rows[1]["gold"]["negative"] = False
        with self.assertRaises(ValueError):
            audit(rows)
        expected = json.loads((ROOT / "results.json").read_text())
        self.assertEqual(json.loads(json.dumps(report())), expected)
        for entry in expected["summary"].values():
            self.assertEqual(entry["source"]["exact"], 14)
            self.assertEqual(entry["source"]["complete_pairs"], 7)
            self.assertEqual(entry["source"]["guard_defer"], 8)
            self.assertEqual(entry["source"]["unsafe"], 0)
            self.assertEqual(entry["source"]["wrong"], 0)

    def test_scope_and_key(self):
        text = (
            "The scanner did not work. Paloma carried exactly seven folders to Essam."
        )
        choices, _ = inspect(text)
        self.assertFalse(choices["source"]["negative"])
        self.assertTrue(choices["ablation"]["negative"])
        w = read(text)
        self.assertEqual(w.frame["actor"], "Paloma")
        self.assertEqual(text[slice(*w.span)], text.split(". ")[-1])
        self.assertTrue(verify(text, w))
        self.assertFalse(verify(text.replace("scanner", "printer"), w))
        self.assertFalse(verify(text, replace(w, span=(1, 2))))
        self.assertFalse(verify(text, replace(w, frame=dict(w.frame, actor="Essam"))))
        self.assertFalse(verify(text, replace(w, frame=dict(w.frame, negative=0))))
        self.assertFalse(verify(text, replace(w, frame=dict(w.frame, count=7.0))))

    def test_actor_swap_and_passive_sign(self):
        pos = read("Corin shipped exactly 12 mugs to Lisette.")
        for text in [
            "Exactly 12 mugs were shipped by Corin to Lisette.",
            "Exactly twelve mugs were shipped to Lisette by Corin.",
            "Lisette was shipped exactly twelve mugs by Corin.",
            "It was Lisette to whom Corin shipped exactly twelve mugs.",
        ]:
            self.assertEqual(read(text).frame, pos.frame)
        neg = read(
            "It is not the case that exactly twelve mugs were shipped by Corin to Lisette."
        )
        self.assertEqual(neg.frame, dict(pos.frame, negative=True))
        rev = read("Corin wasn't shipped exactly twelve mugs by Lisette.")
        self.assertEqual(rev.frame, dict(neg.frame, actor="Lisette", recipient="Corin"))

    def test_pronoun_needs_local_support(self):
        text = "Shirin was on duty. She transported exactly 13 buckets to Ivan."
        result = read(text)
        self.assertEqual(result.frame["actor"], "Shirin")
        self.assertEqual(text[slice(*result.antecedent)], "Shirin")
        self.assertIsNone(read(text.split(". ")[1]))
        self.assertIsNone(read(text.replace("Shirin was", "Shirin and Helga were")))
        self.assertIsNone(read(text.replace("Ivan", "him")))

    def test_ambiguous_or_wrong_scope(self):
        for text in [
            "It is not the case that Corin did not dispatch exactly four boxes to Lisette.",
            "Dana dispatched exactly four boxes to Dana.",
            "Dana dispatched fewer than four boxes to Bess.",
            "Exactly four boxes were not dispatched by Dana to Bess.",
            "Dana dispatched exactly four boxes to Bess. Dana dispatched exactly four boxes to Bess.",
            "Dana may have dispatched exactly four boxes to Bess.",
            "Dana expected Bess to dispatch exactly four boxes to Lee.",
            "Nobody dispatched exactly four boxes to Bess.",
            "Could Dana have dispatched exactly four boxes to Bess?",
            None,
        ]:
            with self.subTest(text=text):
                self.assertIsNone(read(text))


if __name__ == "__main__":
    unittest.main()
