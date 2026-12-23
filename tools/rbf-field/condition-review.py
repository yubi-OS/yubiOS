"""Build a self-contained comparison of all Q39 held-out generations."""

import argparse
import csv
import json
from pathlib import Path
from condition import ARCHIVE, bank


def render(dest):
    rows, _, _, ids = bank()
    data = dict(
        source=[rows[j] for j in ids],
        report=json.loads((ARCHIVE / "results.json").read_text())["arms"],
        timing=json.loads((ARCHIVE / "timing.json").read_text())["stats"],
        facts=json.loads((ARCHIVE / "facts.json").read_text()),
    )
    data["outputs"] = {
        key: json.loads((ARCHIVE / (key + ".json")).read_text()) for key in data["report"]
    }
    data["scores"] = {a: [] for a in data["report"]}
    with (ARCHIVE / "terms.csv").open() as f:
        for r in csv.DictReader(f):
            data["scores"][r["arm"]].append(r)
    for k in data["scores"]:
        assert [r["term"] for r in data["scores"][k]] == [r["term"] for r in data["source"]]
    template = Path(__file__).with_name("condition-review.html").read_text()
    dest.write_text(
        template.replace(
            "/*Q39_DATA*/", json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    render(p.parse_args().destination)
