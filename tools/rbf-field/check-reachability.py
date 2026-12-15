"""Q28. Re-solve both panels, replay frozen rankings and test signed degrees offline."""
from itertools import product,combinations
import unittest
from unittest.mock import patch

import numpy as np

from recovery_study import grouped
import reach_diagnostics as diag
from reach_request import request
from reach_study import study, r, w, auc_rows


class ReachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard = patch("urllib.request.urlopen",side_effect=AssertionError("unexpected network"))
        guard.start()
        cls.addClassCleanup(guard.stop)

    def compare(self,a,b):
        if isinstance(b,dict):
            self.assertEqual(a.keys(),b.keys())
            for k in b:
                self.compare(a[k],b[k])
        elif isinstance(b,list):
            self.assertEqual(len(a),len(b))
            for v,z in zip(a,b):
                self.compare(v,z)
        elif isinstance(b,float):
            self.assertAlmostEqual(a,b,places=7)
        else:
            self.assertEqual(a,b)

    def test_minima_and_ties(self):
        p = np.array([.75,.25])
        like = np.array([[.4,.8],[.4,.8]])
        self.assertEqual(r.minimum(p,like,1),[0,1])
        self.assertIsNone(r.minimum(p,like[:1],1))
        self.assertIsNone(r.minimum(np.array([.5,.5]),np.array([[.5,.5]]),1))
        gen = np.random.default_rng(28005)
        for _ in range(8):
            p = gen.dirichlet(np.ones(4))
            v = gen.uniform(.1,.9,size=(7,4))
            direct = r.small(p,v,7)
            for c in range(len(p)):
                path = r.minimum(p,v,c)
                self.assertEqual(None if path is None else len(path),
                                 len(direct[c]) if c in direct else None)

    def test_all_witnesses_and_minimality(self):
        curves = r.t.q.load(r.ROOT/"curves.json")
        for key,one in zip(r.PANELS,[327,332]):
            expected = r.t.q.load(r.ROOT/(key+"-paths.json"))
            actual = r.solve_panel(key,1)
            def sizes(v):
                return [[len(a) if a is not None else -1 for a in row] for row in v]
            self.assertEqual(sizes(actual),sizes(expected))
            stats,_ = r.summarize(key,expected)
            self.compare(stats,curves[key])
            self.assertEqual(stats["curve"][1]["ceiling"],one)
            self.assertEqual(stats["curve"][-1]["ceiling"]+stats["unreachable"],430)

    def test_explicit_walsh_transform(self):
        # Independent sum over all characters on the full answer cube.
        gen = np.random.default_rng(28004)
        for k in (2,3):
            for _ in range(30):
                p = gen.dirichlet(np.ones(4))
                rates = gen.uniform(.05,.95,size=(4,k))
                score = w.scores(p,rates,k)
                z = np.array(list(product([-1,1],repeat=k)))
                response = np.zeros((len(z),len(p)))
                for i,row in enumerate(z):
                    l = np.where(row[:,None]>0,rates.T,1-rates.T)
                    b = r.winner(p,l,range(k))
                    response[i,b] = int(b not in r.small(p,l,k-1))
                total = 0.
                for degree in range(k+1):
                    for s in combinations(range(k),degree):
                        coeff = z[:,s].prod(1)@response/len(z)
                        total += p@(coeff*(2*rates[:,s]-1).prod(1))
                    self.assertAlmostEqual(total,score["degree"+str(degree)][0])
        self.assertEqual(auc_rows(np.ones((1,2)),np.array([[True,False]]))[0],.5)

    def test_upper_tail_keeps_unchanged_draws(self):
        # Strictly positive group contributions attain the observed sum
        # exactly when all signs are positive, even with repeated titles.
        d = np.array([.41,.42,.43,.44,.45,.46,.47,.48,.49,.01])
        ids = np.array([0,1,2,3,4,5,6,7,8,0])
        draws = np.random.default_rng(24001).choice([-1,1],size=(9999,9))
        expected = (1+int((draws==1).all(axis=1).sum()))/10000
        self.assertEqual(grouped(d,ids)["upper_p"],expected)

    def test_locks_and_performance(self):
        stats,_ = study()
        self.compare(stats,r.t.q.load(r.ROOT/"results.json"))
        for v in stats.values():
            for a in v["modes"].values():
                self.assertEqual(a["correct"],279+a["repairs"]-a["harms"])
                self.assertLessEqual(a["first_time"],v["minimum_k"])

    def test_post_plan_audit(self):
        expected = r.t.q.load(r.ROOT/"diagnostics.json")
        for key in r.PANELS:
            self.compare(diag.audit(key),expected[key])
        actual = diag.mixed()
        for side in [actual,expected["mixed"]]:
            for row in side["witnesses"]:
                row.pop("indices")  # Alternative minimizers are valid.
        self.compare(actual,expected["mixed"])

    def test_reader(self):
        data = r.inputs("skills")
        item = dict(vector=data["x"][0].tolist())
        out = request(item)
        self.assertIsNone(out["observed"])
        answers = {key:False for key,_ in out["questions"]}
        seen = request(dict(item,answers=answers))
        self.assertEqual(out["questions"],seen["questions"])
        self.assertIsNotNone(seen["observed"])
        self.assertAlmostEqual(sum(out["signed_layers"]),out["estimated_minimal_repair"])
        for bad in [dict(item,gold=11),dict(item,k=True),dict(item,vector=[1.]*48),
                    dict(item,answers={"unknown":False})]:
            with self.assertRaises(ValueError):
                request(bad)


if __name__=="__main__":
    unittest.main()
