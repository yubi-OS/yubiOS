# Archived Q58 static math exporter

The [live mathematics document](../../../../papers/data/rbf-field/MATH.md) uses GitHub’s native math syntax. This optional exporter preserves the earlier process for readers without a math renderer. It writes to a separate, empty directory. Nothing in the SSM dataflow invokes it.

## Reproduce the export

From the repository root, use Python 3.12, PyMuPDF 1.26.6 and a working pdfLaTeX installation with AMS math, AMS fonts and the standard Type 1 font maps. The input must be trusted TeX. The exporter turns off shell escape but does not sandbox TeX.

```bash
tool=tools/rbf-field/archive/q58-static-math/export.py
dest=$(mktemp -d)
python "$tool" "$dest"
python "$tool" "$dest" --check
python "$tool" "$dest" --restore > "$dest/restored-chapters.md"
```

The exporter copies the document to `MATH.md` in the destination. It transforms just the portion from `q50` up to the `q58` anchor, preserving the surrounding text. It writes a separate TeX key in `q58/math-source.md` and display assets under `q58/math/`. Relative links to the rest of the research still assume the original directory layout. The script does not copy unrelated study files.

1. Parse protected inline formulas and fenced math in source order, grouped by section anchor. Save the TeX before rendering. An explicit symbol table converts the inline notation to selectable text with subscripts and superscripts. Extend the table if an unfamiliar command appears.
2. Set each display in a tightly cropped pdfLaTeX box. Extract local SVG paths with PyMuPDF. Give each equation an opaque white background, TeX title and matching alt text. Keep matrix rows and glyph references intact.
3. Check the inventory, equation order, original TeX, SVG elements and local references. Compare the reconstructed Q50–Q57 text with the input before writing the export. The `--check` and `--restore` modes need only the standard library. Restore prints the chapters alone.

## Historical edition

[Snapshot of the static document](https://github.com/yubi-OS/yubiOS/blob/5654cce5d072294c6b3511def66f94732185a544/papers/data/rbf-field/MATH.md) · [Original 80 SVGs](https://github.com/yubi-OS/yubiOS/tree/5654cce5d072294c6b3511def66f94732185a544/papers/data/rbf-field/q58/math) · [Exact TeX key](https://github.com/yubi-OS/yubiOS/blob/5654cce5d072294c6b3511def66f94732185a544/papers/data/rbf-field/q58/math-source.md) · [Original renderer](https://github.com/yubi-OS/yubiOS/blob/5654cce5d072294c6b3511def66f94732185a544/tools/rbf-field/q58_math.py)

To inspect the archived output without changing branches, extract the following files from a clone containing that commit.

```bash
rev=5654cce5d072294c6b3511def66f94732185a544
tmp=$(mktemp -d)
git archive "$rev" papers/data/rbf-field/{MATH.md,q58/math-source.md,q58/math} | tar -x -C "$tmp"
python tools/rbf-field/archive/q58-static-math/export.py "$tmp/papers/data/rbf-field" --check
python tools/rbf-field/archive/q58-static-math/export.py "$tmp/papers/data/rbf-field" --restore | sha256sum
```

This historical restoration yields 101,691 bytes with SHA-256 `78ce4ba66ab745c551629f26fd29d85bffcdae96079f27a2800d7c18904de8a8`. The live edition uses the earlier chapters’ multiline layout, so its source bytes differ. To recreate the earlier typesetting, pass the restored historical text as `--input` to a fresh export.
