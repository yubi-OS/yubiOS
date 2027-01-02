"""Recalculate the actual XLSX and exercise rejection of bad inputs in memory."""

import unittest
from io import BytesIO
from zipfile import ZipFile

from powers_workbook import BOOK, audit, sheet


class RatiosWorkbook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit()

    def test_inventory_and_arithmetic(self):
        r = self.report
        self.assertEqual(
            r["sha256"],
            "1b9ab85ffff60a9a80b21f418baff065abf2a29a346902102ab6164dd7e9fceb",
        )
        self.assertEqual(
            (len(r["sheets"]), r["rows"], r["formulas"], r["derived_formulas"]),
            (7, 70, 303, 210),
        )
        self.assertLessEqual(
            max(s["max_cache_relative_error"] for s in r["sheets"].values()), 3.2e-15
        )

    def test_scale_paths(self):
        r = self.report
        self.assertEqual((r["B_doublings"], r["adjacent_steps"]), (49, 63))
        self.assertEqual(
            [s["B_doublings"] for s in r["sheets"].values()], [6, 10, 6, 6, 10, 6, 5]
        )
        self.assertEqual(r["sheets"]["Set 1"]["other_B_ratios"]["B9:B10"], "13/6")
        self.assertEqual(r["sheets"]["Set 7"]["other_B_ratios"], {})
        grid = r["nominal_grid"]
        self.assertEqual(grid["column_steps"], ["2", "2"])
        self.assertEqual((grid["ratio_of_ratios"], grid["determinant"]), ("1", "0"))

    def test_decimal_is_preserved(self):
        r = self.report
        self.assertEqual((r["paired_exact"], r["paired_rows"]), (31, 32))
        (item,) = r["nominal_exceptions"]
        self.assertEqual(
            (item["sheet"], item["row"], item["B"], item["B_over_k"]),
            ("Set 3", 9, "64", "16/3"),
        )
        self.assertEqual(item["B_minus_kA"], "1/25000000000000")

    def test_lift_loses_common_sign(self):
        r = self.report["synthetic_lift"]
        self.assertEqual((r["checks"], r["common_turns"]), (70 * 64, 70 * 8))
        self.assertEqual(r["distinct_DEF_phases_per_row"], 32)

    def test_reject_stale_cache_or_wrong_formula(self):
        part = "xl/worksheets/sheet1.xml"
        with ZipFile(BOOK) as original:
            body = original.read(part)
        for before, after, msg in [
            (b"A2*B2", b"A2*B3", "unexpected formula"),
            (b"0.0078125", b"0.1", "stale result"),
        ]:
            with self.subTest(msg=msg):
                tmp = BytesIO()
                with ZipFile(tmp, "w") as fixture:
                    fixture.writestr(part, body.replace(before, after, 1))
                with (
                    ZipFile(tmp) as changed,
                    self.assertRaisesRegex(ValueError, "Set 1!D2 " + msg),
                ):
                    sheet(changed, "Set 1", part)
