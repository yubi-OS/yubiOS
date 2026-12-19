"""Offline Q22–23 regression and disclosure tests."""
import unittest
from unittest.mock import patch

import numpy as np
import expansion as e
from expansion_study import study


class ExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard = patch("urllib.request.urlopen",side_effect=AssertionError("network during replay"))
        guard.start()
        cls.addClassCleanup(guard.stop)
        cls.m,cls.sets = e.load()
        cls.locked = e.lock(cls.m,cls.sets["dev"])

    def test_split(self):
        data = e.q.load(e.BASE/"presets.json")
        self.assertEqual(len({r[1].casefold() for r in data["rows"]}),404)
        self.assertEqual(len(self.m["bank"]),56)
        self.assertEqual(len(self.sets["test"]["x"]),306)
        self.assertTrue(set(e.NAMES).isdisjoint(e.EXTRA))
        for c in self.m["families"]:
            from hashlib import sha256
            family = [r for r in data["rows"] if r[0].split("/")[0]==c]
            ranked = sorted(family,key=lambda r:sha256(("34222/"+r[0]).encode()).digest())
            self.assertEqual([r[2] for r in ranked],["ref"]*8+["dev"]*6+["test"]*(len(ranked)-14))
        self.assertEqual(self.locked["searched"],1820)

    def test_no_test_fit(self):
        expected = self.m["rates"].copy()
        data = e.q.load(e.BASE/"presets.json")
        train = [r for r in data["rows"] if r[2]!="test"]
        for i,c in enumerate(self.m["families"]):
            bits = np.array([list(r[3]+r[4]) for r in train if r[0].startswith(c+"/")],int)
            np.testing.assert_allclose(expected[i],(1+bits.sum(0))/(2+len(bits)))

    def test_one_at_a_time(self):
        test = self.sets["test"]
        i = int(np.flatnonzero(test["names"]=="Shower")[0])
        item = dict(vector=test["x"][i].tolist(),primary={},reserve={})
        for _ in range(7):
            reply = e.request(self.m,self.locked,item)
            next_q = reply["next_question"]
            if next_q is None:
                break
            k,j = next_q["stage"],next_q["name"]
            self.assertNotIn(j,item[k])
            v = test["bits"][i,e.NAMES.index(j)] if k=="primary" else test["reserve"][i,e.EXTRA.index(j)]
            item[k][j] = bool(v)
        self.assertEqual(reply["review"]["initial"],"natural")
        self.assertEqual(reply["review"]["final"],"amenity")
        self.assertEqual(len(item["reserve"]),2)
        with self.assertRaises(ValueError):
            e.request(self.m,self.locked,dict(item,gold="amenity"))
        with self.assertRaises(ValueError):
            e.request(self.m,self.locked,dict(item,reserve={"point":1}))

    def test_complete_replay(self):
        got,records = study()
        def compare(v,expected):
            if isinstance(expected,dict):
                self.assertEqual(v.keys(),expected.keys())
                for k in expected:
                    compare(v[k],expected[k])
            elif isinstance(expected,float):
                self.assertAlmostEqual(v,expected,places=8)
            else:
                self.assertEqual(v,expected)
        compare(got,e.q.load(e.BASE/"results.json"))
        for name,rows in records.items():
            for row in rows:
                self.assertEqual(len(row["extra"]),2 if row["flag"] else 0)
                self.assertTrue(set(row["asked"])<=set(row["panel"]))
                if not row["flag"]:
                    self.assertEqual(row["first"],row["final"])
            self.assertEqual(sum(len(r["asked"])+len(r["extra"]) for r in rows),
                             got[name]["expanded"]["checks"])


if __name__=="__main__":
    unittest.main()
