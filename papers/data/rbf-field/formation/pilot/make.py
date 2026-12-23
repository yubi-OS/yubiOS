from pathlib import Path
import html, json

root = Path(__file__).resolve().parent


def rows(name):
    return [
        [html.escape(v) for v in l.split("\t")]
        for l in (root / (name + ".tsv")).read_text().splitlines()
    ]


def load(name):
    return json.loads((root / (name + ".json")).read_text())


stages = rows("stages")
refs = rows("reading")
assert len(stages) == 16 and len(refs) == 29


def links(n):
    return ", ".join(f'<a href="#r{i}">{i}</a>' for i in n.split(", "))


stage_cards = "".join(
    f'<article><div class="label">{s} &nbsp; {t}</div><p>{v}</p><p class="test">{m}</p><small>Reading {links(n)}</small></article>'
    for s, t, n, v, m in stages
)
ref_cards = "".join(
    f'<article id="r{i}"><a href="{url}">[{i}] {who} · {title}</a><p>{description}</p><small>{where}</small></article>'
    for i, (who, title, url, where, description) in enumerate(refs, 1)
)
data = {key: load(key) for key in ("refine", "diverge", "match", "cases")}
t = (
    (root / "template.html")
    .read_text()
    .replace("@@STAGES@@", stage_cards)
    .replace("@@REFS@@", ref_cards)
    .replace(
        "@@DATA@@", json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    )
    .replace(
        "@@PR@@",
        "https://github.com/yubi-OS/yubiOS/blob/c804007f53f6ef7c480827be86de44434a5e8b97/papers/data/rbf-field/",
    )
)
(root / "PR342-Ambrogioni.html").write_text(t)
