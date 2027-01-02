"""OMN-259 offline sampling preflight. Never reads gold or runs a reader."""

import argparse
import hashlib
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

from q66d_annotations import GUIDE, digest, freeze, ident, require, sample

HERE = GUIDE.parent
LOOKS = ("test", "replication")
COLLECTIONS = {"A", "B"}
EXCLUSIONS = {
    "no_permission",
    "non_original",
    "development",
    "duplicate",
    "language",
    "outside_year",
    "out_of_scope",
}
PROVENANCE = {"id", "cluster", "authors", "links", "text"}
BOOKS = ("aliases", "senses", "metadata")


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_object)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def status():
    """Recount the registered design. No assertion about the number needed."""
    study = read(HERE / "power.json")
    plan = study["ledger"]
    counts = plan["initial_counts_per_look"]
    require(
        plan["status"] == "blocked before scoring"
        and tuple(x["split"] for x in plan["looks"]) == LOOKS
        and all(x["status"] == "unopened" for x in plan["looks"])
        and counts["prose_a_docs"] == counts["prose_b_docs"] == 100
        and counts["min_prose_clusters_each"] == 30,
        "new plan requires new review",
    )
    (initial,) = (r for r in study["sensitivity"] if r["case"] == "initial")
    require(
        initial["docs_per_collection_per_look"] == 100
        and initial["gain"] == plan["minimum_gain"],
        "planning scenario changed",
    )
    return {
        "scope": "initial design only",
        "unopened": list(LOOKS),
        "reader_scoring_authorized": False,
        "documents_across_both_looks": 400,
        "blind_document_reviews": 800,
        "minimum_components_per_collection_per_look": 30,
        "planning_gain": initial["gain"],
        "required_joint_power": plan["target_power"],
        "simulated_joint": initial["guard"]["joint_at_family_failure_probability"][
            "0.0"
        ]["conditional"],
        "power_ledger": sha(HERE / "power.json"),
    }


def key(s):
    require(ident(s), "invalid identifier")
    k = " ".join(unicodedata.normalize("NFKC", s).casefold().split())
    require(ident(k), "invalid normalized key")
    return k


def record_seen(index, row, group):
    """Only declared provenance. Never decide near-duplicate status from similarity."""
    cluster = key(row["cluster"])
    for field in ("id", "text"):
        k = (field, key(row[field].strip()))
        require(k not in index, "duplicate across full inventories")
        index[k] = group
    require(index.setdefault(("cluster", cluster), group) == group, "reused component")
    for field in ("authors", "links"):
        values = row[field]
        require(isinstance(values, list) and values, "empty lineage")
        wanted = (group, cluster)
        for v in values:
            require(
                index.setdefault((field, key(v)), wanted) == wanted, "split provenance"
            )


def preflight(root):
    """Check development, full eligible inventories and the ordered exclusion register."""
    frame = read(root / "frame.json")
    require(set(frame) == {"providers", "books", "register"}, "frame fields")
    providers = frame["providers"]
    require(
        set(providers) == COLLECTIONS
        and len({key(v) for v in providers.values()}) == 2,
        "providers",
    )
    require(set(frame["books"]) == set(BOOKS), "missing conventions")
    for book in BOOKS:
        p = root / (book + ".txt")
        require(
            p.read_bytes().strip() and sha(p) == frame["books"][book],
            "convention digest",
        )

    register = frame["register"]
    eligible = {}
    excluded = 0
    used_ids = set()
    require(isinstance(register, list), "register")
    for entry in register:
        require(
            set(entry) == {"id", "collection", "split", "excluded"}, "register fields"
        )
        rid = key(entry["id"])
        require(rid not in used_ids, "duplicate registration")
        used_ids.add(rid)
        require(
            entry["collection"] in COLLECTIONS and entry["split"] in LOOKS,
            "invalid allocation",
        )
        if entry["excluded"] is None:
            eligible[entry["id"]] = (entry["split"], entry["collection"])
        else:
            require(entry["excluded"] in EXCLUSIONS, "unregistered exclusion")
            excluded += 1

    index = {}
    dev = read(root / "development.json")
    require(isinstance(dev, list) and dev, "missing development")
    for row in dev:
        require(set(row) == PROVENANCE, "development fields")
        record_seen(index, row, "development")

    receipts = {}
    for split in LOOKS:
        pool = read(root / (split + ".json"))
        metadata = read(root / (split + "-metadata.json"))
        require(
            isinstance(pool, list)
            and isinstance(metadata, dict)
            and set(metadata) == {r["id"] for r in pool},
            "metadata coverage",
        )
        for row in pool:
            group = (split, row["collection"])
            require(eligible.pop(row["id"], None) == group, "unregistered row")
            meta = metadata[row["id"]]
            require(
                set(meta) == {"created", "language", "original", "text_sha256"}
                and meta["original"] is True
                and meta["language"] == "en"
                and date.fromisoformat(meta["created"]).year == 2026
                and date.fromisoformat(meta["created"]).isoformat() == meta["created"]
                and meta["text_sha256"]
                == hashlib.sha256(row["text"].encode()).hexdigest(),
                "ineligible original",
            )
            h = row["license_sha256"]
            require(re.fullmatch("[a-f0-9]{64}", h), "grant name")
            grant = root / "grants" / h
            require(
                grant.is_file() and grant.read_bytes().strip() and sha(grant) == h,
                "grant digest",
            )
            record_seen(index, row, group)
        rows = sample(pool)
        receipts[split] = {
            "custodian_freeze": freeze(pool),
            "ordered_inventory": digest(pool),
            "metadata": digest(metadata),
            "eligible": len(pool),
            "components": {
                c: len({key(r["cluster"]) for r in rows if r["collection"] == c})
                for c in sorted(COLLECTIONS)
            },
        }
        require(
            min(receipts[split]["components"].values()) >= 30, "component shortfall"
        )
    require(not eligible, "omitted eligible row")
    return {
        "plan": status(),
        "frame": digest(frame),
        "excluded": excluded,
        "development": digest(dev),
        "looks": receipts,
        "procedure": {
            "preflight": sha(Path(__file__)),
            "sampler": sha(Path(__file__).with_name("q66d_annotations.py")),
            "forms": sha(HERE / "intake/forms.json"),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--verify", type=Path, help="Existing private receipt")
    args = parser.parse_args()
    if args.verify and not args.folder:
        parser.error("supply the private folder")
    try:
        result = status() if not args.folder else preflight(args.folder)
        if args.verify:
            require(digest(result) == digest(read(args.verify)), "receipt changed")
    except (OSError, TypeError, KeyError, ValueError, AttributeError, RecursionError):
        parser.exit(
            2, "Blocked. Check private inputs and the original receipt locally.\n"
        )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
