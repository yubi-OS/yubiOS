"""Offline Q21 invariants, exhaustive panel completions and measured replay."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from pole import certificate
from pole_study import ROOT, COMMON, cohorts, q, study, walk


class Pole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard = patch("urllib.request.urlopen",side_effect=AssertionError("unexpected network"))
        guard.start()
        cls.addClassCleanup(guard.stop)

    def test_boundaries(self):
        w = dict(a=-1., b=2.)
        self.assertIsNone(certificate(0,w,dict(a=False,b=None))["side"])
        self.assertEqual(certificate(0,w,dict(a=False,b=False))["side"],0)
        self.assertEqual(certificate(0,w,dict(b=True))["side"],1)
        self.assertEqual(certificate(-3,w,{})["side"],0)
        self.assertEqual(certificate(0,dict(a=0.),{})["side"],0)
        for invalid in (dict(b=1), dict(c=True)):
            with self.assertRaises(ValueError):
                certificate(0,w,invalid)
        with self.assertRaises(ValueError):
            certificate(0,dict(a=np.nan),{})

    def test_exhaustive(self):
        bank,labels,_,_ = q.datasets()
        count = 0
        for _,(_,req,x,_,_) in cohorts():
            model = q.direction(bank,labels,x,q.probe_bank())
            for i,r in enumerate(req):
                prior = float(model["prior"][i])
                for keys in (r["ask"],COMMON):
                    w = {k:float(model["weights"]["full"][i,q.NAMES.index(k)]) for k in keys}
                    values = np.array(list(w.values()))
                    target = np.sqrt(abs(values)/sum(abs(values)))
                    upper = prior + np.maximum(0,values).sum()
                    for bits in product((False,True),repeat=4):
                        ans = dict(zip(keys,bits))
                        score = prior + sum(w[k] for k in keys if ans[k])
                        z = target * np.where((values>0)==bits, 1, -1)
                        self.assertAlmostEqual(score,upper-sum(abs(values))*sum((z-target)**2)/4)
                        for ordered in (False,True):
                            side,trace = walk(prior,w,ans.get,ordered)
                            self.assertEqual(side,int(score>0))
                            for low,high,_ in trace:
                                self.assertTrue(low-1e-12 <= score <= high+1e-12)
                        count += 1
        self.assertEqual(count,10592)

    def test_instrument(self):
        _,(_,_,x,_,_) = next(cohorts())
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            q.request([dict(id="demo", vector=x[0].tolist())],base/"request")
            answers = {}
            for step in range(5):
                out = base/str(step)
                q.apply(base/"request",{"demo":answers},out)
                row = q.load(out/"review.json")[0]
                cert = row["certificate"]
                self.assertEqual(cert["resolved"],step)
                if cert["candidate"] is not None:
                    break
                answers[cert["next_question"]] = False
            self.assertEqual(cert["candidate"],row["candidates"][0])

    def test_replay(self):
        actual, records = study()
        def compare(a,b):
            if isinstance(b,dict):
                self.assertEqual(a.keys(),b.keys())
                for k in b:
                    compare(a[k],b[k])
            elif isinstance(b,float):
                self.assertAlmostEqual(a,b,places=8)
            else:
                self.assertEqual(a,b)
        from pole_occupancy import audit
        compare(audit(),q.load(ROOT/"occupancy.json"))
        compare(actual,q.load(ROOT/"results.json"))
        for row in records["nested"]:
            s = row["s7"]
            self.assertAlmostEqual(np.linalg.norm(s["xyz"]),1.)
            self.assertAlmostEqual(np.linalg.norm(np.array(s["xyz"])-actual["s7"]["pole"]),s["gap"])
            self.assertAlmostEqual(s["steps"][q.NAMES.index("participants")],0.)


if __name__=="__main__":
    unittest.main()
