"""OMN-250. Lock label-free source assignments and verify each reader's row access."""

import argparse
import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from q55_frames import FIELDS, PAST, VALUES
from q66_holdout import STAGES, identifier, require, unique

DEVELOPMENT = ("train", "calibration")
HELD_OUT = ("test", "preservation", "replication")
SPLITS = DEVELOPMENT + HELD_OUT
ROW = {
    "id",
    "origin",
    "cluster",
    "variant",
    "template",
    "authors",
    "names",
    "verbs",
    "text",
}
# Resolve these legacy inflections even in an otherwise lemmatized declaration.
LEMMAS = {v: k for k, v in PAST.items()} | {"given": "give", "shown": "show"}


def digest(value):
    raw = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def normalized(value):
    require(isinstance(value, str) and value.strip(), "blank string")
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def canonical(value):
    key = normalized(value)
    require(
        not any(unicodedata.category(c).startswith("C") for c in key),
        "hidden character",
    )
    require(
        any(c.isalnum() for c in key) and key != "absent",
        "missing canonical identifier",
    )
    return identifier(key)


def lemma(value):
    key = canonical(value)
    return LEMMAS.get(key, key)


def row_keys(row):
    """Input authorship describes the source, never who adjudicated a label."""
    require(isinstance(row, dict) and set(row) == ROW, "invalid or unblinded row")
    require(row["origin"] in ("human", "controlled"), "missing source origin")
    keys = {k: {canonical(row[k])} for k in ("id", "cluster", "variant", "template")}
    keys["text"] = {digest(normalized(row["text"]))}
    for k in ("authors", "names", "verbs"):
        values = row[k]
        require(isinstance(values, list) and values, f"missing {k}")
        keys[k] = set(map(lemma if k == "verbs" else canonical, values))
        require(len(keys[k]) == len(values), f"duplicate {k}")
    keys["pairs"] = set(combinations(sorted(keys["names"]), 2))
    return keys


def collect(rows):
    result = defaultdict(set)
    for keys in rows:
        for field, tokens in keys.items():
            result[field].update(tokens)
    return result


def intersections(left, right):
    return {k: n for k, v in left.items() if (n := len(v & right[k]))}


def audit(manifest):
    """Count distinct shared keys. Report collisions without emitting source identities."""
    require(
        isinstance(manifest, dict) and set(manifest) == {*SPLITS, "stages"},
        "incomplete manifest",
    )
    keys, dev, row_ids, splits, stages = {}, {}, set(), {}, {}
    for split in SPLITS:
        rows = manifest[split]
        require(isinstance(rows, list) and rows, f"missing {split} rows")
        owners = {}
        indexed = {}
        for row in rows:
            tokens = row_keys(row)
            rid = canonical(row["id"])
            require(rid not in row_ids, "duplicate row ID")
            row_ids.add(rid)
            cluster = canonical(row["cluster"])
            for field in ("authors", "variant", "text", "pairs"):
                for token in tokens[field]:
                    require(
                        owners.setdefault((field, token), cluster) == cluster,
                        f"split {field} cluster within {split}",
                    )
            indexed[row["id"]] = tokens
        if split in DEVELOPMENT:
            dev.update(indexed)
        keys[split] = collect(indexed.values())
        require(keys[split]["pairs"], f"no participant pairs in {split}")
        splits[split] = {
            "rows": len(rows),
            "origins": dict(Counter(row["origin"] for row in rows)),
            "distinct": {k: len(v) for k, v in keys[split].items()},
            "sha256": digest(rows),
        }

    shared = {}
    for a, b in combinations(SPLITS, 2):
        if hits := intersections(keys[a], keys[b]):
            shared[f"{a}/{b}"] = hits

    lineage = manifest["stages"]
    require(
        isinstance(lineage, dict) and STAGES <= lineage.keys(), "missing upstream stage"
    )
    used = set()
    for stage, ids in lineage.items():
        require(stage == canonical(stage), "noncanonical stage")
        require(
            isinstance(ids, list) and ids and all(isinstance(i, str) for i in ids),
            f"missing lineage for {stage}",
        )
        require(len(set(ids)) == len(ids), f"duplicate ID in {stage}")
        require(all(i in dev for i in ids), f"unknown or held-out row in {stage}")
        used.update(ids)
        seen = collect(dev[i] for i in ids)
        overlaps = {}
        for split in HELD_OUT:
            if hits := intersections(seen, keys[split]):
                overlaps[split] = hits
        stages[stage] = {
            "rows": len(ids),
            "ids_sha256": digest(ids),
            "overlap": overlaps,
        }
    require(used == dev.keys(), "development row absent from lineage")
    return {
        "format": "ssm-partitions-v1",
        "manifest_sha256": digest(manifest),
        "splits": splits,
        "stages": stages,
        "overlap": shared,
    }


def freeze(manifest):
    receipt = audit(manifest)
    require(not receipt["overlap"], f"cross-partition overlap {receipt['overlap']}")
    return receipt


def verify(manifest, receipt):
    """Always reconstruct the receipt using the independent pre-fit commitment."""
    require(digest(freeze(manifest)) == digest(receipt), "partition lock drift")
    return receipt


def _blind(row):
    return {"id": row["id"], "text": row["text"]}


def stage_rows(manifest, receipt, stage):
    verify(manifest, receipt)
    require(stage in manifest["stages"], "unknown stage")
    index = {r["id"]: r for split in DEVELOPMENT for r in manifest[split]}
    return [_blind(index[i]) for i in manifest["stages"][stage]]


def check_fit_inputs(manifest, receipt, packets):
    """Verify all ordered input packets before dispatch. Never infer a missing lineage."""
    verify(manifest, receipt)
    require(
        isinstance(packets, dict) and packets.keys() == manifest["stages"].keys(),
        "unregistered or missing stage packet",
    )
    dev = {r["id"]: _blind(r) for s in DEVELOPMENT for r in manifest[s]}
    fingerprints = {}
    for stage, registered in manifest["stages"].items():
        expected = [dev[i] for i in registered]
        require(packets[stage] == expected, f"unregistered input to {stage}")
        fingerprints[stage] = digest(expected)
    return {"lock_sha256": digest(receipt), "inputs_sha256": fingerprints}


def blind_rows(manifest, receipt, split):
    verify(manifest, receipt)
    require(split in HELD_OUT, "expected held-out split")
    return [_blind(r) for r in manifest[split]]


def check_frame(frame):
    require(isinstance(frame, dict) and set(frame) == set(FIELDS), "invalid frame")
    for k in ("actor", "recipient", "verb", "item"):
        canonical(frame[k])
    require(canonical(frame["actor"]) != canonical(frame["recipient"]), "self transfer")
    require(
        type(frame["count"]) is int
        and frame["count"] >= 0
        and type(frame["negative"]) is bool,
        "invalid count or polarity",
    )


def score(manifest, receipt, split, gold, predictions):
    """Exact six-field event accuracy. Missing predictions are errors in the file."""
    verify(manifest, receipt)
    require(split in HELD_OUT, "expected held-out split")
    rows = manifest[split]
    ids = {r["id"] for r in rows}
    for mapping in (gold, predictions):
        require(
            isinstance(mapping, dict) and mapping.keys() == ids,
            "incomplete or extra outcomes",
        )
    counts = {
        kind: {"rows": 0, "correct": 0, "abstained": 0, "failed": 0}
        for kind in ("supported", "unsupported")
    }
    for row in rows:
        expected, got = gold[row["id"]], predictions[row["id"]]
        check_frame(expected)
        keys = row_keys(row)
        require(
            {canonical(expected[k]) for k in ("actor", "recipient")} <= keys["names"]
            and lemma(expected["verb"]) in keys["verbs"],
            "gold absent from provenance",
        )
        if got is not None:
            check_frame(got)
        supported = all(
            expected[k] in v for k, v in zip(FIELDS, VALUES[:6], strict=True)
        )
        group = counts["supported" if supported else "unsupported"]
        group["rows"] += 1
        group[
            "abstained" if got is None else "correct" if got == expected else "failed"
        ] += 1
    return {
        "lock_sha256": digest(receipt),
        "split": split,
        "gold_sha256": digest(gold),
        "predictions_sha256": digest(predictions),
        **{k: sum(v[k] for v in counts.values()) for k in counts["supported"]},
        "unsupported": counts["unsupported"]["rows"],
        "by_support": counts,
    }


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("audit", "freeze", "verify", "fit-inputs"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("lock", type=Path, nargs="?")
    parser.add_argument("--packets", type=Path)
    args = parser.parse_args()
    try:
        manifest = read(args.manifest)
        require(
            bool(args.packets) == (args.command == "fit-inputs"),
            "supply --packets only for fit-inputs",
        )
        if args.command == "fit-inputs":
            require(args.lock, "missing pre-fit lock")
            result = check_fit_inputs(manifest, read(args.lock), read(args.packets))
        elif args.command == "verify":
            require(args.lock, "missing pre-fit lock")
            result = verify(manifest, read(args.lock))
        else:
            require(not args.lock, "unexpected lock")
            result = freeze(manifest) if args.command == "freeze" else audit(manifest)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))
    if result.get("overlap"):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
