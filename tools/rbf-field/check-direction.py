"""Replay Q20 without a network and check the direction, cost and record boundary."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import direction as d
from direction_controls import controls
from direction_transfer import EXTRA, evaluate


class TestDirection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard=patch("urllib.request.urlopen",side_effect=AssertionError("unexpected network call"))
        guard.start()
        cls.addClassCleanup(guard.stop)
        cls.bank,cls.labels,_,_=d.datasets()
        cls.x=d.evidence_vectors()[:6]
        cls.probes=d.probe_bank()
        cls.model=d.direction(cls.bank,cls.labels,cls.x,cls.probes)

    def compare(self,actual,expected):
        if isinstance(expected,dict):
            self.assertEqual(actual.keys(),expected.keys())
            for k in expected:
                self.compare(actual[k],expected[k])
        elif isinstance(expected,list):
            for a,b in zip(actual,expected,strict=True):
                self.compare(a,b)
        elif isinstance(expected,float):
            self.assertAlmostEqual(actual,expected,places=9)
        else:
            self.assertEqual(actual,expected)

    def test_replay(self):
        report=d.study()
        self.compare(report["summary"],d.load(d.HERE/"results.json"))
        self.compare(controls(),d.load(d.HERE/"controls.json"))
        self.compare(evaluate(),d.load(EXTRA/"results.json"))
        for r in report["records"]:
            self.assertEqual(len(set(q["probe"] for q in r["questions"])),4)
            self.assertAlmostEqual(r["prior"]+sum(q["weight"] for q in r["questions"] if q["yes"]),r["post"])
            self.assertEqual(r["prediction"],r["candidates"][int(r["post"]>0)])
            for chart in r["charts"].values():
                self.assertAlmostEqual(sum(chart["occupancy"].values()),1.)

    def test_derivative(self):
        n=len(self.bank)
        charts=d.project(d.normalize(np.vstack((self.bank,self.x))),np.arange(n+len(self.x))<n)[0]
        families=np.unique(self.labels)
        pair=np.searchsorted(families,self.model["pair"])
        row=np.arange(len(self.x))
        for chart,y in charts.items():
            r,q=y[:n],y[n:]
            tau=self.model["stats"][chart]["tau"]
            prob,g=d.boltzmann(r,self.labels,families,q,pair,tau)
            np.testing.assert_allclose(np.sum(g*q,axis=1),0,atol=1e-10)
            np.testing.assert_allclose(prob.sum(1),1)
            step=1e-5
            def evaluate_at(h):
                z=np.cos(h)*q+np.sin(h)*d.unit(g)
                # Independent class means on the geodesic, with no softmax helper.
                means=np.column_stack([np.exp((z@r[self.labels==f].T-1)/tau).mean(1) for f in families])
                return np.log2(means[row,pair[:,1]]/means[row,pair[:,0]])
            slope=(evaluate_at(step)-evaluate_at(-step))/(2*step)
            np.testing.assert_allclose(slope,np.linalg.norm(g,axis=1),atol=1e-7)

    def test_reciprocal_and_singleton(self):
        reverse=d.direction(self.bank,self.labels,self.x,self.probes,reverse=True)
        one=d.direction(self.bank,self.labels,self.x[:1],self.probes)
        np.testing.assert_allclose(reverse["prior"],-self.model["prior"])
        for k,w in self.model["weights"].items():
            np.testing.assert_allclose(reverse["weights"][k],-w,atol=1e-10)
            np.testing.assert_allclose(one["weights"][k],w[:1],atol=1e-9)
        for c in ("native","powered"):
            np.testing.assert_allclose(reverse["stats"][c]["log_odds"],-self.model["stats"][c]["log_odds"])
        w=self.model["weights"]["full"]
        np.testing.assert_array_equal(np.sort(d.select(w)),np.sort(d.select(-w)))
        np.testing.assert_array_equal(d.decision(self.model,np.zeros_like(w))[0], self.model["pair"][:,0])

    def test_blind_replies(self):
        with TemporaryDirectory() as temp:
            base=Path(temp)
            items=[dict(id="case",vector=self.x[0].tolist())]
            d.request(items,base/"q")
            items[0]["label"]="Place"
            d.request(items,base/"labeled")
            a=d.load(base/"q/reply-template.json")
            self.assertEqual(a,d.load(base/"labeled/reply-template.json"))
            d.apply(base/"q",a,base/"partial")
            self.assertIsNone(d.load(base/"partial/review.json")[0]["review_candidate"])
            with self.assertRaises(ValueError):
                d.apply(base/"q",{"case":{"unknown":True}},base/"bad")
            with self.assertRaises(ValueError):
                d.apply(base/"q",{"wrong":{}},base/"bad")
            d.apply(base/"q",{"case":dict.fromkeys(a["case"],False)},base/"complete")
            r=d.load(base/"complete/review.json")[0]
            self.assertEqual(r["review_candidate"],r["candidates"][0])


if __name__=="__main__":
    unittest.main()
