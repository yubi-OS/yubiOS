"""Construct or check OMN-250 commitments. No model code and no generated predictions."""

import argparse
import json
from itertools import product
from pathlib import Path

from ssm_partitions import (
    SPLITS,
    STAGES,
    check_fit_inputs,
    check_frame,
    digest,
    freeze,
    lemma,
    normalized,
    read,
    require,
    row_keys,
    verify,
)

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66d/isolation"
POST = {"switch", "selector", "return"}
EXTRA = {
    "encoder",
    "focus",
    "lens",
    "charts",
    "curve",
    "edits",
    "shuffle",
    "spectrum",
    "classes",
    "occupancy",
    "admission",
}
TEMPLATES = [
    "fronted destination",
    "recipient passive",
    "item passive",
    "interrupted transfer",
    "fronted source",
]
TRAIN = [
    ("mail", "mailed"),
    ("offer", "offered"),
    ("ship", "shipped"),
    ("pass", "passed"),
]
NAMES = [
    "Zilmar",
    "Orvyn",
    "Ulven",
    "Mevrin",
    "Edryn",
    "Tarven",
    "Peldin",
    "Sulvar",
    "Rylva",
    "Lorvik",
    "Drenna",
    "Kevlin",
    "Telra",
    "Mirven",
    "Tovik",
    "Finvar",
]


def write(p, value):
    p.write_text(
        json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        + "\n"
    )


def training():
    for i, j, flip, negative, n in product(
        range(8), range(5), range(2), range(2), range(2)
    ):
        a, b = NAMES[2 * i + flip], NAMES[2 * i + 1 - flip]
        base, past = TRAIN[(i + j) % 4] if j != 4 else ("collect", "collected")
        item = ["pouch", "barrel", "carpet", "vase"][i % 4] + ("s" if n else "")
        number = 1 if n == 0 else i % 4 + 2
        quantity = ("a" if i % 2 else "one") if n == 0 else str(number)
        obj = f"{quantity} {item}"
        verb = "did not " + base if negative else past
        aux = ("were" if n else "was") + (" not" if negative else "")
        single = "was not" if negative else "was"
        text = [
            f"To {b}, {a} {verb} {obj}.",
            f"{b} {single} {past} {obj} by {a}.",
            f"{obj.capitalize()} {aux} {past} to {b} by {a}.",
            f"{a} {verb} to {b} {obj}.",
            f"From {a}, {b} {verb} {obj}.",
        ][j]
        yield {
            "text": text,
            "authors": ["SSM controlled report writer"],
            "names": sorted([a, b]),
            "verbs": [base],
            "template": TEMPLATES[j],
            "work": "Synthetic development",
            "url": None,
            "frame": {
                "actor": a,
                "recipient": b,
                "verb": base,
                "count": number,
                "item": item,
                "negative": bool(negative),
            },
        }


def pack(groups):
    manifest, gold, sources = {}, {}, {}
    for split, records in zip(SPLITS, groups, strict=True):
        rows = []
        for r in records:
            rid = digest(r["text"])[:20]
            require(rid not in gold, "duplicate")
            y = r["frame"]
            check_frame(y)
            row = dict(
                id=rid,
                cluster="component-" + split,
                variant=digest([r["work"], sorted(r["names"])])[:20],
                origin="controlled" if split == "train" else "human",
                **{k: r[k] for k in ("text", "authors", "template", "verbs", "names")},
            )
            keys = row_keys(row)
            require(
                {normalized(y[k]) for k in ("actor", "recipient")} <= keys["names"]
                and lemma(y["verb"]) in keys["verbs"],
                "label mismatch",
            )
            gold[rid] = y
            sources[rid] = {k: r[k] for k in ("url", "work")}
            rows.append(row)
        manifest[split] = rows
    t, c = [[r["id"] for r in manifest[s]] for s in SPLITS[:2]]
    manifest["stages"] = {k: t + c if k in POST else t for k in sorted(STAGES | EXTRA)}
    return manifest, gold, sources


def lock(m, g, s):
    receipt = freeze(m)
    return {
        "assignments": receipt,
        "answers": digest(g),
        "origins": digest(s),
        "release": {
            k: digest(
                [{"id": r["id"], "text": r["text"], "frame": g[r["id"]]} for r in m[k]]
            )
            for k in SPLITS
        },
    }


def load_locked(directory=ROOT):
    m, g, s, l = [
        read(directory / (k + ".json")) for k in ("manifest", "gold", "sources", "lock")
    ]
    verify(m, l["assignments"])
    require(l == lock(m, g, s), "unsealed gold or sources")
    groups = []
    for split in SPLITS:
        groups.append([{**r, **s[r["id"]], "frame": g[r["id"]]} for r in m[split]])
    require(
        pack([training(), *groups[1:]]) == (m, g, s), "canonical split or stage drift"
    )
    return m, g, l


def packets(m, g, l):
    dev = {
        s: [{"id": r["id"], "text": r["text"], "frame": g[r["id"]]} for r in m[s]]
        for s in SPLITS[:2]
    }
    rows = dev["train"] + dev["calibration"]
    allowed = {
        k: [
            {"id": r["id"], "text": r["text"]}
            for r in (rows if k in POST else dev["train"])
        ]
        for k in m["stages"]
    }
    receipt = check_fit_inputs(m, l["assignments"], allowed)
    require(
        all(digest(v) == l["release"][s] for s, v in dev.items()), "development drift"
    )
    return dev, receipt


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--register",
        type=Path,
        help="Curation directory. Refuse any existing registration.",
    )
    a = p.parse_args()
    if a.register:
        require(not (ROOT / "lock.json").exists(), "locked")
        m, g, s = pack(
            [
                training(),
                *[
                    read(a.register / (name + "250.json"))
                    for name in ("cal", "test", "preserve", "replica")
                ],
            ]
        )
        l = lock(m, g, s)
        for name, value in [("manifest", m), ("gold", g), ("sources", s), ("lock", l)]:
            write(ROOT / (name + ".json"), value)
    m, g, l = load_locked()
    packets(m, g, l)
    print(digest(l), {k: len(m[k]) for k in SPLITS}, len(m["stages"]), "stages")
