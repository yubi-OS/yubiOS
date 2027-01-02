"""End-to-end checks on the query-facing reader, no network or weights required."""

import copy
import unittest

from q58_runtime import SourceIndex, pair_status, source_verdict

F = "On Monday morning at North, Aria sent exactly 3 maps to June."
R = "On Monday morning at North, June sent exactly 3 maps to Aria."
L = "On Monday morning at North, there was at most one shipment of maps between Aria and June."
C = "Aria sent 3 maps to June."
V = "June sent 3 maps to Aria."


class IndexTests(unittest.TestCase):
    def test_crossed_reports(self):
        bad = [s.replace("maps", "cards") for s in [F, R, L]]
        answer = source_verdict([bad[0], F, bad[1], L, bad[2]], R)
        self.assertEqual(answer["indices"], [1, 3])
        self.assertEqual(answer["prediction"], "contradicted")

    def test_reverse_return(self):
        result = source_verdict([F, R.replace("North", "South"), L], R)
        self.assertEqual(result["prediction"], "contradicted")
        self.assertEqual(pair_status(result), "distinct")
        self.assertEqual(source_verdict([F, R], R)["prediction"], "supported")
        self.assertEqual(source_verdict([F, R, L], R)["prediction"], "inconsistent")

    def test_partial(self):
        idx = SourceIndex([L, R, F])
        for kw in [
            {"available": [1]},
            {"candidates": {2: [C]}},
            {"candidates": {2: [C], 1: [C]}},
        ]:
            self.assertEqual(idx.answer(R, **kw)["prediction"], "defer")
        self.assertEqual(
            idx.answer(R, available=[2, 1], candidates={2: [C], 1: [V]})["prediction"],
            "inconsistent",
        )

    def test_replay(self):
        idx = SourceIndex([F, L, F])
        opts = {"candidates": {0: [V, C], 2: [C]}}
        x = idx.answer(R, **opts)
        self.assertEqual(x["chosen"], [1, 0])
        self.assertEqual(pair_status(x), "same")
        self.assertTrue(idx.replay(R, x, **opts))
        self.assertFalse(idx.replay(R, x))
        broken = copy.deepcopy(x)
        broken["indices"].pop()
        self.assertFalse(idx.replay(R, broken, **opts))
        self.assertFalse(SourceIndex([F, L, R]).replay(R, x, **opts))

    def test_missing(self):
        a = F.replace(" at North", "")
        x = source_verdict([a, L, a], R, candidates={0: [C], 2: [C]})
        self.assertEqual(x["prediction"], "unknown")
        self.assertEqual(pair_status(x), "ambiguous")
        self.assertEqual(source_verdict([a, L, a], R, budget=3)["prediction"], "defer")

    def test_unsupported(self):
        self.assertEqual(source_verdict(["Perhaps " + F, L], R)["prediction"], "defer")
        self.assertEqual(source_verdict([L], R)["prediction"], "unknown")
        self.assertEqual(source_verdict([F], L)["prediction"], "defer")
        self.assertEqual(
            source_verdict([F, L], R, candidates={0: [""]})["prediction"], "defer"
        )
