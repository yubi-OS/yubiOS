"""Build the standalone Q41 reviewer from frozen decisions and joined outcomes."""

import importlib
import json
from pathlib import Path
import sys

from relations import data


def build():
    locked = data.read(data.DATA / "predictions.json")
    locked["transfer"] = data.read(data.DATA / "transfer-predictions.json")
    payload = {}
    for key, decisions in locked.items():
        cases = (
            importlib.import_module("relation-transfer").rows()
            if key == "transfer"
            else data.rows(key)
        )
        entries = []
        for (q, a, v, b), row in zip(cases, decisions, strict=True):
            assert data.digest(q.encode()) == row["source_sha256"]
            entries.append(
                [
                    q,
                    [a, v, b],
                    row["gain"],
                    row["margin"],
                    *[
                        row["arms"][k]
                        for k in ("cosine", "pooled", "marker", "combined")
                    ],
                ]
            )
        payload[key] = entries
    template = Path(__file__).with_name("relation-review.html").read_text()
    return template.replace(
        "@@PANELS@@", json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c")
    )


if __name__ == "__main__":
    page = build()
    Path(sys.argv[1]).write_text(page)
