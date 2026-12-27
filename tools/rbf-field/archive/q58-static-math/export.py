"""Optional static Q50–Q57 export. The checked-in MATH.md is always read-only.

Run this only on trusted TeX. Pass an empty output directory for a new
export, or check or restore a previously exported edition. No external
packages are needed to verify an export or restore its native chapters.
"""

import argparse
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4] / "papers/data/rbf-field"
BEGIN = '<a id="q50"></a>'
STOP = '<a id="q58"></a>'
END = "<!-- end of Q50–Q57 equations -->"
ANCHOR = re.compile(r'^<a id="([^"]+)"></a>$', re.MULTILINE)
SOURCE = re.compile(r"^```math\n(.+?)\n```$|\$`([^`\n]+)`\$", re.MULTILINE | re.DOTALL)
OUTPUT = re.compile(
    r'<p align="center"><img src="q58/math/[^"]+" alt="[^"]*"></p>|<i>.*?</i>'
)
SYMBOLS = {
    "Delta": "Δ",
    "Omega": "Ω",
    "Phi": "Φ",
    "delta": "δ",
    "ell": "ℓ",
    "epsilon": "ϵ",
    "lambda": "λ",
    "mu": "μ",
    "phi": "ϕ",
    "pi": "π",
    "rho": "ρ",
    "sigma": "σ",
    "tau": "τ",
    "approx": "≈",
    "in": "∈",
    "ge": "≥",
    "geq": "≥",
    "le": "≤",
    "leq": "≤",
    "ne": "≠",
    "lceil": "⌈",
    "rceil": "⌉",
    "ldots": "…",
    "oplus": "⊕",
    "pm": "±",
    "prod": "∏",
    "sum": "∑",
    "times": "×",
    "top": "⊤",
    "max": "max",
    "min": "min",
    "exp": "exp",
    ",": " ",
    "%": "%",
    "{": "&#123;",
    "}": "&#125;",
}


def inline(tex):
    """Small explicit vocabulary. Reject unhandled notation."""
    s = escape(tex, quote=False).replace("-", "−").replace("'", "′").replace("*", "∗")
    s = s.replace(r"\hat b", "b̂").replace(r"\bar x", "x̄").replace(r"\mathcal P", "𝒫")
    s = re.sub(r"\\mathrm\{([a-z]+)\}", r"\1", s)
    s = re.sub(r"\\([a-zA-Z]+|.) *", lambda m: SYMBOLS[m[1]], s)

    def script(m):
        tag = "sub" if m[1] == "_" else "sup"
        return f"<{tag}>{m[2] or m[3]}</{tag}>"

    while "^" in s or "_" in s:
        s, n = re.subn(r"([_^])(?:\{([^{}^_]+)\}|([^{}^_]))", script, s)
        if not n:
            raise ValueError(tex)
    if re.search(r"[\\{}$]", s):
        raise ValueError(tex)
    return f"<i>{s}</i>"


def mark(slug):
    return f"[Equation source](q58/math-source.md#{slug})\n\n"


def parts(text):
    """Pair each historical section with its canonical equations."""
    fields = ANCHOR.split(text[text.index(BEGIN) :])
    return dict(zip(fields[1::2], fields[2::2], strict=True))


def image(name, tex):
    alt = escape(" ".join(tex.split()))
    return f'<p align="center"><img src="q58/math/{name}.svg" alt="{alt}"></p>'


def transform(raw, source, restore=False):
    sources = parts(source)
    chapters = parts(raw)
    if list(sources) != list(chapters):
        raise ValueError("Source and chapter anchors differ")
    images = {}
    result = []
    count = 0
    for slug, chapter in chapters.items():
        source = list(SOURCE.finditer(sources[slug]))
        seen = list(OUTPUT.finditer(chapter))
        if len(source) != len(seen):
            raise ValueError(f"{slug}: found {len(seen)} of {len(source)} expressions")
        if chapter.count(mark(slug)) != 1 or "$" in chapter or "```math" in chapter:
            raise ValueError(
                f"{slug}: missing source link or unexpected math delimiters"
            )
        expressions = []
        number = 0
        for src, out in zip(source, seen, strict=True):
            display = src[1] is not None
            if display != out[0].startswith("<p"):
                raise ValueError(f"{slug}: expression order changed")
            if display:
                number += 1
                name = f"{slug}-{number:02}"
                images[name] = src[1]
                replacement = image(name, src[1])
            else:
                count += 1
                replacement = inline(src[2])
            expressions.append(src[0] if restore else replacement)
        replacements = iter(expressions)
        body = OUTPUT.sub(lambda _, it=replacements: next(it), chapter)
        if restore:
            body = body.replace(mark(slug), "")
        result.extend([f'<a id="{slug}"></a>', body])
    return "".join(result), images, count


PREAMBLE = r"""\documentclass[12pt]{article}
\usepackage{amsmath,amssymb}
\newcommand{\display}[1]{%
\setbox0=\hbox{$\displaystyle #1$}%
\pdfhorigin=6pt\pdfvorigin=6pt%
\pdfpagewidth=\dimexpr\wd0+12pt\relax%
\pdfpageheight=\dimexpr\ht0+\dp0+12pt\relax%
\shipout\box0}
\begin{document}
"""


def svg(page, tex):
    """Keep local glyph paths at 1/1000 em resolution and give them a solid background."""
    raw = page.get_svg_image().split(">\n", 1)[1]

    def outline(m):
        # Keep minus signs as separators even when a coordinate rounds to zero.
        path = re.sub(r"(?:\d*\.)?\d+", lambda n: str(round(1000 * float(n[0]))), m[2])
        return f'<path id="{m[1]}" transform="scale(.001)" d="{path}"/>'

    raw = re.sub(r'<path id="([^"]+)" d="([^"]+)"/>', outline, raw)
    raw = re.sub(r' data-text="[^"]*"', "", raw)
    raw = re.sub(r"font_(\d+)_(\d+)", r"g\1_\2", raw)
    w, h = page.rect.width, page.rect.height
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {w:.3f} {h:.3f}" width="{round(w * 1.5)}" height="{round(h * 1.5)}">\n'
        f'<title>{escape(tex)}</title>\n<rect width="100%" height="100%" fill="white"/>\n'
        + raw
    )


def render(images, directory):
    import pymupdf

    with tempfile.TemporaryDirectory() as path:
        work = Path(path)
        text = (
            PREAMBLE
            + "".join("\\display{" + tex + "}\n" for tex in images.values())
            + "\\end{document}\n"
        )
        (work / "math.tex").write_text(text)
        subprocess.run(
            [
                "pdflatex",
                "-no-shell-escape",
                "-halt-on-error",
                "-interaction=nonstopmode",
                "math.tex",
            ],
            cwd=work,
            check=True,
        )
        with pymupdf.open(work / "math.pdf") as pages:
            directory.mkdir(parents=True, exist_ok=True)
            for page, (name, tex) in zip(pages, images.items(), strict=True):
                (directory / f"{name}.svg").write_text(svg(page, tex))


def check(images, directory):
    if {p.stem for p in directory.glob("*.svg")} != set(images):
        raise ValueError("Image inventory changed")
    for name, tex in images.items():
        doc = ET.parse(directory / f"{name}.svg")
        if doc.findtext("{*}title") != tex or not doc.findall(".//{*}path"):
            raise ValueError(f"{name}: missing glyphs or incorrect source")
        ids = {n.get("id") for n in doc.iter() if n.get("id")}
        for node in doc.iter():
            if node.tag.split("}")[-1] not in {
                "svg",
                "title",
                "rect",
                "defs",
                "path",
                "use",
            }:
                raise ValueError(f"{name}: unexpected element")
            if (
                node.tag.endswith("}use")
                and node.get("{http://www.w3.org/1999/xlink}href", "")[1:] not in ids
            ):
                raise ValueError(f"{name}: unresolved glyph")


def export(text):
    """Generate the separate TeX key and map every expression in source order."""
    prefix, chapter = text.split(BEGIN, 1)
    chapter, _, suffix = chapter.partition(STOP)
    source = [
        (
            "# Equations from Q50–Q57\n\n"
            "[Return to the full derivations](../MATH.md#q50)\n\n"
        )
    ]
    out = [prefix]
    for slug, part in parts(BEGIN + chapter).items():
        title = part.strip().splitlines()[0]
        tag = f'<a id="{slug}"></a>'
        source.append(
            f"{tag}\n\n{title}\n\n[Derivation and results](../MATH.md#{slug})\n\n"
        )
        out.append(tag)
        part = part.replace(title + "\n\n", title + "\n\n" + mark(slug), 1)
        display = 0
        start = 0
        for m in SOURCE.finditer(part):
            out.append(part[start : m.start()])
            source.append(m[0] + "\n\n")
            if m[1] is None:
                out.append(inline(m[2]))
            else:
                display += 1
                out.append(image(f"{slug}-{display:02}", m[1]))
            start = m.end()
        out.append(part[start:])
    tail = STOP + suffix if STOP in text else ""
    return "".join(out) + END + "\n" + tail, "".join(source).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Separate export directory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check an existing export")
    mode.add_argument(
        "--restore", action="store_true", help="Print native Q50–Q57 only"
    )
    parser.add_argument("--input", type=Path, default=ROOT / "MATH.md")
    args = parser.parse_args()
    root = args.directory
    page, key, assets = root / "MATH.md", root / "q58/math-source.md", root / "q58/math"
    create = not (args.check or args.restore)
    if create:
        if root.exists() and any(root.iterdir()):
            parser.error("Choose an empty directory for a new export")
        original = args.input.read_text(encoding="utf-8")
        text, source = export(original)
    else:
        text, source = page.read_text(encoding="utf-8"), key.read_text(encoding="utf-8")
    raw = BEGIN + text.split(BEGIN, 1)[1].split(END, 1)[0]
    result, images, count = transform(raw, source)
    if result != raw:
        raise ValueError("Unexpected markup in static edition")
    if create:
        restored = transform(raw, source, restore=True)[0]
        if restored != original[original.index(BEGIN) :].partition(STOP)[0]:
            raise ValueError("Source did not round-trip")
        render(images, assets)
        page.write_text(text, encoding="utf-8")
        key.write_text(source, encoding="utf-8")
    if args.restore:
        sys.stdout.write(transform(raw, source, restore=True)[0])
        return
    check(images, assets)
    print(f"Verified {count} inline expressions and {len(images)} static displays")


if __name__ == "__main__":
    main()
