"""Compare a fresh offline replay with the committed Q15 measurements."""
import argparse
import json
import re
from itertools import zip_longest
from math import isclose
from pathlib import Path
from urllib.parse import unquote

DATA=Path(__file__).resolve().parents[2]/"papers/data/rbf-field/reciprocal"


def compare(a,b,location):
    if isinstance(b,dict):
        if not isinstance(a,dict) or a.keys()!=b.keys():
            raise ValueError(f"{location}: fields differ")
        for k in b:
            compare(a[k],b[k],f"{location}.{k}")
    elif isinstance(b,list):
        if not isinstance(a,list) or len(a)!=len(b):
            raise ValueError(f"{location}: lengths differ")
        for i,(x,y) in enumerate(zip(a,b,strict=True)):
            compare(x,y,f"{location}[{i}]")
    elif isinstance(b,float):
        if not isclose(a,b,rel_tol=1e-7,abs_tol=1e-9):
            raise ValueError(f"{location}: {a!r} differs from {b!r}")
    elif a!=b or type(a)!=type(b):
        raise ValueError(f"{location}: {a!r} differs from {b!r}")


# Numbered questions are ATX headings. Later sections use two hashes, a
# middle dot, and a Q prefix. MATH's bare numbers are entropy subsections.
QUESTION = r"[1-9][0-9]*[a-z]?"
LINK = re.compile(r"\]\(([^)\n]+)\)")
REQUIRED = {str(i) for i in range(1, 67)} | {
    "36b", "51b", "62b", "64b", "65b", "65c", "65d", "65e", "66b", "66c", "66d",
    "67a", "67b", "67c", "67d", "67e",
}


def questions(doc):
    prefix = "Q" if doc.name == "MATH.md" else "Q?"
    heading = re.compile(rf"^#{{2,3}} +{prefix}({QUESTION})(?:\.| +·) +")
    found = []
    previous = ""
    for line in doc.read_text(encoding="utf-8").splitlines():
        match = heading.match(line)
        if match:
            key = match[1]
            # Q49 has a second heading for its separately anchored original plan.
            if previous != f'<a id="q{key}-plan"></a>':
                found.append(key)
        if line.strip():
            previous = line.strip()
    return found


def check_question_index(root=DATA.parent):
    root = root.resolve()
    audit = (root / "QUESTION-AUDIT.md").read_text(encoding="utf-8")
    indexed = []
    for row in audit.splitlines():
        match = re.match(rf"^\| +({QUESTION})\. ", row)
        if not match:
            continue
        cells = row.strip("|").split("|")
        if len(cells) != 4 or any(not c.strip() for c in cells) or not LINK.search(cells[3]):
            raise ValueError(f"Q{match[1]} needs four columns and linked evidence")
        indexed.append(match[1])

    missing = REQUIRED.difference(indexed)
    if missing:
        raise ValueError(f"Missing questions in QUESTION-AUDIT.md: {sorted(missing)}")

    def order(key):
        return int(re.match(r"\d+", key)[0]), key

    if indexed != sorted(set(indexed), key=order):
        raise ValueError("Duplicate or out-of-order question in QUESTION-AUDIT.md")
    for doc in ("DATAFLOW.md", "MATH.md"):
        found = questions(root / doc)
        for n, (key, entry) in enumerate(zip_longest(found, indexed), 1):
            if key != entry:
                raise ValueError(
                    f"{doc} differs from QUESTION-AUDIT.md at entry {n}: {key} versus {entry}"
                )

    # Evidence links are local and may reach the repository's tools directory.
    # The documents give their cross-referenced sections explicit stable IDs.
    links = LINK.findall(audit)
    if len(links) != audit.count("]("):
        raise ValueError("Malformed question evidence link")
    anchors = {}
    for target in links:
        path, sep, fragment = target.partition("#")
        file = (root / unquote(path or "QUESTION-AUDIT.md")).resolve()
        if not file.is_relative_to(root.parents[2]) or not file.is_file():
            raise ValueError(f"Missing question evidence: {target}")
        if sep:
            if file not in anchors:
                anchors[file] = re.findall(r"""<a\s+(?:id|name)=["']([^"']+)["']""",
                                           file.read_text(encoding="utf-8"))
            if not fragment or anchors[file].count(unquote(fragment)) != 1:
                raise ValueError(f"Missing or ambiguous question evidence anchor: {target}")
    print(f"Question index verified: {len(indexed)} entries, {len(links)} evidence links")


def check(folder, signed=False):
    check_question_index()
    for name in ["generations.json","measurements.json","paired-assignment.json","geometry.json","curve-terms.jsonl","placement.json","oracle/inputs.json","oracle/verdicts.json"]:
        def read(p):
            if name.endswith(".jsonl"):
                return [json.loads(line) for line in p.read_text().splitlines()]
            return json.loads(p.read_bytes())
        compare(read(folder/name),read(DATA/name),name)
    if signed:
        for name in ("scores.json", "historical-scores.json"):
            compare(json.loads((folder / "signed" / name).read_bytes()),
                    json.loads((DATA / "signed" / name).read_bytes()), name)
        print("Reproduced Q16 signed RBF readings and exact swap-null counts for both acquisitions.")
    print("Reproduced the 70 numeric controls, 14 generated texts, both return paths, 254 curve projections, spectral null, normalized placement and eight local oracle measurements.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path, nargs="?")
    p.add_argument("--index-only", action="store_true", help="Check the current question and evidence index without the frozen replay")
    p.add_argument("--signed", action="store_true")
    args = p.parse_args()
    if args.index_only:
        if args.results or args.signed:
            p.error("--index-only cannot be combined with replay arguments")
        check_question_index()
    elif args.results is None:
        p.error("provide the replay results folder or --index-only")
    else:
        check(args.results, signed=args.signed)
