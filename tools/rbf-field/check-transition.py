"""Network-free regression tests for Q27 on both evidence panels."""
import unittest
from unittest.mock import patch

import numpy as np

import transition as t
from transition_study import study
from transition_request import request
from transition_bounds import audit


class TransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard = patch("urllib.request.urlopen",side_effect=AssertionError("unexpected network"))
        guard.start()
        cls.addClassCleanup(guard.stop)
        cls.models = t.q.load(t.ROOT/"model.json")
        cls.locks = t.q.load(t.ROOT/"queues.json")

    def compare(self,a,b):
        if isinstance(b,dict):
            self.assertEqual(a.keys(),b.keys())
            for key in b:
                self.compare(a[key],b[key])
        elif isinstance(b,list):
            self.assertEqual(len(a),len(b))
            for left,right in zip(a,b):
                self.compare(left,right)
        elif isinstance(b,float):
            self.assertAlmostEqual(a,b,places=6)
        else:
            self.assertEqual(a,b)

    def test_two_challengers_and_stay(self):
        p = np.array([[.4,.3,.3]])
        r = np.array([[.5,.8],[.99,.8],[.01,.8]])
        f = t.law(p,r)
        np.testing.assert_allclose(f["T"][0],[[0,.5,.5],[1,0,0]])
        np.testing.assert_allclose(f["mass"].sum(-1),1)
        np.testing.assert_allclose((f["post"]*f["mass"][...,None]).sum(2)[0],np.repeat(p,2,0))

    def test_out_of_group_refit(self):
        for panel in t.PANELS:
            train,_,v,_,_ = t.data(panel)
            new,counts = t.fit(train,v)
            self.compare(new,self.models[panel]["params"])
            expected = np.zeros_like(counts)
            for a,j,b,n in self.models[panel]["empirical"]:
                expected[a,j,b] = n
            np.testing.assert_array_equal(expected,counts)
            np.testing.assert_array_equal(counts.sum((0,2)),len(train["x"]))

    def test_blind_mass_and_signed_gain(self):
        for panel in t.PANELS:
            train,x,v,_,_ = t.data(panel)
            f = t.frame(train,x,v)
            probs = t.predict(f,self.models[panel]["params"])
            self.assertEqual(t.seal(f,probs),self.locks[panel])
            np.testing.assert_allclose(f["T"].sum(-1),1)
            self.assertTrue(((f["T"]>0).sum(-1)<=2).all())
            for p in probs.values():
                np.testing.assert_allclose(p.sum(1),1)
                self.assertTrue(np.all((p>=0)&(p<=1)))
            net = np.zeros_like(f["mass"])
            net[f["index"]] = probs["direct"][:,0]-probs["direct"][:,1]
            gain = np.array([t.prior.r.single_value(p,f["rates"]) for p in f["p"]])
            np.testing.assert_allclose((net*f["mass"]).sum(-1),gain,atol=1e-12)

    def test_reader(self):
        _,x,_,fields,_ = t.data("skills")
        lock = self.locks["skills"]
        item = dict(vector=x[lock["eligible"][0]].tolist(),field=fields[lock["questions"][0]][0])
        output = request(item)
        self.assertAlmostEqual(sum(output["destinations"].values()),1)
        self.assertIsNone(output["observed"])
        self.assertTrue(any(b["changed"] for b in output["branches"]))
        for z in (0,1):
            got = request(dict(item,answer=bool(z)))
            self.assertEqual(got["observed"],output["branches"][z])
        for bad in (dict(item,answer=0),dict(item,gold="11"),dict(item,vector=[1.]*48)):
            with self.assertRaises(ValueError):
                request(bad)

    def test_measured_results(self):
        for panel in t.PANELS:
            stats,rows = study(panel)
            self.compare(stats,t.q.load(t.ROOT/"results.json")[panel])
            e = stats["events"]
            self.assertEqual(len(rows),e["repairs"]+e["harms"]+e["wrong_to_wrong"])
            self.assertEqual(len(rows),e["changes"])
            d = stats["destination"]
            np.testing.assert_allclose(np.sum(d["expected"],axis=1),np.sum(d["observed"],axis=1))
            bounds = audit(panel)
            self.compare(bounds,t.q.load(t.ROOT/"bounds.json")[panel])
            self.assertEqual(bounds["recoverable"]+bounds["no_branch"]+
                             bounds["possible_unrealized"],bounds["initial_errors"])
            self.assertEqual(bounds["recoverable"],len({r["id"] for r in rows if r["actual"]=="repair"}))
            if panel=="activities":
                self.assertEqual([stats["review"]["all_best"][k] for k in
                                  ("repairs","harms","wrong_to_wrong")],[33,19,27])


if __name__=="__main__":
    unittest.main()
