"""Q58 checks against direct enumeration of counts and controlled changes."""

import itertools
import json
import unittest

from q58_ledger import read, relation, replay, verify

F = "On Monday morning at North, Aria sent exactly 3 maps to June."
R = "On Monday morning at North, June sent exactly 3 maps to Aria."
P = "Exactly 3 maps were sent to June by Aria on Monday morning at North."
U = "On Monday morning at North, there was at most one shipment of maps between Aria and June."
V = "Fewer than two shipments of maps between June and Aria occurred on Monday morning at North."
ANY = F.replace(" at North", "")
FRAME = {
    "actor": "Aria",
    "recipient": "June",
    "verb": "send",
    "count": 3,
    "item": "maps",
    "negative": False,
}


class Q58LedgerTests(unittest.TestCase):
    def test_verification_contract(self):
        for line in (F, P, ANY):
            self.assertTrue(verify(line, FRAME)["matched"])
            self.assertEqual(verify(line, FRAME)["unique"], line != ANY)
        for line in (U, V, f'"{F}"', F + " Maybe.", None):
            self.assertFalse(verify(line, FRAME)["matched"])
        for changes in (
            {"actor": "Omar"},
            {"recipient": "Kai"},
            {"verb": "give"},
            {"count": 4},
            {"item": "keys"},
            {"negative": True},
            {"count": 3.0},
            {"negative": 0},
            {"event": "supplied"},
        ):
            self.assertFalse(verify(F, dict(FRAME, **changes))["matched"])
        self.assertFalse(
            verify(F.replace("3", "1"), dict(FRAME, count=True))["matched"]
        )

    def test_no_silent_deletion(self):
        lines = [F, U, R]
        other = dict(FRAME, actor="June", recipient="Aria")
        for bad in ([], [FRAME], [FRAME, None], [FRAME, FRAME], [FRAME, other, other]):
            out = read(lines, R, proposals=bad)
            self.assertEqual(out["prediction"], "defer")
            self.assertIsNone(out["certificate"])
        out = read(lines, R, proposals=[FRAME, other])
        self.assertEqual(out["prediction"], "inconsistent")
        self.assertEqual(relation(out, 0, 1), "inconsistent")
        self.assertEqual(out["certificate"]["possible_truth"], [])

    def test_ambiguous_witnesses(self):
        result = read([V, ANY], R, proposals=[FRAME])
        self.assertEqual(result["bindings"], {"contradicted": 1, "unknown": 1})
        self.assertEqual(result["prediction"], "unknown")
        self.assertEqual(result["certificate"]["surviving_indices"], [[0, 1]])
        self.assertEqual(read([V, ANY], R, "force_north")["prediction"], "contradicted")
        # South is unavailable to the ambiguous report, due to its different total.
        clash = F.replace("North", "South").replace("3", "5")
        forced = read([V, ANY, clash], R)
        self.assertEqual(forced["prediction"], "contradicted")
        self.assertEqual(forced["certificate"]["surviving_indices"], [[0], [0]])
        self.assertEqual(relation(forced, 0, 1), "distinct")
        # North is unavailable if the positive reverse is attested there.
        other = read([V, ANY, R], R)
        self.assertEqual(other["prediction"], "supported")
        self.assertEqual(other["certificate"]["surviving_indices"], [[1], [0]])

    def test_identity_is_stricter_than_coincidence(self):
        for lines, expected in (
            ([F, P], "ambiguous"),
            ([F, P, V], "same"),
            ([F, P.replace("North", "South"), V], "distinct"),
            ([F, ANY, V], "ambiguous"),
            ([F, R], "distinct"),
            ([ANY, R.replace(" at North", ""), U], "distinct"),
            ([F, P.replace("morning", "afternoon"), U], "distinct"),
            ([F, P.replace("Monday", "Tuesday"), U], "distinct"),
            ([F, P.replace("maps", "keys"), V], "ambiguous"),
            ([F, P.replace("3", "0").replace("North", "South"), V], "ambiguous"),
        ):
            self.assertEqual(relation(read(lines, R), 0, 1), expected)
        with self.assertRaises(ValueError):
            relation(read([F, P, U], R), 0, 0)

    def test_joint_bindings_are_stronger_than_per_fact_keys(self):
        # Each statement may refer to either site. Since the exact totals
        # differ, every surviving assignment puts them at different sites.
        result = read([ANY, ANY.replace("3", "4")], R)
        self.assertEqual(result["certificate"]["surviving_indices"], [[0, 1], [0, 1]])
        self.assertEqual(relation(result, 0, 1), "distinct")
        # A third report can force the two matching assertions to one site.
        elsewhere = F.replace("North", "South").replace("3", "4")
        result = read([ANY, ANY, elsewhere, V], R)
        self.assertEqual(relation(result, 0, 1), "same")
        self.assertEqual(relation(read([F, U], R, "global"), 0, 1), "defer")

    def test_unavailable_source_and_unrecognized_places(self):
        for lines in (
            None,
            "",
            [None],
            {F: True},
            {F},
            [F, U.replace("North", "East")],
            [F, U.replace("North", "North or South")],
            [F, U.replace("morning", "morning or afternoon")],
            [F, U + "\n" + R],
            [F, '"' + U],
            [F, U + " "],
        ):
            result = read(lines, R)
            self.assertEqual(result["prediction"], "defer")
            self.assertFalse(replay(lines, R, result))
        self.assertEqual(read([], R)["prediction"], "unknown")

    def test_scope_and_modality(self):
        for line in (V, U):
            self.assertEqual(read([F, line], R)["prediction"], "contradicted")
            self.assertEqual(read([F, line], R, "free")["prediction"], "unknown")
            self.assertEqual(
                read([F, line.replace(" at North", "")], R)["prediction"], "defer"
            )
        for line in (
            V.replace("occurred", "were planned"),
            V.replace("occurred", "were possible"),
            f'"{V}"',
            V.replace("Monday", "Friday"),
            V.replace("North", "South"),
            V.replace("maps", "books"),
            V.replace("June", "Milo"),
            V.replace("shipments", "loans"),
            V.replace("morning", "afternoon"),
        ):
            self.assertEqual(read([F, line], R)["prediction"], "unknown")
        for line in ("If " + V, V + " Maybe.", V.replace("two", "three")):
            self.assertEqual(read([F, line], R)["prediction"], "defer")
        self.assertEqual(read([F, V], ANY)["prediction"], "defer")

    def test_time_and_site_product_and_exhaustion(self):
        ambiguous = ANY.replace("morning", "morning or afternoon")
        for limit in range(4):
            result = read([ambiguous, V], R, budget=limit)
            self.assertEqual(result["prediction"], "defer")
            self.assertEqual(result["required"], 4)
            self.assertIsNone(result["certificate"])
        self.assertEqual(
            read([ambiguous, V], R, budget=4)["bindings"],
            {"contradicted": 1, "unknown": 3},
        )
        for kwargs in ({"policy": "given"}, {"budget": True}, {"budget": -1}):
            with self.assertRaises(ValueError):
                read([F], R, **kwargs)

    def test_audit_replay_uses_whole_source(self):
        lines = [P, U, ANY, f'"{R}"']
        arguments = {"proposals": [FRAME, FRAME]}
        out = json.loads(json.dumps(read(lines, R, **arguments)))
        self.assertTrue(replay(lines, R, out, **arguments))
        self.assertFalse(replay(lines, R, out))
        self.assertFalse(replay([P, V, ANY, f'"{R}"'], R, out, **arguments))
        for span, line in zip(out["spans"], lines):
            self.assertEqual("\n".join(lines)[slice(*span["range"])], line)
        out["certificate"]["trials"][0]["key_indices"][1] = 1
        self.assertFalse(replay(lines, R, out, **arguments))

    def test_against_independent_finite_worlds(self):
        # Each variable is zero, three, or a different positive representative.
        # At each site index the forward total first, then the reverse total.
        worlds = list(itertools.product((0, 1, 3), repeat=4))
        atoms = {}
        queries = {}
        for site, rev, n, neg in itertools.product(
            ("North", "South", None), (0, 1), (0, 3), (False, True)
        ):
            s = (R if rev else F).replace("3", str(n))
            if neg:
                s = s.replace("sent", "did not send")
            if site is None:
                s = s.replace(" at North", "")
                offsets = (0, 2)
            else:
                s = s.replace("North", site)
                offsets = (0,) if site == "North" else (2,)
            atoms[s] = {
                w for w in worlds if any((w[i + rev] == n) != neg for i in offsets)
            }
            if site is not None:
                queries[s] = atoms[s]
        tested = 0
        for north, south in itertools.product((False, True), repeat=2):
            allowed = {
                w
                for w in worlds
                if not (north and w[0] and w[1] or south and w[2] and w[3])
            }
            cues = ([U] if north else []) + (
                [V.replace("North", "South")] if south else []
            )
            for size in range(3):
                for lines in itertools.combinations_with_replacement(atoms, size):
                    valid = allowed.intersection(*(atoms[line] for line in lines))
                    for query, true in queries.items():
                        if not valid:
                            expected = "inconsistent"
                        elif valid <= true:
                            expected = "supported"
                        elif valid.isdisjoint(true):
                            expected = "contradicted"
                        else:
                            expected = "unknown"
                        self.assertEqual(
                            read([*cues, *lines], query)["prediction"], expected
                        )
                        tested += 1
        self.assertEqual(tested, 20800)


if __name__ == "__main__":
    unittest.main()
