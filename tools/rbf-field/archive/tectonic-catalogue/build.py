"""Offline fallback for all native equations in MATH.md and DATAFLOW.md.

Run build.py FULL_GITHUB_COMMIT NEW_OUTPUT_DIRECTORY from a checkout
containing that revision of both documents. See the adjacent README.
"""

import hashlib
import itertools
import json
import os
import re
import subprocess
import sys
import textwrap
from collections import Counter
from pathlib import Path

import pymupdf as fitz
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools/rbf-field"))
from q56_math_check import CODE, PAGES, SOURCE, check

if not __debug__ or len(sys.argv) != 3 or not re.fullmatch("[0-9a-f]{40}", sys.argv[1]):
    raise SystemExit(
        "Usage: python -B build.py FULL_GITHUB_COMMIT NEW_OUTPUT_DIRECTORY"
    )
REV = sys.argv[1]
WORK = Path(sys.argv[2]).resolve()
WORK.mkdir(parents=True, exist_ok=False)
FONTS = Path(os.environ.get("SSM_FONTS", "/usr/share/fonts/truetype")).resolve()
EXTRA = os.environ.get("SSM_TEX_FONTS")
if EXTRA:
    for path in Path(EXTRA).resolve().iterdir():
        if path.suffix in {".otf", ".pfb", ".tfm", ".map"} and path.is_file():
            (WORK / path.name).symlink_to(path.resolve(strict=True))
os.chdir(WORK)
os.environ["TMPDIR"] = str(WORK)
OUT = Path("SSM-Tectonic-recheck.pdf")
BASE = "https://github.com/yubi-OS/yubiOS"
URL = f"{BASE}/blob/{REV}/papers/data/rbf-field"
FILES = [p.name for p in PAGES]
NAVY = "#142E44"
INK = "#203B50"
TEAL = "#006C68"
MUTED = "#475E71"
LIGHT = "#DCE5E9"
PALE = "#E8F2F2"
W, H = 612, 792
for name, fn in [
    ("plex", "artifacts/ibm-plex-sans/IBMPlexSans_400Regular.ttf"),
    ("bold", "artifacts/ibm-plex-sans/IBMPlexSans_700Bold.ttf"),
    ("mono", "dejavu/DejaVuSansMono.ttf"),
]:
    pm.registerFont(TTFont(name, str(FONTS / fn)))
tectonic = subprocess.check_output(["tectonic", "--version"], text=True).strip()
mathjax = subprocess.check_output(
    ["node", "-p", 'require("mathjax-full/package.json").version'], text=True
).strip()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def title(raw):
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw).strip()
    return cleaned.replace("**", "").replace(chr(96), "")


def source_url(name, line):
    return f"{URL}/{name}?plain=1#L{line}"


def extract():
    records, sources = [], {}
    for path in PAGES:
        checksum = digest(path)
        source = path.read_text(encoding="utf-8")
        check(source, path.name)
        # Preserve original line positions when omitting shell examples.
        cleaned = CODE.sub(
            lambda m: m[0] if m[1] == "math" else "\n" * m[0].count("\n"), source
        )
        headings = []
        current = section = ""
        nexus_start = None
        for line, s in enumerate(cleaned.splitlines(), 1):
            if s.startswith("## "):
                current = section = title(s[3:])
            if s.startswith("### "):
                sub = title(s[4:])
                if "nexus" in sub.lower() or (
                    current == "Rating geometry" and sub.startswith("Q")
                ):
                    section = sub
                elif path.name == "DATAFLOW.md":
                    # Q9–Q45 follow the Q7/Q8 protocol without a new H2.
                    if re.match(r"^\d+[a-z]?\. ", sub):
                        section = "Q" + sub
                    elif sub.startswith("Results for question "):
                        section = sub
            if (
                re.match(r"^#{2,3} ", s)
                and "nexus" in s.lower()
                and nexus_start is None
            ):
                nexus_start = line
            headings.append(section)
        rows = []
        for n, m in enumerate(SOURCE.finditer(cleaned), 1):
            line = 1 + cleaned.count("\n", 0, m.start())
            rows.append(
                {
                    "file": path.name,
                    "n": n,
                    "line": line,
                    "mode": "display" if m[1] else "inline",
                    "title": headings[line - 1] or path.name,
                    "tex": m[1] or m[2],
                }
            )
        assert rows
        sources[path.name] = dict(
            sha256=checksum,
            total=len(rows),
            nexus_line=nexus_start,
            nexus_equations=sum("nexus" in row["title"].lower() for row in rows),
            **Counter(a["mode"] for a in rows),
        )
        records.extend(rows)
    return records, sources


rows, files = extract()
N = len(rows)
has_nexus = any(d["nexus_line"] is not None for d in files.values())
has_q59 = any(r["title"].startswith("Q59 ") for r in rows)
has_q60 = any(r["title"].startswith("Q60 ") for r in rows)
has_q64 = any(r["title"].startswith("Q64 ") for r in rows)
has_q64b = any(r["title"].startswith("Q64b ") for r in rows)
recent_sections = [
    ("Q65", "Signed fields and evidence requirements"),
    ("Q65b", "Sender preservation and conditional verb selection"),
    ("Q65c", "Selective correction and commitment"),
    ("Q65d", "Sender changes and corroborated claims"),
    ("Q65e", "Grammatical roles and signed corroboration"),
    ("Q66", "Time, unfamiliar predicates and correspondence"),
    ("Q66b", "Binding quantities and dates to events"),
    ("Q66c", "Event-specific generation and shared predicates"),
    ("Q66d", "Candidate support and verified delivery"),
]
recent_sections = [
    (tag, label)
    for tag, label in recent_sections
    if any(r["file"] == "MATH.md" and r["title"].startswith(tag + " ") for r in rows)
]
has_g5 = any(r["title"].startswith("G5 ") for r in rows)
has_companions = any(r["title"].startswith("G1–G4 ") for r in rows)
has_q63 = any(r["title"].startswith("Q63 ") for r in rows)
has_q62 = any(r["title"].startswith("Q62 ") for r in rows)
has_q61 = any(r["title"].startswith("Q61 ") for r in rows)
coverage = "Q1–Q60" if has_q60 else "Q1–Q59" if has_q59 else "Q1–Q58"
if has_q61:
    coverage = "Q1–Q61"
if has_q62:
    coverage = "Q1–Q62"
if has_q63:
    coverage = "Q1–Q63"
if has_q64:
    coverage = "Q1–Q64"
if has_q64b:
    coverage = "Q1–Q64b"
if recent_sections:
    coverage = "Q1–" + recent_sections[-1][0]
if has_companions:
    coverage += " + G1–G5" if has_g5 else " + G1–G4"
if has_nexus:
    coverage += "  ·  Nexus validation"
has_powers = any(r["title"].startswith("Powers and ratios") for r in rows)
if has_powers:
    coverage += "  ·  Powers and ratios"
has_projection = any(r["title"].startswith("Projected readers") for r in rows)
if has_projection:
    coverage += "  ·  Projected readers"
Path("inventory.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
with Path("Expressions.tex").open("w") as out:
    out.write(r"""\documentclass[12pt]{article}
\usepackage{amsmath,amssymb}
\newbox\formula
\pagestyle{empty}
\begin{document}
""")
    for i, row in enumerate(rows, 1):
        out.write(f"% {row['file']}  Line {row['line']}  {row['mode']}  {row['n']}\n")
        display = r"\displaystyle " if row["mode"] == "display" else ""
        out.write(r"\setbox\formula=\hbox{$" + display + row["tex"] + "$}\n")
        out.write(
            r"\typeout{CHECK "
            + str(i)
            + r" \the\wd\formula,\the\ht\formula,\the\dp\formula}"
            + "\n"
        )
        out.write(
            r"\shipout\vbox{\offinterlineskip\box\formula}\stepcounter{page}" + "\n"
        )
    out.write("\\end{document}\n")
with Path("Expressions.out").open("w") as logfile:
    result = subprocess.run(
        ["tectonic", "-C", "--untrusted", "--keep-logs", "-r", "0", "Expressions.tex"],
        stdout=logfile,
        stderr=subprocess.STDOUT,
        check=False,
    )
if result.returncode:
    raise RuntimeError(Path("Expressions.out").read_text()[-1024:])
log = Path("Expressions.log").read_text() + "\n" + Path("Expressions.out").read_text()
errors = [
    msg
    for msg in log.splitlines()
    if re.search(r"warning|missing character|^!|overfull|underfull", msg, re.IGNORECASE)
]
assert not errors, errors
metrics = re.findall(
    r"^CHECK (\d+) ([\d.]+)pt,([\d.]+)pt,([-\d.]+)pt", log, re.MULTILINE
)
assert len(metrics) == N and all(
    int(i) == j and float(w) > 0 and float(h) + float(d) > 0
    for j, (i, w, h, d) in enumerate(metrics, 1)
)
src = fitz.open("Expressions.pdf")
assert len(src) == N
boxes = []


def visible(page, box):
    raster = page.get_pixmap(
        matrix=fitz.Matrix(1.5, 1.5), clip=box, colorspace=fitz.csGRAY
    )
    assert min(raster.samples) < 152, (page.number, box)


for page in src:
    bounds = fitz.Rect()
    for _, region, *_rest in page.get_bboxlog():
        bounds |= fitz.Rect(region)
    box = bounds + (-2, -2, 2, 2)
    assert box in page.rect and box.width < 511, (page.number, box)
    visible(page, box)
    boxes.append(box)

# Lay out labels and assign pages before writing the table of contents.
pages, positions = [], {}
y, prev, name = 999, "", ""
scales = [min(1.0, 391 / b.width) for b in boxes]
for i, r in enumerate(rows):
    h = max(23, scales[i] * boxes[i].height + 7)
    header = 23 if prev != r["title"] else 0
    if r["file"] != name or y + h + header > 739:
        pages.append([])
        y, header, name = 106, 23, r["file"]
    pages[-1].append((i, y, header, h))
    positions[i] = len(pages) + 1
    y += h + header
    prev = r["title"]
c = canvas.Canvas("base.pdf", pagesize=(W, H), invariant=1)
links, placements = [], []


def text(x, y, s, size=10, font="plex", color=INK, right=False, width=540):
    size = min(size, size * width / max(1, pm.stringWidth(s, font, size)))
    extent = pm.stringWidth(s, font, size)
    if right:
        x -= extent
    assert size >= 7 and 30 <= x and x + extent <= W - 29, (s, size, x, extent)
    c.setFillColor(HexColor(color))
    c.setFont(font, size)
    c.drawString(x, H - y, s)


def line(y, col=LIGHT, w=0.55):
    c.setStrokeColor(HexColor(col))
    c.setLineWidth(w)
    c.line(36, H - y, 576, H - y)


def rect(x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x, H - y - h, w, h, stroke=0, fill=1)


def top(detail):
    rect(36, 29, 6, 12, TEAL)
    text(50, 39, "SSM    /    EQUATION CATALOGUE", 9, "bold", TEAL)
    text(576, 39, detail, 8.5, "mono", MUTED, True)
    line(51, NAVY, 0.9)


def foot(number):
    line(749)
    text(
        36,
        766,
        f"yubi-OS/yubiOS     /     PR 342     /     {REV[:8]}",
        8.8,
        "mono",
        MUTED,
    )
    text(576, 766, f"{number:02d}   /   {len(pages) + 1:02d}", 8.8, "mono", MUTED, True)
    links.append((number, (35, 751, 296, 774), f"{BASE}/tree/{REV}"))


def place(number, i, x, cy, scale):
    b = boxes[i]
    w, h = b.width * scale, b.height * scale
    target = fitz.Rect(x, cy - h / 2, x + w, cy + h / 2)
    assert target in fitz.Rect(35, 54, 577, 747)
    placements.append((number, i, target))


def first(name):
    return next(i for i, r in enumerate(rows) if r["file"] == name)


top(tectonic.upper() + f"    /    MATHJAX {mathjax}")
text(36, 90, "Small Semantic Model", 26, "bold", NAVY)
text(36, 116, coverage, 15, "bold", TEAL)
text(
    36,
    139,
    f"All {N:,} expressions passed the Markdown, MathJax and Tectonic checks.",
    11.6,
)
rect(36, 157, 540, 23, PALE)
for x, s in [
    (46, "SOURCE"),
    (281, "INLINE"),
    (367, "DISPLAY"),
    (482, "COMPILED"),
    (565, "PAGE"),
]:
    text(x, 172, s, 8.6, "bold", TEAL, x != 46)
for j, name in enumerate(FILES):
    totals = files[name]
    start = positions[first(name)]
    totals["page"] = start
    y = 200 + 28 * j
    text(46, y, name, 11, "bold", NAVY)
    for x, num in [
        (281, totals["inline"]),
        (367, totals["display"]),
        (482, totals["total"]),
        (565, start),
    ]:
        text(x, y, f"{num:,}", 10.5, "mono", TEAL if x == 565 else NAVY, True)
    line(y + 9)
    links.append((1, (36, y - 17, 576, y + 8), start))
text(36, 268, "Selected sections", 15, "bold", NAVY)
jump = [
    ("Q43", "Precision and the reference field"),
    ("Q44", "Transport across the decoder"),
    ("Q49", "Projective axes and orientation"),
    ("Q56", "Selection from a fixed candidate list"),
    ("Q57", "Selective gain and conditional exclusion"),
    ("Q58", "Ambiguous event identity"),
    ("Q58 validation", "Joint assignments and feasible groupings"),
]
if has_nexus:
    jump.append(("Nexus", "Independent validation"))
if has_powers:
    jump.append(("Powers", "Scale, phase and directional evidence"))
if has_projection:
    jump.append(("Projected", "Local axes and relative clauses"))
if has_q59:
    jump.append(("Q59", "Joint evidence and signed grammar"))
if has_q60:
    jump.append(("Q60", "Selection, scope and evidence discovery"))
if has_q61:
    jump.append(("Q61", "Event boundaries and assertion scope"))
if has_q62:
    jump.append(("Q62", "Competing predicates and event identity"))
if has_q63:
    jump.append(("Q63", "Predicate coverage and grammatical order"))
if has_companions:
    jump.append(("G1–G4", "Exclusion, phase and constrained growth"))
if has_g5:
    jump.append(("G5", "Signed reference directions and displacement"))
if has_q64:
    jump.append(("Q64", "Integrated inference on unfamiliar prose"))
if has_q64b:
    jump.append(("Q64b", "Predicate-local binding"))
jump.extend(recent_sections)
y = 290
stride = min(24, 336 // len(jump))
for tag, label in jump:
    i = next(
        (
            i
            for i, r in enumerate(rows)
            if r["file"] == "MATH.md"
            and (
                r["title"].startswith(tag)
                if tag != "Nexus"
                else "nexus" in r["title"].lower()
            )
        ),
        None,
    )
    if i is None:
        continue
    if tag == jump[-1][0]:
        rect(36, y + 3 - stride, 540, stride, PALE)
    text(46, y, tag, 10.1, "bold", TEAL)
    text(158, y, label, 10.5, "plex", NAVY)
    text(565, y, f"p. {positions[i]}", 9, "mono", TEAL, True)
    line(y + 3)
    links.append((1, (36, y + 3 - stride, 576, y + 3), positions[i]))
    y += stride
for i, s in enumerate(
    [
        "Select a section or bookmark to jump to its equations. Teal line numbers open the source on",
        "GitHub at the revision below. Display links point to the opening mathematics fence.",
        "These checks verify extraction and typesetting. They do not assess the mathematical claims.",
    ]
):
    text(36, 636 + 15 * i, s, 10.6)
text(36, 689, "Source documents", 10, "bold", NAVY)
for j, name in enumerate(FILES):
    x = 36 + j * 176
    text(x, 711, name, 10, "mono", TEAL)
    links.append((1, (x, 697, x + 92, 718), f"{URL}/{name}"))
    if files[name]["nexus_line"]:
        text(x, 730, "Nexus section", 9.4, "plex", TEAL)
        links.append(
            (1, (x, 718, x + 92, 735), source_url(name, files[name]["nexus_line"]))
        )
foot(1)
c.showPage()
toc = [[1, "SSM · Equation catalogue", 1]]
last = doc = ""
for page_nr, entries in enumerate(pages, 2):
    start, end = rows[entries[0][0]], rows[entries[-1][0]]
    name = start["file"]
    tag = name[0]
    if doc != name:
        toc.append([1, name, page_nr])
        doc, last = name, ""
    top("TECTONIC    /    SOURCE ORDER")
    text(36, 77, name, 17, "bold", NAVY)
    text(576, 76, f"{tag}{start['n']:04} – {tag}{end['n']:04}", 10, "mono", TEAL, True)
    for x, s in [(41, "ID"), (85, "LINE"), (122, "MODE"), (186, "EXPRESSION")]:
        text(x, 97, s, 8, "bold", MUTED)
    for i, y, header, h in entries:
        row = rows[i]
        if header:
            heading = row["title"]
            if heading != last:
                toc.append([2, heading, page_nr])
                last = heading
            rect(36, y, 540, header, PALE)
            # Preserve the full bookmark even for long questions such as Q4.
            if pm.stringWidth(heading, "bold", 7) > 527:
                heading = textwrap.shorten(heading, width=110, placeholder="…")
            text(41, y + 15, heading, 9.6, "bold", TEAL, width=527)
            y += header
        cy = y + h / 2
        text(41, cy + 3, f"{tag}{row['n']:04}", 8.5, "mono", NAVY)
        text(85, cy + 3, str(row["line"]), 8.4, "mono", TEAL)
        text(122, cy + 3, row["mode"], 8.7, "plex", MUTED)
        links.append(
            (page_nr, (79, cy - 9, 118, cy + 9), source_url(name, row["line"]))
        )
        place(page_nr, i, 184, cy, scales[i])
        line(y + h)
    foot(page_nr)
    c.showPage()
c.save()
dst = fitz.open("base.pdf")
assert [i for pn, i, t in placements] == list(range(N))
for pn, grp in itertools.groupby(placements, key=lambda a: a[0]):
    page = dst[pn - 1]
    for _, i, t in grp:
        page.show_pdf_page(t, src, i, clip=boxes[i])
dst.set_toc(toc)
dst.set_metadata(
    {
        "title": f"SSM · Equation catalogue · {coverage}",
        "author": "SSM research",
        "subject": f"Tectonic typesetting of all {N:,} expressions in MATH.md and DATAFLOW.md. PR 342 at {REV}.",
    }
)
for pn, grp in itertools.groupby(sorted(links, key=lambda a: a[0]), key=lambda a: a[0]):
    page = dst[pn - 1]
    for _, region, where in grp:
        link = {"from": fitz.Rect(*region)}
        if isinstance(where, int):
            link.update(kind=fitz.LINK_GOTO, page=where - 1, to=fitz.Point(0, 0))
        else:
            link.update(kind=fitz.LINK_URI, uri=where)
        page.insert_link(link)
dst.save("verified.pdf", garbage=4, deflate=True, use_objstms=1)
dst.close()
doc = fitz.open("verified.pdf")
assert len(doc) == len(pages) + 1 and doc.get_toc() == toc
actual = [link for page in doc for link in page.get_links()]
assert len(actual) == len(links)
assert all(
    link.get("uri", "").startswith(BASE) or 0 <= link.get("page", -1) < len(doc)
    for link in actual
)
eq_links = [
    link["uri"]
    for link in actual
    if "?plain=1#L" in link.get("uri", "") and link["from"].x0 == 79
]
assert eq_links == [source_url(r["file"], r["line"]) for r in rows]
for pn, grp in itertools.groupby(placements, key=lambda a: a[0]):
    page = doc[pn - 1]
    for _, i, t in grp:
        visible(page, t)
preview = {1, 2, len(doc), positions[first("DATAFLOW.md") - 1]}
preview.update(
    positions[i]
    for i, r in enumerate(rows)
    if "nexus" in r["title"].lower()
    or r["title"].startswith(
        (
            "Powers and ratios",
            "Projected readers",
            "Q59 ",
            "Q60 ",
            "Q61 ",
            "Q62 ",
            "Q63 ",
            "G1–G4 ",
            "G5 ",
            "Q64 ",
            "Q64b ",
            "Q65",
            "Q66",
        )
    )
)
for number in preview:
    doc[number - 1].get_pixmap().save(f"page{number}.png")
summary = {
    "revision": REV,
    "documents": files,
    "expressions": N,
    "source_links": len(eq_links),
    "pages": len(doc),
    "bookmarks": len(toc),
    "links": len(links),
    "tectonic": tectonic,
    "mathjax": mathjax,
    "tex_warnings": 0,
    "reduced_for_width": sum(s < 1 for s in scales),
    "minimum_scale": min(scales),
}
doc.close()
assert all(digest(p) == files[p.name]["sha256"] for p in PAGES), (
    "Source changed while building"
)
Path("verified.pdf").replace(OUT)
summary.update(pdf_sha256=digest(OUT), pdf_bytes=OUT.stat().st_size)
Path("summary.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
