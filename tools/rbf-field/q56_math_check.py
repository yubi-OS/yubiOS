"""Check Q50 onward using GitHub's Markdown parser and MathJax 3 (base + AMS).

Install outside the checkout and run from its root with Python and Node.js.

    deps=$(mktemp -d)
    python -m pip install --target "$deps" cmarkgfm==2025.10.22
    npm install --prefix "$deps" --ignore-scripts mathjax-full@3.2.2
    PYTHONPATH="$deps" NODE_PATH="$deps/node_modules" python tools/rbf-field/q56_math_check.py

This checks protected inline and fenced display conventions. For the Q58
static edition, also validate the local assets and reassemble Q50–Q57.
It cannot reproduce GitHub's entire server-side macro policy or browser layout.
"""

import html
import json
import re
import subprocess
from pathlib import Path

from cmarkgfm import github_flavored_markdown_to_html

MATH = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/MATH.md"
ANCHOR = '<a id="q50"></a>'
SOURCE = re.compile(r"^```math\n(.+?)\n```$|\$`([^`\n]+)`\$", re.MULTILINE | re.DOTALL)
RENDERED = re.compile(
    r'<pre lang="math"><code>(.*?)\n</code></pre>|\$<code>([^<]*)</code>\$', re.DOTALL
)

# Stop at the MathML tree. Let TeX errors escape instead of painting them red.
MATHJAX = r"""
const load = name => require('mathjax-full/js/' + name + '.js')
const {mathjax} = load('mathjax')
const {TeX} = load('input/tex')
const {STATE} = load('core/MathItem')
load('input/tex/ams/AmsConfiguration')
load('handlers/html').RegisterHTMLHandler(load('adaptors/liteAdaptor').liteAdaptor())
const tex = new TeX({packages: ['base', 'ams'], formatError: (_, e) => {throw e}})
const doc = mathjax.document('', {InputJax: tex})
for (const [line, display, body] of JSON.parse(require('fs').readFileSync(0, 'utf8'))) {
    try {
        doc.convert(body, {display, end: STATE.CONVERT})
    } catch (error) {
        console.error('MATH.md:' + line + ' ' + error.message)
        process.exitCode = 1
    }
}
"""


def check(text):
    if "<!-- end of Q50–Q57 equations -->" in text:
        import q58_math

        prefix, rest = text.split(ANCHOR, 1)
        chapter, tail = rest.split(q58_math.END, 1)
        raw = ANCHOR + chapter
        actual, images, _ = q58_math.transform(raw)
        if actual != raw:
            raise ValueError("Q50–Q57 differ from canonical equation source")
        q58_math.check(images)
        text = prefix + q58_math.transform(raw, restore=True)[0] + tail
    prefix, anchor, section = text.partition(ANCHOR)
    if not anchor:
        raise ValueError("Missing Q50 anchor")
    # Plain dollars leave asterisks, braces and escapes exposed to Markdown.
    remainder = SOURCE.sub("", section)
    if "$" in remainder or "```math" in remainder:
        raise ValueError("Use $`...`$ inline and closed math fences for displays")
    parsed = github_flavored_markdown_to_html(section)
    first_line = prefix.count("\n") + 1
    rows = []
    for match, result in zip(
        SOURCE.finditer(section), RENDERED.finditer(parsed), strict=True
    ):
        line = first_line + section.count("\n", 0, match.start())
        display = match[1] is not None
        index = 1 if display else 2
        body = match[index]
        if result[index] is None or html.unescape(result[index]) != body:
            raise ValueError(f"MATH.md:{line} Markdown changed the expression")
        if re.search(r"\\operatorname\b", body):
            raise ValueError(f"MATH.md:{line} GitHub blocks operatorname")
        rows.append((line, display, body))
    displays = sum(display for _, display, _ in rows)
    if not 0 < displays < len(rows):
        raise ValueError("Expected both display and inline math")
    subprocess.run(
        ["node", "-e", MATHJAX], input=json.dumps(rows), text=True, check=True
    )
    print(
        f"Q50 onward passed GFM and MathJax for {len(rows) - displays} inline and {displays} display expressions"
    )


if __name__ == "__main__":
    try:
        check(MATH.read_text(encoding="utf-8"))
    except ValueError as error:
        raise SystemExit(str(error)) from error
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from error
