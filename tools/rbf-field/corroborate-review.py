"""Build an offline Q42 report from replayed ledgers."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text())


def study(name):
    return read("corroboration/" + name)


def make():
    occ = read("repair/occupations")
    results = study("occupations")
    classes = sorted({r[0][:2] for r in occ["rows"]})
    for split in ("original", "reverse"):
        arm = results[split]["arms"]["pair"]
        titles = [r for r in occ["rows"] if (r[2] < 0) == (split == "original")]
        trace = study(split + "-pair")
        assert len(trace) == 705 and len(titles) == results[split]["n"]
        for z in arm["review"]:
            i = z["i"]
            code, title, *_ = titles[i]
            assert z["correct"] == (classes[z["a"]] == code[:2])
            z.update(
                title=title,
                code=code,
                steps=[[k, *row[1:4]] for k, row in enumerate(trace, 1) if row[0] == i],
            )
    links = study("links")
    learned = study("discovery")
    for split in ["test", "transfer", "q40"]:
        for entry in [links, learned]:
            del entry[split]["ledger"]
    return dict(
        results=results,
        fields=read("transitions/skills")["fields"] + occ["fields"],
        classes=classes,
        links=links,
        learned=learned,
        info=study("discovery-policy")["information"],
    )


if __name__ == "__main__":
    html = Path(__file__).with_suffix(".html").read_text()
    assert html.count("Q42_DATA") == 1
    payload = json.dumps(make(), ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    Path(sys.argv[1]).write_text(html.replace("Q42_DATA", payload))
