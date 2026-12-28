"""Read-only arithmetic audit of the PR 342 ratios workbook.

Run from the repository root with python tools/rbf-field/powers_workbook.py OUTPUT.json.
Only the workbook's positive numeric inputs and three row formulas are accepted.
No Excel evaluation, generated formulas, or workbook writes.
"""

import hashlib
import itertools
import json
import math
import re
import sys
from fractions import Fraction as Q
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

BOOK = Path(__file__).resolve().parents[2] / "papers/ratios-of-ratios.xlsx"
TOL = Q(1, 10**13)
FORMULAS = {"D": "A{0}*B{0}", "E": "A{0}/B{0}", "F": "B{0}/A{0}"}


def sheet(z, name, part):
    """Parse numeric constants as written. Compare all caches to exact fractions."""
    values = []
    worst = Q(0)
    formulas = 0
    for row in ET.fromstring(z.read(part)).iterfind(".//{*}row"):
        n = int(row.get("r"))
        cells = {
            c.get("r"): c
            for c in row
            if c.find("{*}f") is not None or c.findtext("{*}v")
        }
        if not cells:
            continue  # Set 4 and 7 have trailing, formatted empty cells.
        if n != 2 + len(values) or cells.keys() != {f"{k}{n}" for k in "ABDEF"}:
            raise ValueError(f"{name} row {n} shape")
        numbers = {}
        for key in "ABDEF":
            addr = key + str(n)
            c = cells[addr]
            formula = c.findtext("{*}f")
            cache = c.findtext("{*}v")
            if c.get("t", "n") != "n" or not cache:
                raise ValueError(f"{name}!{addr} missing numeric value")
            if key in "AB":
                token = cache if formula is None else formula
                if not re.fullmatch(r"\d+(?:\.\d+|/\d+)?", token):
                    raise ValueError(f"{name}!{addr} unexpected input")
                number = Q(token)
            else:
                if formula != FORMULAS[key].format(n):
                    raise ValueError(f"{name}!{addr} unexpected formula")
                a, b = numbers["A"], numbers["B"]
                number = {"D": a * b, "E": a / b, "F": b / a}[key]
            if number <= 0:
                raise ValueError(f"{name}!{addr} nonpositive")
            if formula is not None:
                formulas += 1
                error = abs(Q(cache) / number - 1)
                if error > TOL:
                    raise ValueError(f"{name}!{addr} stale result")
                worst = max(worst, error)
            numbers[key] = number
        values.append(numbers)
    if not values:
        raise ValueError(f"{name} has no data")
    return values, formulas, worst


def phase_lift(rows):
    """Synthetic eighth turns of A and B. The workbook itself contains no phase."""
    omega = (1 + 1j) / math.sqrt(2)
    turns = [omega**j for j in range(8)]
    phases = set()
    checked = common = 0
    for j, k in itertools.product(range(8), repeat=2):
        signature = ((j + k) % 8, (j - k) % 8, (k - j) % 8)
        phases.add(signature)
        product, ratio, reverse = (turns[t] for t in signature)
        for row in rows:
            a, b, d, e, f = (float(row[key]) for key in "ABDEF")
            x, y = a * turns[j], b * turns[k]
            actual = (x * y / d, (x / y) / e, (y / x) / f, x.conjugate() * y / d)
            expected = (product, ratio, reverse, reverse)
            if max(abs(u - v) for u, v in zip(actual, expected, strict=True)) > float(
                TOL
            ):
                raise ArithmeticError("complex lift")
            checked += 1
            common += j == k
    return {
        "phase_pairs_per_row": 64,
        "distinct_DEF_phases_per_row": len(phases),
        "checks": checked,
        "common_turns": common,
        "normalized_tolerance": float(TOL),
    }


def sheets_from(path):
    with ZipFile(path) as z:
        rels = {
            r.get("Id"): r.get("Target").lstrip("/")
            for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        }
        sheets = {}
        for node in ET.fromstring(z.read("xl/workbook.xml")).iterfind(".//{*}sheet"):
            name = node.get("name")
            ref = node.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
            sheets[name] = sheet(z, name, rels[ref])
    if list(sheets) != [f"Set {j}" for j in range(1, 8)]:
        raise ValueError("unexpected worksheet inventory")
    return sheets


def audit(path=BOOK):
    sheets = sheets_from(path)
    result = {}
    exceptions = []
    data = {}
    for j, (name, (rows, formulas, worst)) in enumerate(sheets.items(), 1):
        data[j] = rows
        fixed = 4 <= j <= 6
        constant = "A" if fixed else "F"
        k = rows[0][constant]
        jumps = {}
        for n, row in enumerate(rows, 2):
            a, b, d, e, f = (row[key] for key in "ABDEF")
            if d * e != a * a or d * f != b * b or e * f != 1:
                raise ValueError(f"{name} row {n} identity")
            if row[constant] != k:
                if abs(row[constant] / k - 1) > TOL:
                    raise ValueError(f"{name} row {n} breaks {constant}")
                exceptions.append(
                    {
                        "sheet": name,
                        "row": n,
                        "A": str(a),
                        "B": str(b),
                        "B_over_k": str(b / k),
                        "B_minus_kA": str(b - k * a),
                    }
                )
        for n, (prev, row) in enumerate(itertools.pairwise(rows), 3):
            growth = row["B"] / prev["B"]
            if growth != 2:
                jumps[f"B{n - 1}:B{n}"] = str(growth)
            expected = growth if fixed else growth**2
            if abs((row["D"] / prev["D"]) / expected - 1) > TOL:
                raise ValueError(f"{name}!D{n} scaling")
        result[name] = {
            "rows": len(rows),
            "formulas": formulas,
            "max_cache_relative_error": float(worst),
            "constant_column": constant,
            "nominal": str(k),
            "B_doublings": len(rows) - 1 - len(jumps),
            "other_B_ratios": jumps,
        }
    paired = 0
    exact = 0
    for j in range(1, 4):
        for line, fixed in zip(data[j], data[j + 3], strict=True):
            if line["B"] != fixed["B"] or abs(line["A"] / fixed["F"] - 1) > TOL:
                raise ValueError(f"mismatch between Sets {j} and {j + 3}")
            paired += 1
            exact += line["A"] == fixed["F"]
    # Arrange the observed base ratios by scale. This layout is an analysis choice.
    w, x, y, z = (data[j][0]["F"] for j in (7, 1, 3, 2))
    count = sum(len(v) for v in data.values())
    return {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "sheets": result,
        "rows": count,
        "formulas": sum(s["formulas"] for s in result.values()),
        "derived_formulas": 3 * count,
        "cache_relative_tolerance": float(TOL),
        "adjacent_steps": count - len(sheets),
        "B_doublings": sum(s["B_doublings"] for s in result.values()),
        "synthetic_lift": phase_lift(
            list(itertools.chain.from_iterable(data.values()))
        ),
        "nominal_exceptions": exceptions,
        "paired_rows": paired,
        "paired_exact": exact,
        "nominal_grid": {
            "sets": [[7, 1], [3, 2]],
            "F": [[str(w), str(x)], [str(y), str(z)]],
            "determinant": str(w * z - x * y),
            "column_steps": [str(x / w), str(z / y)],
            "ratio_of_ratios": str((z / y) / (x / w)),
        },
    }


if __name__ == "__main__":
    target = Path(sys.argv[1])
    if target.suffix != ".json" or target.resolve() == BOOK.resolve():
        raise ValueError("specify a JSON output file")
    target.write_text(json.dumps(audit(), sort_keys=True, indent=2) + "\n")
