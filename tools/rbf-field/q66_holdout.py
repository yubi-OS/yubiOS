"""Prospective Q66 split preflight. No fitting, private vectors or promotion decision."""

import argparse
import json
import math
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from q65d_precision import distribution, interval

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
RECEIPT = ROOT / "q66c/overlap.json"


STAGES = {
    "router",
    "roles",
    "generator",
    "direction",
    "polarity",
    "fields",
    "specialist",
    "paired",
    "construction",
    "count",
    "switch",
    "inventory",
    "selector",
    "source",
    "return",
}
SPLITS = ("train", "calibration", "test", "replication")
KEYS = ("id", "cluster", "variant", "template", "text_sha256")
MULTI = ("authors", "names", "verbs")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identifier(value):
    require(
        isinstance(value, str)
        and value.strip() == value
        and value.casefold() not in {"", "unknown", "null", "none", "?", "n/a"},
        "missing canonical identifier",
    )
    return value.casefold()


def ids(values):
    require(
        isinstance(values, list) and values, "expected nonempty list of identifiers"
    )
    result = set(map(identifier, values))
    require(len(result) == len(values), "duplicate identifier")
    return result


def guard(manifest):
    """Check canonical metadata across every partition. No labels are needed."""
    require(
        isinstance(manifest, dict) and set(manifest) == {*SPLITS, "stages"},
        "incomplete manifest",
    )
    stages = manifest["stages"]
    require(isinstance(stages, dict) and STAGES <= stages.keys(), "missing stage")
    seen = {}
    assigned = defaultdict(set)
    clusters = {}
    for split in SPLITS:
        rows = manifest[split]
        require(isinstance(rows, list) and rows, f"missing {split} data")
        observed = set()
        for row in rows:
            require(
                isinstance(row, dict) and set(row) == {*KEYS, *MULTI, "origin"},
                "missing or unexpected row field",
            )
            values = {key: {identifier(row[key])} for key in KEYS}
            require(
                re.fullmatch(r"[a-f0-9]{64}", row["text_sha256"]), "bad text digest"
            )
            require(row["origin"] in ("human", "controlled"), "unrecognized origin")
            # Explicitly audited absence is different from an empty or missing field.
            values["authors"] = ids(row["authors"])
            for key in ("names", "verbs"):
                values[key] = set() if row[key] == "absent" else ids(row[key])
            values = {"pairs": set(combinations(sorted(values["names"]), 2)), **values}
            row_id = identifier(row["id"])
            require(row_id not in assigned[split], "duplicate row")
            assigned[split].add(row_id)
            cluster = identifier(row["cluster"])
            for key, tokens in values.items():
                if tokens:
                    observed.add(key)
                for token in tokens:
                    first = seen.setdefault((key, token), split)
                    require(
                        first == split, f"{key} overlap between {first} and {split}"
                    )
                    if key in ("authors", "variant", "text_sha256"):
                        require(
                            clusters.setdefault((key, token), cluster) == cluster,
                            f"broken {key} cluster",
                        )
        require({"pairs", "verbs"} <= observed, f"no events to check in {split}")
        if split in ("test", "replication"):
            require(any(r["origin"] == "human" for r in rows), f"missing human {split}")
    referenced = set()
    for stage, entries in stages.items():
        identifier(stage)
        used = ids(entries)
        require(
            used <= assigned["train"] | assigned["calibration"],
            f"{stage} uses evaluation or absent rows",
        )
        referenced.update(used)
    require(
        referenced == assigned["train"] | assigned["calibration"],
        "unmapped development rows",
    )
    return {k: len(assigned[k]) for k in SPLITS}


def historical_guard():
    """Refuse historical confirmation even if an old aggregate were changed to zero."""
    report = json.loads(RECEIPT.read_text())
    shared = report["stages"]["known_primary_union"]["shared"]
    hits = ", ".join(f"{k}={v}" for k, v in shared.items() if v)
    require(
        not hits,
        f"Q66c exposed keys ({hits}). Incomplete upstream and human split metadata.",
    )
    return guard(report.get("manifest"))


def planned_tail(look, looks):
    """Equal Bonferroni allocation across a finite, preregistered series."""
    require(
        type(look) is int and type(looks) is int and 1 <= look <= looks,
        "unbudgeted look",
    )
    return 0.05 / (12 * looks)


ENDPOINTS = ("vector", "clock", "predicates", "participants", "prose_a", "prose_b")


def paired_bounds(groups, look, looks, seed):
    """Groups of co-observed endpoints. Shape per endpoint: clusters × arms × (numerator, denominator)."""
    tail = planned_tail(look, looks)
    draws = 20_000
    require(tail * draws >= 1, "unresolved percentile")
    rng = np.random.default_rng(seed)
    bounds = {}
    for group in groups:
        require(group, "empty resampling stratum")
        labels = sorted(group)
        records = np.array([group[name] for name in labels], dtype=float)
        require(
            records.ndim == 4 and records.shape[2:] == (3, 2) and records.shape[1] >= 2,
            "unpaired clusters",
        )
        require(
            np.isfinite(records).all()
            and (records >= 0).all()
            and (records[..., 0] <= records[..., 1]).all(),
            "invalid counts",
        )
        require(not bounds.keys() & group.keys(), "repeated endpoint")
        n = records.shape[1]
        packed = records.transpose(1, 0, 2, 3).reshape(n, -1)
        batches = []
        # Reuse each draw across all arms and dependent endpoints in this stratum.
        for _ in range(draws // 500):
            weights = rng.multinomial(n, np.full(n, 1 / n), size=500)
            pooled = (weights @ packed).reshape(500, len(labels), 3, 2)
            require((pooled[..., 1] > 0).all(), "missing denominator")
            rates = pooled[..., 0] / pooled[..., 1]
            batches.append(rates[..., :1] - rates[..., 1:])
        lower = np.quantile(
            np.concatenate(batches), tail, axis=0, method="inverted_cdf"
        )
        bounds.update(zip(labels, lower.tolist(), strict=True))
    require(set(bounds) == set(ENDPOINTS), "incomplete endpoints")
    return bounds


def zero_error_size(risk, tail):
    require(0 < risk < 1 and 0 < tail < 1, "invalid risk or tail")
    return math.ceil(math.log(tail) / math.log1p(-risk))


def preservation():
    """Recount all Q65e empirical dyad intervals, including mass and first moment."""
    study = ROOT / "q65e"
    paired = json.loads((study / "results.json").read_text())["paired"]
    saved = json.loads((study / "precision.json").read_text())
    result = {}
    for family in ("request", "agenda"):
        panel = paired[family]
        for arm in ("stock", "q56", "refit", "nine_stock"):
            key = family + "_" + arm
            clean = panel["clean_nine"] if arm == "nine_stock" else panel["clean"][arm]
            for metric, record in (
                ("clean", clean),
                ("direction", panel[arm]["direction"]),
            ):
                rows = record["registry_counts"]
                require(len(rows) == 16, "incomplete dyads")
                deltas = [b - a for a, b, _ in rows]
                hist = distribution(deltas)
                mass = hist.total()
                gain = sum(deltas)
                require(mass == 16**16, "dyad mass")
                require(sum(k * n for k, n in hist.items()) == gain * mass, "dyad mean")
                require(
                    gain == record["gain"]
                    and interval(hist) == saved[key][metric]["exact_counts"],
                    "interval drift",
                )
                result[f"{key}_{metric}"] = {
                    "mass": mass,
                    "mean_total": gain,
                    "interval": interval(hist),
                }
    return result


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate JSON key")
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--manifest", type=Path)
    group.add_argument("--q66c", action="store_true")
    group.add_argument("--q65e-precision", action="store_true")
    args = parser.parse_args()
    try:
        if args.q66c:
            historical_guard()
            return
        if args.q65e_precision:
            print(json.dumps(preservation(), indent=2))
        else:
            rows = guard(
                json.loads(args.manifest.read_text(), object_pairs_hook=unique)
            )
            print("Metadata check only. No inference or promotion.", rows)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
