"""Read-only Q66c exposure audit. Compare public training texts and facts, never vectors."""

import hashlib
import json
import re
from functools import lru_cache
from io import BytesIO
from zipfile import ZipFile

import numpy as np
from q53_data import D, load
from q55_frames import FIELDS, ITEMS, PAST, PEOPLE, reference, render
from q55_variants import examples
from q55b_generate import PART, WORDS, parse
from q55b_reference import training as role_rows
from q56_reference import references
from q65_reader import SOURCES, _labels, targets
from q66b_vectors import training as dated_rows
from q66c_measure import ballot, delivered

ROOT = D.parent
TRIAL = ROOT / "q66c/trial"
RECEIPT = ROOT / "q66c/overlap.json"
SLOTS = {
    **dict.fromkeys(PEOPLE, "<person>"),
    **dict.fromkeys(ITEMS, "<item>"),
    **dict.fromkeys((*PAST, *PAST.values(), *PART.values()), "<verb>"),
    **dict.fromkeys(WORDS, "<number>"),
}


def check(ok, detail):
    if not ok:
        raise ValueError(f"Q66c overlap input drift: {detail}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=65536)
def template(text):
    """Mask controlled vocabulary, retain word order, punctuation and negation."""

    def slot(match):
        word = match[0]
        if word.isdecimal():
            return "<number>"
        return SLOTS.get(word, SLOTS.get(word.lower(), word.lower()))

    return re.sub(r"\b\w+\b", slot, text)


def keys(rows):
    """Each comparison counts distinct keys. A missing fact never counts as a match."""
    texts = {t for t, _ in rows}
    facts = {tuple(f[k] for k in FIELDS) for _, f in rows if f is not None}
    pairs = {(a, b) for a, b, *_ in facts}
    return {
        "names": {name for pair in pairs for name in pair},
        "verbs": {f[2] for f in facts},
        "ordered": pairs,
        "dyads": {tuple(sorted(pair)) for pair in pairs},
        "facts": facts,
        "texts": texts,
        "templates": {template(t) for t in texts},
    }


def overlap(rows, test):
    training = keys(rows)
    return {
        "rows": len(rows),
        "without_fact": sum(f is None for _, f in rows),
        "distinct": {k: len(v) for k, v in training.items()},
        "shared": {k: len(v & test[k]) for k, v in training.items()},
    }


def historical():
    """Only open the eight public JSON panels, matching each against its study."""
    folder = ROOT / "q65e/inputs"
    name = "ssm-q65e-inputs.zip"
    hashes = {
        n: h
        for h, n in (
            r.split() for r in (folder / "SHA256SUMS").read_text().splitlines()
        )
    }
    data = BytesIO()
    for part in sorted(folder.glob(name + ".part-*")):
        data.write(part.read_bytes())
    check(digest(data.getbuffer()) == hashes[name], "run replay_split.py first")
    plan = load(ROOT / "q65e/training.json")
    files = (
        "previous",
        "joint",
        "final",
        "primary",
        "confirmation",
        "recovery",
        "validation",
    )
    construction, paired = [], []
    with ZipFile(data) as kit:
        for file, receipt in zip(files, plan["training"], strict=True):
            study = receipt["study"]
            raw = kit.read(file + ".json")
            seal = load(ROOT / study / "fingerprints.json")["inputs"]["panel.json"]
            check(digest(raw) == seal, study)
            rows = [
                (r["text"], r["facts"][0])
                for r in json.loads(raw)
                if r["type"] in ("request", "agenda")
                or (study.startswith("q65d") and r["type"] == "single")
            ]
            check(len(rows) == receipt["rows"], study)
            construction.extend(rows)
            if study.startswith("q65c"):
                paired.extend(rows)
        primary = kit.read("panel.json")
    check(digest(primary) == load(TRIAL / "event-fit.json")["primary"], "primary fit")
    check(
        digest(primary) == load(TRIAL / "preservation.json")["inputs"]["panel.json"],
        "preservation",
    )
    return (
        paired,
        construction,
        [
            r
            for r in json.loads(primary)
            if r["type"] in ("request", "agenda", "single")
        ],
    )


def earlier():
    """Reconstruct the supervised Q65 labels without historical embedding kits."""
    from q64_edit import edit
    from q64_panel import PANELS, generate

    base = []
    for (name, tag, _, n), rec in zip(
        SOURCES, load(ROOT / "q65/fit.json")["training"], strict=True
    ):
        labels, _ = _labels(name, tag, ROOT / name)
        check(
            len(labels) == n
            and digest(json.dumps(labels, sort_keys=True).encode()) == rec["labels"],
            name,
        )
        base.extend(labels)
    clean = targets(base)[:, 40:].sum(1) == 0
    specialist = [r for r, keep in zip(base, clean, strict=True) if keep]
    sign = []
    for r in generate():
        if r["type"] in PANELS:
            sign.append((r["text"], r["facts"][0]))
            if r["type"] == "minutes" and r["noise"] != "clean":
                sign.append((edit(r["text"])[0], r["facts"][0]))
    return sign, base, specialist


def labeled(folder, texts, labels):
    return [
        (t, r["fact"])
        for t, r in zip(load(folder / texts), load(folder / labels), strict=True)
    ]


def sensitivity(rows, fit):
    """Descriptive exclusions, never a new acceptance decision."""
    texts = [i for i, (t, _) in enumerate(rows) if t in fit["texts"]]
    hits = [
        i
        for i, (_, f) in enumerate(rows)
        if tuple(f[k] for k in FIELDS) in fit["facts"]
    ]
    blocks = [r["block"] for r in load(TRIAL / "reports-gold.json")]
    excluded = {blocks[i] for i in hits}
    frames = list(map(parse, load(TRIAL / "captions.json")))
    receipts = {
        int(i): delivered(r, frames[int(i)])[1]
        for i, r in load(TRIAL / "delivery.json").items()
    }
    with np.load(TRIAL / "differences.npz", allow_pickle=False) as f:
        offsets = f["direct"]
    actions = [
        ballot(order, frames, offsets) if order else {}
        for order in load(TRIAL / "orders.json")[: len(rows)]
    ]
    totals = load(TRIAL / "scores.json")["totals"]["all"]
    result = {
        "exact_text_indices": texts,
        "same_fact_indices": hits,
        "affected_blocks": sorted(excluded),
    }
    for arm in ("original", "event", "nine", "event_nine"):
        correct = [
            bool(action) and receipts[action[arm][1]] == fact
            for action, (_, fact) in zip(actions, rows, strict=True)
        ]
        check(sum(correct) == totals[arm]["returned"], arm)
        result[arm] = {
            "without_repeated_facts": sum(
                c for i, c in enumerate(correct) if i not in hits
            ),
            "without_affected_blocks": sum(
                c for c, b in zip(correct, blocks, strict=True) if b not in excluded
            ),
        }
    result["denominators"] = {
        "without_repeated_facts": len(rows) - len(hits),
        "without_affected_blocks": sum(b not in excluded for b in blocks),
    }
    return result


def lineage():
    """Reconstruct row-level exposure for reuse on prospective panels."""
    router = [(render(r), r) for r in reference()] + list(examples().items())
    roles = list(role_rows().items())
    direction = roles + list(references().items())
    sign, base, specialist = earlier()
    paired, construction, panel = historical()
    primary = [(r["text"], r["facts"][0]) for r in panel]
    undated = [
        (
            t.replace(" on Monday afternoon.", ".").replace(" on Saturday.", ".")
            if r["type"] != "single"
            else t,
            f,
        )
        for r, (t, f) in zip(panel, primary, strict=True)
    ]
    b = ROOT / "q66b"
    c = ROOT / "q66c"
    dated = [(r["text"], r["fact"]) for r in dated_rows()]
    check([t for t, _ in dated] == load(b / "train.json"), "Q66b dates")
    learn = labeled(TRIAL, "learn.json", "learn-gold.json")
    count = learn + dated + primary
    meta = load(TRIAL / "event-fit.json")
    check(len(count) == meta["observations"], "count fit")
    pilot = labeled(c, "queries.json", "labels.json")
    inventory = (
        dated
        + labeled(b, "trial.json", "trial-labels.json")
        + [(r["text"], r["fact"]) for r in load(b / "panel-open.json")["cases"]]
        + pilot
    )
    check(
        len(inventory) == load(TRIAL / "inventory-model.json")["training"]["n"],
        "inventory",
    )
    stages = {
        "q55_router_events": router,
        "q55b_roles_generator": roles,
        "q56_direction": direction,
        "q64b_sign": sign,
        "q65_fields": base,
        "q65b_specialist": specialist,
        "q65d_paired": paired,
        "q65e_construction_and_target": construction,
        "q66b_dates_and_name_calibration": dated,
        "q65e_primary": primary,
        "q66c_new_quartets": learn,
        "q66c_count": count,
        "q66c_optional_inventory": inventory,
        "known_primary_union": router + direction + sign + base + construction + count,
    }
    return stages, undated


def audit():
    reports = labeled(TRIAL, "reports.json", "reports-gold.json")
    test = keys(reports)
    stages, undated = lineage()
    primary = stages["q65e_primary"]
    count = stages["q66c_count"]
    meta = load(TRIAL / "event-fit.json")
    fitted = keys(count)
    return {
        "test": {k: len(v) for k, v in test.items()},
        "stages": {k: overlap(v, test) for k, v in stages.items()},
        "sensitivity": sensitivity(reports, keys(stages["known_primary_union"])),
        "switch": {
            "routed": meta["eligible"],
            "class_counts": meta["classes"],
            "row_membership": None,
        },
        "router_unmeasured_prose_and_caption_rows": load(ROOT / "q55/fit.json")[
            "counts"
        ][1:],
        "preservation_vs_count_fit": {
            tag: {
                "rows": len(rows),
                "text_hits": sum(t in fitted["texts"] for t, _ in rows),
                "fact_hits": sum(
                    tuple(f[k] for k in FIELDS) in fitted["facts"] for _, f in rows
                ),
            }
            for tag, rows in (("primary", primary), ("undated", undated))
        },
    }


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
