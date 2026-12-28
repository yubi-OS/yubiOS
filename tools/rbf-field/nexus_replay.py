"""Public, offline audit from sealed observations. No weights, network or fitting.

Run python tools/rbf-field/nexus_replay.py [path/to/nexus].
The private run additionally regenerates the observations from the raw vectors.
"""

import json
import math
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

import nexus_agreement
import nexus_controls
import nexus_field
import nexus_logic
import nexus_panel
import numpy as np
from nexus_field import digest, digest_text, load, read

DEFAULT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/nexus"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compare(a, b, label):
    if isinstance(a, dict):
        require(a.keys() == b.keys(), label + " keys")
        for k in a:
            compare(a[k], b[k], label + "/" + k)
    elif isinstance(a, (list, tuple)):
        require(len(a) == len(b), label + " length")
        for i, pair in enumerate(zip(a, b, strict=True)):
            compare(*pair, f"{label}[{i}]")
    elif isinstance(a, float):
        require(math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10), label)
    else:
        require(a == b, label)


def rebuild(root):
    from q55b_generate import parse

    records, _ = nexus_panel.generate()
    require(records == load(root / "panel.json"), "changed panel")
    gram = read(root)
    panel = {digest_text(r["text"]): r for r in records}
    selected = load(root / "selected.json")
    received = load(root / "received.json")
    obs = load(root / "observations.json")
    require(
        len(obs) == len(gram) == len(panel) == 352
        and set(panel) == set(selected) == set(received) == {o["key"] for o in obs},
        "coverage",
    )
    rows = []
    results = {"primary": Counter(), "factor": Counter()}
    for i, o in enumerate(obs):
        key = o["key"]
        record = panel[key]
        gold = record["gold"]
        require(o["gram"] == i and o["route"] == "event", "matrix order")
        initial, other, verb, neg = o["frames"]
        a, b = initial["actor"], initial["recipient"]
        require({a, b} == {gold["actor"], gold["recipient"]} and a != b, "participants")
        require(
            other == dict(initial, actor=b, recipient=a)
            and neg == dict(initial, negative=not initial["negative"])
            and verb != initial
            and dict(verb, verb=initial["verb"]) == initial,
            "distractors",
        )
        options = [initial] * 5 + [other, verb, neg, initial]
        row = {k: record[k] for k in ("id", "panel", "group", "order", "voice")}
        available = [j for j, f in enumerate(options) if f == gold]
        row.update(
            truth=int(gold["actor"] < gold["recipient"]),
            valid=True,
            available=bool(available),
            correct_frames=available,
        )
        for label, j in o["choices"].items():
            require(0 <= j < 9, "index")
            f = options[j]
            row["novoice" if label == "no_voice" else label] = int(
                f["actor"] < f["recipient"]
            )
        cos = gram[i, 0, 1:10]
        scores = cos + o["offset"] * np.where(np.arange(9) == 5, -1, 1)
        j = o["choices"]["q56"]
        require(
            o["choices"]["first"] == 0
            and j == np.argmax(scores)
            and o["choices"]["cosine"] == np.argmax(cos),
            "choices",
        )
        row["gap"] = abs(float(np.max(np.delete(scores, 5)) - scores[5]))
        row["pair"] = int((a < b) if cos[0] >= cos[5] else (b < a))
        first = parse(selected[key])
        last = parse(received[key])
        require(first == options[j], "caption alignment")
        before, after = first == gold, last == gold
        results[row["panel"]].update(
            n=1,
            initial_facts=before,
            returned_facts=after,
            same_caption=selected[key] == received[key],
            same_frame=first == last,
            fixed_list_same=j == o["choices"]["back"],
            repeated_error=(not after and first == last),
            repaired=after and not before,
            harmed=before and not after,
        )
        rows.append(row)
    compare(results, load(root / "delivery.json"), "return")
    compare(rows, load(root / "rows.json"), "truth join")
    return rows


def check(root):
    for manifest, key, file in [
        ("panel-audit", "sha256", "panel"),
        ("rank", "lists", "lists"),
        ("capture", "rank", "rank"),
        ("return-lock", "rank", "rank"),
        ("return-lock", "received", "received"),
    ]:
        require(
            load(root / (manifest + ".json"))[key] == digest(root / (file + ".json")),
            file + " receipt",
        )
    rows = rebuild(root)
    compare(nexus_logic.report(), load(root / "logic.json"), "logic")
    compare(nexus_agreement.report(rows), load(root / "agreement.json"), "agreement")
    with tempfile.TemporaryDirectory() as folder:
        new = Path(folder)
        for name in (
            "capture.json",
            "geometry.npz",
            "observations.json",
            "direct.json",
            "panel.json",
        ):
            shutil.copyfile(root / name, new / name)
        (new / "rows.json").write_text(json.dumps(rows))
        nexus_field.run(new)
        compare(load(new / "field.json"), load(root / "field.json"), "dynamics")
        compare(nexus_controls.run(new), load(root / "controls.json"), "controls")
    print(
        "Verified joins, choices, field, direct endpoints, controls, dependence, feasibility and return."
    )


if __name__ == "__main__":
    check(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
