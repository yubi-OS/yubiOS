"""Network-free Q26 refit, policy checks and regression tests."""
import unittest
from unittest.mock import patch

import numpy as np

import repair as m
from repair_request import request
from repair_diagnostics import audit, split_gain
from repair_study import study


class RepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard = patch("urllib.request.urlopen",side_effect=AssertionError("unexpected network"))
        guard.start()
        cls.addClassCleanup(guard.stop)
        cls.train,cls.x,cls.ids,cls.data = m.bank()
        cls.params = m.e.q.load(m.ROOT/"model.json")
        cls.f = m.frame(cls.train,cls.x)

    def compare(self,v,w):
        if isinstance(w,dict):
            self.assertEqual(v.keys(),w.keys())
            for k in w:
                self.compare(v[k],w[k])
        elif isinstance(w,list):
            self.assertEqual(len(v),len(w))
            for a,b in zip(v,w):
                self.compare(a,b)
        elif isinstance(w,float):
            self.assertAlmostEqual(v,w,places=6)
        else:
            self.assertEqual(v,w)

    def test_group_isolation(self):
        groups = {}
        for code,title,fold,bits in self.data["rows"]:
            self.assertEqual(groups.setdefault(m.group(code),fold),fold)
            self.assertEqual(len(bits),41)
            self.assertLessEqual(set(bits),set("01"))
        self.assertEqual(self.train["x"].shape,(442,1024))
        self.assertEqual(self.x.shape,(430,1024))
        self.assertEqual(len(self.f["classes"]),22)
        self.assertFalse(set(map(bytes,self.train["x"])) & set(map(bytes,self.x)))

    def test_refit_and_seal(self):
        params = m.fit(self.train)
        self.compare(params,self.params)
        self.compare(m.seal(self.f,params),m.e.q.load(m.ROOT/"queues.json"))
        self.assertAlmostEqual(sum(params["states"]),sum(params["weighted_outcomes"]))
        self.assertEqual(len(set(m.FIELDS)),len(m.FIELDS))

    def test_no_answer_leakage(self):
        original = m.e.q.load(m.ROOT/"queues.json")
        for choice in ("shared","information","full"):
            locked = original[choice]
            modes = ("information","full") if choice=="shared" else (choice,)
            for mode in modes:
                for bit in (False,True):
                    _,log = m.schedule(self.f,self.params,mode,locked["budget"],lambda _:bit,
                                       steps=1,joint=choice!="shared")
                    self.assertEqual([a["row"] for a in log],locked["queues"][mode])
                    wanted = dict(zip(locked["indices"],locked["fields"]))
                    self.assertTrue(all(wanted[a["row"]]==a["field"] for a in log))
        pred,trace = m.schedule(self.f,self.params,"full",0,self.fail)
        np.testing.assert_array_equal(pred,self.f["p"].argmax(1))
        self.assertFalse(trace)

    def test_probability_law(self):
        x = m.first(self.f,self.params)
        for key,prob in x["probs"].items():
            np.testing.assert_allclose(prob.sum(1),1)
            self.assertTrue(np.all((0<=prob)&(prob<=1)))
            np.testing.assert_allclose(prob[:,0]-prob[:,1],x["scores"][key])
        p = np.array([.9,.1])
        rates = np.array([[.6],[.4]])
        self.assertGreater(m.e.info(p,rates)[0],0)
        self.assertIsNone(m.offers(p,rates,np.zeros(26)))
        with self.assertRaises(ValueError):
            m.update(p,rates,0,None)

    def test_decomposition(self):
        # Each answer can favor a different challenger to the old winner.
        p = np.array([.4,.3,.3])
        rates = np.array([[.5,.8],[1.,.8],[0.,.8]])
        repair,harm = split_gain(p,rates)
        np.testing.assert_allclose(repair,[.6,0])
        np.testing.assert_allclose(harm,[.4,0])
        np.testing.assert_allclose(repair-harm,m.r.single_value(p,rates),atol=1e-12)
        self.compare(audit(),m.e.q.load(m.ROOT/"diagnostics.json"))

    def test_review_and_unknowns(self):
        rows = [dict(id=str(i),vector=v.tolist(),answers={}) for i,v in enumerate(self.x[:3])]
        batch = dict(items=rows,budget=1)
        a = request(batch)["next_question"]
        self.assertIsNotNone(a)
        rows[int(a["id"])]["answers"][a["field"]] = None
        self.assertEqual(a,request(batch)["next_question"])
        rows[int(a["id"])]["answers"][a["field"]] = False
        out = request(batch)
        self.assertEqual(out["spent"],1)
        self.assertIsNone(out["next_question"])
        for bad in [dict(batch,budget=True),dict(batch,steps=3),dict(batch,items=rows+rows),
                    dict(batch,items=[dict(rows[0],gold="11")]),
                    dict(batch,items=[dict(rows[0],answers={a["field"]:0})])]:
            with self.assertRaises(ValueError):
                request(bad)

    def test_replay(self):
        stats,rows,traces = study()
        self.compare(stats,m.e.q.load(m.ROOT/"results.json"))
        self.assertEqual(len(rows),stats["primary"]["eligible"])
        for mode,data in stats["primary"]["policies"].items():
            events = [a["observed"] for a in rows if mode in a["selected"]]
            self.assertEqual((len(events),sum(events)),(data["checks"],data["net"]))
        for stage,policies in traces.items():
            for key,trace in policies.items():
                self.assertEqual(len(trace),stats[stage]["budget"])
                self.assertEqual(len({(r["row"],r["field"]) for r in trace}),len(trace))
                self.assertTrue(all(0<r["step"]<=2 for r in trace))


if __name__=="__main__":
    unittest.main()
