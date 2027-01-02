"""OMN-250. Freeze sampling and exposure without loading scores or fitted readers."""

from copy import deepcopy
from itertools import product
from pathlib import Path

import q66c_overlap as history
from q53_data import load, save
from q55_frames import FIELDS, ITEMS, PAST, PEOPLE
from q66_holdout import STAGES
from ssm_partitions import HELD_OUT, SPLITS, digest, freeze, read, require, verify

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66d/partition"

# Preserve the printed words. Only collapse line breaks. Identities of local
# pronouns are scoped to the work. The label describes the narrated clause.
SOURCES = (
    (
        "train",
        55123,
        "Edward S. Van Zile",
        "parenthetical and adverb",
        "Tom, alarmed at my voice and face, hastily handed me a stimulant",
        "Tom",
        "55123-speaker",
        "hand",
        1,
        "stimulant",
    ),
    (
        "calibration",
        57287,
        "Gaston Riou",
        "temporal adjunct and measure",
        "Yesterday she brought me two pounds of sugar.",
        "57287-grass-cutter",
        "Gaston Riou",
        "bring",
        2,
        "pounds of sugar",
    ),
    (
        "test",
        43242,
        "S. Weir Mitchell",
        "partitive dozen",
        "They sent me two dozen bottles of their finest Madeira.",
        "Madeira Club in Charleston",
        "43242-speaker",
        "send",
        24,
        "bottles",
    ),
    (
        "test",
        49090,
        "Christine Jope-Slade",
        "shared subject present perfect",
        "the little Russian tailoress presses my skirt every day and has lent me a pound.",
        "49090-tailoress",
        "49090-speaker",
        "lend",
        1,
        "pound",
    ),
    (
        "replication",
        39161,
        "Herbert Strang",
        "temporal subordinate and relative",
        "when I called at Wright and MacKellar's they showed me a cable they had just received from the Cape.",
        "Wright and MacKellar",
        "39161-speaker",
        "show",
        1,
        "cable",
    ),
)
EXTRA = {55123: ["alarm"], 49090: ["press"], 39161: ["call", "receive"]}


def frame(a, b, v, n, item, neg):
    return dict(zip(FIELDS, (a, b, v, n, item, neg), strict=True))


def histories():
    groups, undated = history.lineage()
    groups["undated"] = undated
    groups["q66c_trial"] = history.labeled(
        history.TRIAL, "reports.json", "reports-gold.json"
    )
    for name in ("routing", "transfer"):
        rows = load(ROOT.parent / (name + "-panel.json"))
        groups["q66d_" + name] = [(r["report"], r["fact"]) for r in rows]
    return groups


def build():
    groups = histories()
    seen = history.keys([r for rows in groups.values() for r in rows])
    manifest = {k: [] for k in SPLITS}
    gold = {}
    sources = {}

    def add(split, text, template, source, fact, author, extra, human=False):
        i = digest(text)[:16]
        manifest[split].append(
            {
                "id": i,
                "text": text,
                "template": template,
                "cluster": author,
                "variant": source,
                "authors": [author],
                "origin": "human" if human else "controlled",
                "names": sorted([fact["actor"], fact["recipient"]]),
                "verbs": sorted([fact["verb"], *extra]),
            }
        )
        gold[i] = fact

    for split, book, author, template, text, a, b, verb, n, item in SOURCES:
        sources[str(book)] = (
            f"https://www.gutenberg.org/cache/epub/{book}/pg{book}-images.html"
        )
        add(
            split,
            text,
            template,
            str(book),
            frame(a, b, verb, n, item, False),
            author,
            EXTRA.get(book, []),
            True,
        )

    pairs = list(zip(PEOPLE[:8], PEOPLE[8:], strict=True))
    pairs.extend(
        [("Dalca", "Orwin"), ("Bexley", "Sumi"), ("Ivo", "Nilsa"), ("Sorel", "Kemal")]
    )
    for j, pair in enumerate(pairs):
        verb = (
            ("sell", "give", "mail")[j % 3]
            if j < 10
            else ("dispatch", "deliver")[j - 10]
        )
        # Choose one unused fact quartet per pair by a fixed search, before embedding.
        for n, item in product(range(2 + j % 5, 12), ITEMS[j % 8 :] + ITEMS[: j % 8]):
            facts = [
                frame(a, b, verb, n, item, neg)
                for a, b in (pair, pair[::-1])
                for neg in (False, True)
            ]
            if not any(tuple(f[k] for k in FIELDS) in seen["facts"] for f in facts):
                break
        else:
            raise ValueError("no unused quartet")
        for fact in facts:
            predicate = (
                "did not " + verb
                if fact["negative"]
                else {**PAST, "dispatch": "dispatched", "deliver": "delivered"}[verb]
            )
            text = f"At the canal office, {fact['actor']} {predicate} {n} {item} to {fact['recipient']}."
            add(
                "preservation",
                text,
                "canal office active",
                f"canal-{j}",
                fact,
                "SSM controlled report writer",
                [],
            )
    # This is the permission ceiling for a prospective fit, never the training
    # history of Q65e. The frozen controls receive no fit access to any split.
    train = [r["id"] for r in manifest["train"]]
    cal = [r["id"] for r in manifest["calibration"]]
    manifest["stages"] = {
        k: train + (cal if k in {"switch", "inventory", "selector", "return"} else [])
        for k in sorted(STAGES)
    }
    receipt = freeze(manifest)
    targets = {
        k: history.keys([(r["text"], gold[r["id"]]) for r in manifest[k]])
        for k in SPLITS
    }
    audit = {
        s: {k: history.overlap(rows, target)["shared"] for k, target in targets.items()}
        for s, rows in groups.items()
    }
    for group in audit.values():
        if any(v["facts"] or v["texts"] for v in group.values()):
            raise ValueError("reused text or fact")
    return {
        "manifest": manifest,
        "gold": gold,
        "exposure": audit,
        "lock": receipt,
        "sources": sources,
    }


# Post-registration contributor audit. Do not change the original byline lock.
BYLINE_LOCK = "9b8d70791115ddaed870e337e1a42a286af834e8604027c7a5764defb991dc1f"
CONTRIBUTORS = {
    "55123": ["Edward Sims Van Zile"],
    "57287": ["Gaston Riou", "Cedar Paul", "Eden Paul"],
    "43242": ["Silas Weir Mitchell"],
    "49090": ["Christine Jope-Slade"],
    "39161": ["George Herbert Ely", "Charles James L'Estrange"],
}


def contributors():
    """Recheck translated works and shared bylines, without touching labels or decisions."""
    lock = read(ROOT / "lock.json")
    require(digest(lock) == BYLINE_LOCK, "registration changed")
    original = read(ROOT / "manifest.json")
    verify(original, lock)
    expanded = deepcopy(original)
    credits = {}
    for split in SPLITS:
        for row in expanded[split]:
            if row["origin"] != "human":
                continue
            book = row["variant"]
            require(book in CONTRIBUTORS and book not in credits, "unexpected source")
            credits[book] = {
                "split": split,
                "byline": row["authors"][0],
                "contributors": CONTRIBUTORS[book],
            }
            row["authors"] = CONTRIBUTORS[book]
    require(credits.keys() == CONTRIBUTORS.keys(), "incomplete attribution")
    checked = freeze(expanded)
    require(checked["stages"] == lock["stages"], "assignment drift")
    assignments = {k: [r["id"] for r in expanded[k]] for k in SPLITS}
    require(
        assignments == {k: [r["id"] for r in original[k]] for k in SPLITS},
        "split drift",
    )
    queries = [r["text"] for k in HELD_OUT for r in expanded[k]]
    require(queries == read(ROOT / "queries.json"), "query drift")
    return {
        "lock_sha256": BYLINE_LOCK,
        "manifest_sha256": lock["manifest_sha256"],
        "supplemented_manifest_sha256": checked["manifest_sha256"],
        "assignments_sha256": digest(assignments),
        "query_order_sha256": digest(queries),
        "credits": credits,
        "distinct_authors": {
            k: checked["splits"][k]["distinct"]["authors"] for k in SPLITS
        },
        "overlap": checked["overlap"],
        "rows": sum(map(len, assignments.values())),
        "queries": len(queries),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    parser.add_argument(
        "--contributors",
        action="store_true",
        help="recheck contributors against the registered bylines",
    )
    args = parser.parse_args()
    records = {"contributors": contributors()} if args.contributors else build()
    for name, record in records.items():
        dest = ROOT / (name + ".json")
        if args.create:
            if dest.exists():
                raise ValueError("refuse overwrite")
            save(dest, record)
        elif digest(read(dest)) != digest(record):
            raise ValueError("drift in " + name)
        print(name, digest(record))
