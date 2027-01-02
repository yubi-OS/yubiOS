"""Check Q24 with network disabled. Run from the repository or portable kit."""
import unittest
from unittest.mock import patch

import numpy as np
import recovery as r
from recovery_study import study
from recovery_controls import audit


class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard = patch("urllib.request.urlopen",side_effect=AssertionError("unexpected network"))
        guard.start()
        cls.addClassCleanup(guard.stop)
        cls.model,cls.lock,cls.sets = r.cohorts()

    def test_population_and_lock(self):
        nested = self.sets["nested"]
        titles = {x.casefold() for x in nested["names"]}
        prior = r.e.q.load(r.e.BASE/"presets.json")["rows"]
        self.assertEqual(len(titles),350)
        self.assertFalse(titles.intersection(x[1].casefold() for x in prior))
        self.assertEqual(len(set(nested["groups"])),65)
        with patch.object(r.e,"decide",side_effect=AssertionError("early reserve read")):
            self.assertEqual(r.freeze(),r.e.q.load(r.ROOT/"queues.json"))

    def test_exact_values_and_limits(self):
        p = np.array([.6,.4])
        rates = np.array([[.9,.5],[.1,.5]])
        np.testing.assert_allclose(r.single_value(p,rates),[.3,0],atol=1e-12)
        self.assertAlmostEqual(r.tree_value(p,rates,r.e.branches(p,rates)),.9)
        for _,_,_,plan in r.plans():
            for row in plan["records"]:
                p,tree,rates = row["p"],row["tree"],plan["rates"]
                first,branches = tree
                expected,total = 0.,0.
                for v,(second,_,_) in enumerate(branches):
                    for b in (0,1):
                        mass = p*(rates[:,first] if v else 1-rates[:,first])
                        mass *= rates[:,second] if b else 1-rates[:,second]
                        total += mass.sum()
                        expected += mass.sum()*(mass/mass.sum()).max()
                self.assertAlmostEqual(total,1.)
                self.assertAlmostEqual(row["value"],expected)

    def test_incremental_request(self):
        t = self.sets["nested"]
        for mode in ("tree","single"):
            items = [dict(id=str(i),vector=v.tolist(),primary={},reserve={}) for i,v in enumerate(t["x"][:4])]
            data = dict(mode=mode,budget=3,items=items)
            for _ in range(21):
                out = r.request(self.model,self.lock,data)
                need = out["next_question"]
                if need is None:
                    break
                i,key,stage = int(need["id"]),need["name"],need["stage"]
                matrix,names = (t["bits"],r.e.NAMES) if stage=="primary" else (t["reserve"],r.e.EXTRA)
                self.assertNotIn(key,items[i][stage])
                items[i][stage][key] = bool(matrix[i,names.index(key)])
            self.assertIsNone(out["next_question"])
            self.assertLessEqual(out["spent"],3)
            self.assertEqual(out["spent"],sum(len(x["reserve"]) for x in items))
            self.assertTrue(all(len(x["reserve"])<=2 for x in items))
            if mode=="tree":
                self.assertEqual(out["spent"],2)
            items[0]["gold"] = "barrier"
            with self.assertRaises(ValueError):
                r.request(self.model,self.lock,data)

    def test_replay(self):
        def compare(actual,expected):
            if isinstance(expected,dict):
                self.assertEqual(actual.keys(),expected.keys())
                for k in expected:
                    compare(actual[k],expected[k])
            elif isinstance(expected,list):
                for a,b in zip(actual,expected,strict=True):
                    compare(a,b)
            elif isinstance(expected,float):
                self.assertAlmostEqual(actual,expected,places=8)
            else:
                self.assertEqual(actual,expected)
        results,rows = study()
        compare(results,r.e.q.load(r.ROOT/"results.json"))
        compare(audit(),r.e.q.load(r.ROOT/"controls.json"))
        for k,v in results.items():
            self.assertEqual(v["q23"]["checks"],v["q24"]["checks"])
            self.assertLessEqual(v["single"]["checks"],v["q23"]["checks"])
            self.assertEqual(v["single"]["correct"],sum(row["single"]==row["gold"] for row in rows[k]))


if __name__=="__main__":
    unittest.main()
