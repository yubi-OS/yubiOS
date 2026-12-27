"""Check all of MATH.md and DATAFLOW.md with GFM and MathJax 3 (base + AMS).

Install outside the checkout and run from its root with Python and Node.js.

    deps=$(mktemp -d)
    python -m pip install --target "$deps" cmarkgfm==2025.10.22
    npm install --prefix "$deps" --ignore-scripts mathjax-full@3.2.2
    PYTHONPATH="$deps" NODE_PATH="$deps/node_modules" python tools/rbf-field/q56_math_check.py

Compare the counts below with the live GitHub previews. A successful local
parse alone does not verify the rendered pages.
"""

import html
import json
import re
import subprocess
from pathlib import Path

from cmarkgfm import github_flavored_markdown_to_html

MATH = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/MATH.md"
PAGES = (MATH, MATH.with_name("DATAFLOW.md"))
ANCHOR = '<a id="q50"></a>'
CODE = re.compile(r"^```([^\n`]+)\n.*?^```$", re.MULTILINE | re.DOTALL)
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
        console.error(process.argv[1] + ':' + line + ' ' + error.message)
        process.exitCode = 1
    }
}
"""


def check(text, name=MATH.name):
    if name == MATH.name:
        # Keep early and recent derivations together. Index links alone do not count.
        for marker in ('<a id="geometry"></a>', ANCHOR, '<a id="q58"></a>'):
            if text.splitlines().count(marker) != 1:
                raise ValueError(f"{name}: expected one standalone {marker}")
    if "q58/math/" in text or "q58/math-source.md" in text:
        raise ValueError("Keep the static equation export outside the live document")
    # Shell examples in DATAFLOW contain dollar signs. Keep line numbers intact.
    section = CODE.sub(
        lambda m: m[0] if m[1] == "math" else "\n" * m[0].count("\n"), text
    )
    remainder = SOURCE.sub("", section)
    if "$" in remainder or "```math" in remainder:
        raise ValueError(
            f"{name}: use $`...`$ inline and closed math fences for displays"
        )
    parsed = github_flavored_markdown_to_html(text)
    rows = []
    for match, result in zip(
        SOURCE.finditer(section), RENDERED.finditer(parsed), strict=True
    ):
        line = 1 + section.count("\n", 0, match.start())
        display = match[1] is not None
        index = 1 if display else 2
        body = match[index]
        if result[index] is None or html.unescape(result[index]) != body:
            raise ValueError(f"{name}:{line} Markdown changed the expression")
        if re.search(r"\\operatorname\b", body):
            raise ValueError(f"{name}:{line} GitHub blocks operatorname")
        if display and re.search(r"<[a-zA-Z]", body):
            raise ValueError(f"{name}:{line} leave a space after < before a letter")
        rows.append((line, display, body))
    displays = sum(display for _, display, _ in rows)
    if not 0 < displays < len(rows):
        raise ValueError("Expected both display and inline math")
    subprocess.run(
        ["node", "-e", MATHJAX, name], input=json.dumps(rows), text=True, check=True
    )
    print(
        f"{name} passed GFM and MathJax for {len(rows) - displays} inline "
        f"and {displays} display expressions ({len(rows)} total)"
    )


if __name__ == "__main__":
    try:
        for page in PAGES:
            check(page.read_text(encoding="utf-8"), page.name)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from error
