"""Check that only the purchased predictions become linked premises."""

import unittest

from q57_bridge import bind, evaluate, wave

BASE = {
    "source": "first report",
    "pool": 0,
    "stamp": "The early shift on Friday at the north office.",
    "cluster": 1,
    "q56": "Aria sent 3 maps to June.",
    "gain": "Aria sent 3 maps to June.",
    "family": "shared",
    "purchased": True,
    "gold": {
        "actor": "Aria",
        "recipient": "June",
        "verb": "send",
        "count": 3,
        "item": "maps",
        "negative": False,
    },
}
R = {
    **BASE,
    "source": "second report",
    "gold": {**BASE["gold"], "actor": "June", "recipient": "Aria"},
    "gain": "June sent 3 maps to Aria.",
    "q56": "3 maps were sent to Aria by June.",
}


class BridgeTests(unittest.TestCase):
    def test_bind_without_labels(self):
        peers = [
            dict(R, stamp=R["stamp"].replace("north", "south")),
            dict(R, purchased=False),
            dict(R, pool=1),
            dict(R, cluster=3),
            dict(BASE, source=R["source"], family="hidden"),
        ]
        self.assertEqual(bind(BASE, peers[:4]), [BASE])
        self.assertEqual(bind(BASE, peers + [BASE, BASE, R]), [BASE, peers[4]])
        self.assertIsNone(evaluate(dict(BASE, stamp=""), [R]))

    def test_no_oracle_premises(self):
        # A missed link leaves the prediction incomplete but stays in the reference.
        missing = evaluate(BASE, [BASE, dict(R, cluster=0)])
        y, p = missing["judgments"]["conditional"]
        self.assertEqual(y, "inconsistent")
        self.assertEqual(p["gain_cluster"], "contradicted")
        direct = evaluate(BASE, [BASE, R])
        self.assertEqual(direct["judgments"]["free"][1]["gain_cluster"], "supported")
        self.assertEqual(
            direct["judgments"]["conditional"][1]["gain_cluster"], "inconsistent"
        )
        self.assertEqual(
            direct["judgments"]["conditional"][1]["gain_self"], "contradicted"
        )

    def test_uncertain_and_missing(self):
        denied = dict(
            BASE,
            q56="Bad caption.",
            gain="Aria did not send 3 maps to June.",
            gold=dict(BASE["gold"], negative=True),
        )
        case = evaluate(denied, [denied])
        y, p = case["judgments"]["conditional"]
        self.assertEqual(
            (y, p["gain_cluster"], p["q56_cluster"]), ("unknown", "unknown", "defer")
        )
        broken = dict(denied, gain=BASE["gain"])
        a = wave([broken, dict(R, stamp="", family="hidden")])
        self.assertEqual(a["hidden"]["reports"], 0)
        result = a["main"]["conditional"]["gain_cluster"]
        self.assertEqual(result["correct_ignoring_rule"], 1)
        self.assertEqual(result["new_false_exclusions"], 1)
