"""Refit Q25, validate information boundaries and replay the full study offline."""
import unittest
from unittest.mock import patch

import numpy as np

import calibration as c
from calibration_request import request
from calibration_study import study
from calibration_controls import audit, exact


class CalibrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard = patch("urllib.request.urlopen",side_effect=AssertionError("unexpected network"))
        guard.start()
        cls.addClassCleanup(guard.stop)
        cls.model,cls.locked,cls.train,cls.sets = c.data()
        cls.params = c.e.q.load(c.ROOT/"model.json")

    def compare(self,a,b):
        if isinstance(b,dict):
            self.assertEqual(a.keys(),b.keys())
            for k in b:
                self.compare(a[k],b[k])
        elif isinstance(b,list):
            self.assertEqual(len(a),len(b))
            for u,v in zip(a,b):
                self.compare(u,v)
        elif isinstance(b,float):
            self.assertAlmostEqual(a,b,places=8)
        else:
            self.assertEqual(a,b)

    def test_refit_and_locks(self):
        params,queues = c.freeze()
        self.compare(params,self.params)
        self.assertEqual(queues,c.e.q.load(c.ROOT/"queues.json"))
        groups = self.sets["names"]["groups"]
        keys = [r[0] for r in c.e.q.load(c.e.BASE/"presets.json")["rows"] if r[2]=="test"]
        self.assertEqual(257,len(set(keys)-set(groups)))
        self.assertEqual(257,len(self.train["gold"]))
        self.assertEqual(299,len(self.sets["terms"]["x"]))
        self.assertEqual(1024,self.sets["terms"]["x"].shape[1])
        self.assertEqual(len(c.FIELDS),len(set(c.FIELDS)))

    def test_blind_queue(self):
        t = self.sets["terms"]
        blind = {k:t[k] for k in ("x","bits")}
        plan,static = c.design(self.model,self.locked,blind)
        seal = c.seal(plan,static,self.params)
        self.assertEqual(seal,c.e.q.load(c.ROOT/"queues.json")["terms"])
        for mode,queue in seal["queues"].items():
            pred,log = c.serve(plan,static,self.params,len(queue),lambda *a:False,mode,1)
            self.assertEqual([i for i,*_ in log],queue)
            self.assertTrue(all(g>0 for _,_,_,_,g in log))
        pred,log = c.serve(plan,static,self.params,0,self.fail)
        np.testing.assert_array_equal(pred,plan["free"])
        self.assertEqual(log,[])

    def test_gain_and_signs(self):
        p = np.array([.5,.5])
        rates = np.array([[1.,.5],[0.,.5]])
        np.testing.assert_allclose(c.r.single_value(p,rates),[.5,0])
        np.testing.assert_allclose(c.e.info(p,rates),[np.log(2),0])
        with self.assertRaises(ValueError):
            c.update(p,rates,0,None)
        self.assertEqual(exact(np.array([1,1,1,-1]),["a","a","b","b"])["upper_p"],.5)

    def test_resumable_batch(self):
        t = self.sets["terms"]
        items = [dict(id=str(i),vector=v.tolist(),primary={},reserve={}) for i,v in enumerate(t["x"][:4])]
        batch = dict(items=items,budget=4,steps=2)
        for _ in range(21):
            out = request(self.model,self.locked,batch)
            q = out["next_question"]
            if q is None:
                break
            i,k,name = int(q["id"]),q["stage"],q["name"]
            self.assertNotIn(name,items[i][k])
            m,keys = (t["bits"],c.e.NAMES) if k=="primary" else (t["reserve"],c.e.EXTRA)
            items[i][k][name] = bool(m[i,keys.index(name)])
        self.assertIsNone(out["next_question"])
        self.assertTrue(0<out["spent"]<=4)
        self.assertEqual(out["spent"],sum(len(x["reserve"]) for x in items))
        self.assertTrue(all(len(x["reserve"])<=2 for x in items))
        for bad in [dict(batch,budget=True),dict(batch,steps=3),dict(batch,items=[items[0]]*2),
                    dict(batch,items=[dict(items[0],gold=0)],budget=0),
                    dict(batch,items=[dict(items[0],reserve={"area":1})],budget=0)]:
            with self.assertRaises(ValueError):
                request(self.model,self.locked,bad)

    def test_results(self):
        stats,rows = study()
        self.compare(stats,c.e.q.load(c.ROOT/"results.json"))
        self.compare(audit(),c.e.q.load(c.ROOT/"controls.json"))
        for k,t in stats.items():
            self.assertEqual(len(rows[k]),t["eligible"])
            self.assertEqual(sum(v["observed"] for v in rows[k] if v["full_selected"]),
                             t["ranking"]["full"]["net"])
            for v in t["sequential"]["modes"].values():
                self.assertEqual(v["checks"],t["sequential"]["budget"])


if __name__=="__main__":
    unittest.main()
