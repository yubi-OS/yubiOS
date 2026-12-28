# Rebuild the SSM equation fallback

This archive contains the PDF builder used alongside the [Nexus validation](../../../../papers/data/rbf-field/nexus/README.md). It leaves both Markdown documents intact. The [build receipt](../../../../papers/data/rbf-field/nexus/equations.json) records their source hashes and revision, expression counts, engine versions, link checks and PDF hash.

Use the exact two source documents at the revision you pass. The revision identifies the targets of all source links. Check the working tree first. Run from the repository root, using a new output directory on each build.

```bash
export NODE_PATH=/path/to/node_modules
python -B tools/rbf-field/archive/tectonic-catalogue/build.py FULL_SOURCE_COMMIT build-equations
```

The run used Python 3.12, cmarkgfm 2025.10.22, PyMuPDF 1.26.6, ReportLab 4.4.10, Node with mathjax-full 3.2.2 and Tectonic 0.17.0. Use a populated local Tectonic cache with the article class, amsmath, amssymb and their fonts. If the TeX fonts and maps are staged separately, point `SSM_TEX_FONTS` at a flat directory containing the needed local OTF, TFM, PFB and map files. The script links those files into its empty work directory. It uses Tectonic in cached, untrusted mode.

The PDF labels use these paths relative to `SSM_FONTS`, which defaults to `/usr/share/fonts/truetype`.

- `artifacts/ibm-plex-sans/IBMPlexSans_400Regular.ttf`
- `artifacts/ibm-plex-sans/IBMPlexSans_700Bold.ttf`
- `dejavu/DejaVuSansMono.ttf`

The builder checks GFM and MathJax with the shared [checker](../../q56_math_check.py), extracts expressions in source order and compiles a separate TeX box for every expression. It checks the log and visible ink, lays out the boxes, bookmarks the sections and verifies each revision-pinned link. The output includes the full PDF, the extraction inventory, the check summary and preview images. Inspect the previews before copying the PDF to the existing fallback path. The log records any reductions in width. These local checks cannot establish how a particular browser will render the live GitHub preview.
