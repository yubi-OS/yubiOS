"""OMN-229. Re-score the unchanged Q67 guard on the original Q65e regression panel."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import torch
from q53_data import load, sha
from q55_freeze import digest
from q65_recount import _paired, _selected, _whole
from q65_run import Q65E
from q65d_precision import distribution, interval
from q67_reader import score
from q67_replay import (
    AllVerbs,
    Generator,
    Reader,
    archive,
    equality,
    receive,
    return_menus,
    return_requests,
)
from q67_trace import ROOT, account, commit, frame

OUT = ROOT / "q67-review"
PICKS = OUT / "preservation-picks.json.gz"
RETURNS = OUT / "preservation-returns.json.gz"
FAMILIES = ("request", "agenda")
CONTROLS = {"nine_stock": "stock", "stock": "stock", "q56": "q56", "refit": "refit"}
ARM = {"nine_stock": "nine", "stock": "q65e", "q56": "q65e", "refit": "q65e"}
FIELDS = ("exact", "direction")


def original(folder):
    """Verify the full public release before accessing reports or frozen controls."""
    base = Q65E.root / "inputs"
    name = "ssm-q65e-inputs.zip"
    target = folder / name
    with target.open("wb") as stream:
        for i in range(9):
            stream.write((base / f"{name}.part-{i:02}").read_bytes())
    sums = {
        file: d
        for d, file in (
            s.split() for s in (base / "SHA256SUMS").read_text().splitlines()
        )
    }
    if sha(target) != sums[name]:
        raise ValueError("Q65e kit digest")
    return target


def save_replay(data):
    for key, path in (("entries", PICKS), ("returns", RETURNS)):
        raw = json.dumps(
            data[key], sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
        path.write_bytes(gzip.compress(raw, mtime=0))


def replay(primary, weights):
    rows, src, menus, caps, keys, picks = archive.inputs(primary, Q65E)
    reader = Reader(weights)
    bank = dict(zip(caps, keys, strict=True))
    archive.feedback(primary, weights, menus, picks, caps, bank)
    entries = {}
    chosen = set()
    for row in rows:
        if row["type"] not in (*FAMILIES, "single"):
            continue
        key = digest(row["text"])
        route = menus[key]
        if not route:
            entries[key] = None
            continue
        names = [caps[i] for i in route]
        x = src[row["text"]]
        narrow, a = score(reader, x, names[:9], keys[route[:9]])
        wide, b = score(reader, x, names, keys[route])
        lookup = dict(zip(Q65E.arms, picks[key], strict=True))
        if (lookup["nine"], lookup["q65e"], lookup["stock"], lookup["q56"]) != (
            narrow["guarded"],
            wide["q65e"],
            narrow["q56"],
            wide["q56"],
        ):
            raise ValueError("fixed reader drift")
        cost = 29 if a["gate"] in archive.EXPAND else 9
        entries[key] = {
            "gate": a["gate"],
            "cost": cost,
            "nine": narrow["guarded"],
            "wide": wide["guarded"],
            "policy": (wide if cost == 29 else narrow)["guarded"],
            "nine_cosine_delta": a["cosine_delta"],
            "wide_cosine_delta": b["cosine_delta"],
        }
        chosen.update(names[lookup[arm]] for arm in ("stock", "nine", "q56", "q65e"))
        chosen.add(names[wide["guarded"]])
    gen = Generator(weights)
    returns = return_menus(gen, AllVerbs(gen), sorted(chosen), bank)
    if return_requests(returns, bank):
        raise ValueError("missing feedback observation")
    feedback = receive(reader, returns, bank)
    return {"entries": entries, "returns": feedback}


def paired(changes, size):
    """Use the historical dyad bootstrap, with its exact companion calculation."""
    result = _paired(changes, size)
    blocks = [[0, 0, 0] for _ in range(16)]
    for k, a, b in changes:
        blocks[k][0] += a
        blocks[k][1] += b
        blocks[k][2] += 1
    deltas = [b - a for a, b, _ in blocks]
    exact = interval(distribution(deltas))
    return dict(
        result,
        registry_counts=blocks,
        exact_counts=exact,
        passes=result["interval"][0] >= -0.02,
        exact_passes=exact[0] * 50 >= -result["n"],
    )


def historical(panel, family, arm, field):
    old = panel[family]
    if field == "direction":
        return old[arm][field]
    return old["clean_nine"] if arm == "nine_stock" else old["clean"][arm]


def paired_tables(cells, original_pairs):
    tables = {}
    for family in FAMILIES:
        tables[family] = {}
        for field in FIELDS:
            size = 16 if field == "exact" else 32
            items = [
                (block, t)
                for f, block, view, t in cells
                if family == f and (view == "clean") == (field == "exact")
            ]

            def stats(reference, test, items=items, field=field, size=size):
                return paired(
                    [(k, d[reference][field], d[test][field]) for k, d in items], size
                )

            t = {}
            for control, ref in CONTROLS.items():
                baseline = ARM[control]
                old = historical(original_pairs, family, control, field)
                current = stats(ref, baseline)
                if old != {k: current[k] for k in old}:
                    raise ValueError("historical distribution changed")
                guard = "guard_nine" if control == "nine_stock" else "guard_wide"
                t[control] = stats(ref, guard)
            tables[family][field] = {
                "preservation": t,
                "wide_vs_default": stats("q65e", "guard_wide"),
                "selective_vs_default": stats("q65e", "guard_policy"),
            }
    return tables


def inspect(indices, offers, old, entry):
    """Reconstruct zero-cost failures, same-width controls and selective purchases."""
    if not offers:
        if entry is not None:
            raise ValueError("purchase on unrouted row")
        return {
            k: (None, 0)
            for k in (
                "stock",
                "nine",
                "q56",
                "refit",
                "q65e",
                "guard_nine",
                "guard_wide",
                "guard_policy",
            )
        }
    if entry is None or entry["cost"] != (29 if entry["gate"] in archive.EXPAND else 9):
        raise ValueError("incorrect selective cost")
    arms = {
        k: (old[k], 9 if k in ("nine", "stock") else 29)
        for k in ("stock", "nine", "q56", "refit", "q65e")
    }
    for mode, n in (("nine", 9), ("wide", 29), ("policy", entry["cost"])):
        i = entry[mode]
        if type(i) is not int or not 0 <= i < n:
            raise ValueError("unpaid offer")
        arms["guard_" + mode] = (offers[i], n)
    if (
        entry["policy"] != entry["wide" if entry["cost"] == 29 else "nine"]
        or arms["guard_nine"] != arms["nine"]
    ):
        raise ValueError("changed selective or narrow choice")
    for key, arm, n in (
        ("nine_cosine_delta", "nine", 9),
        ("wide_cosine_delta", "q65e", 29),
    ):
        if len(entry[key]) != n or entry[key][indices[arm]] != 0:
            raise ValueError("incorrect signed score anchor")
    return arms


def recount(data, kit):
    with ZipFile(kit) as z:
        rows, captions, menus, picks = (
            json.loads(z.read(f"{name}.json"))
            for name in ("panel", "captions", "menu", "picks")
        )
    bank = [frame(t) for t in captions]
    entries, feedback = data["entries"], data["returns"]
    summary = {}
    cells = []
    seen = set()
    used = set()
    changes = []
    for row in rows:
        family = row["type"]
        if family not in (*FAMILIES, "single"):
            continue
        key = digest(row["text"])
        if key in seen:
            raise ValueError("duplicate case")
        seen.add(key)
        menu = menus[key]
        offers, old = _selected(menu, picks[key], bank, Q65E.arms)
        indices = dict(zip(Q65E.arms, picks[key], strict=bool(menu)))
        entry = entries[key]
        arms = inspect(indices, offers, old, entry)
        if family in FAMILIES:
            cells.append(
                (
                    family,
                    row["block"],
                    row["view"],
                    {k: _whole(row["facts"], f) for k, (f, _) in arms.items()},
                )
            )
        if entry:
            for mode in ("wide", "policy"):
                if indices["q65e"] != entry[mode]:
                    changes.append(
                        {
                            "id": row["id"],
                            "mode": mode,
                            "before": indices["q65e"],
                            "after": entry[mode],
                        }
                    )
        group = "clean" if row.get("view") == "clean" else family
        total = summary.setdefault(group, {})
        (target,) = row["facts"]
        for arm, (f, n) in arms.items():
            if arm == "refit":
                continue  # This control was not purchased for feedback.
            after = actor = None
            slots = 0
            if f is not None:
                j = entry[arm[6:]] if arm.startswith("guard_") else indices[arm]
                text = captions[menu[j]]
                used.add(text)
                back = feedback[text]
                receipt = back["committed"]
                if receipt:
                    if receipt != commit(back["menu"], receipt["index"]).record():
                        raise ValueError("feedback commitment mismatch")
                    after = receipt["fields"]
                actor = back["passive_actor"]
                slots = len(back["menu"])
            scores = account(offers[:n], f, after, target)
            total.setdefault(arm, Counter()).update(
                scores,
                first_slots=n,
                return_slots=slots,
                passive_slots=3 * int(f is not None),
                passive=int(f == target and actor == target["actor"]),
            )
    if seen != entries.keys() or len(seen) != 1632 or used != feedback.keys():
        raise ValueError("incomplete evidence")
    tables = paired_tables(cells, load(Q65E.root / "results.json")["paired"])
    return {
        "tables": tables,
        "delivery": summary,
        "changed_indices": changes,
        "archive_sha256": sha(kit),
        "picks_sha256": sha(PICKS),
        "returns_sha256": sha(RETURNS),
        "passes": sum(
            v["passes"]
            for t in tables.values()
            for h in t.values()
            for v in h["preservation"].values()
        ),
    }


def saved():
    return {
        "entries": json.loads(gzip.decompress(PICKS.read_bytes())),
        "returns": json.loads(gzip.decompress(RETURNS.read_bytes())),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--weights",
        type=Path,
        help="Installed SSM weights for full numerical verification.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Rebuild the two compressed decision records when explicitly requested.",
    )
    args = parser.parse_args()
    if args.write and not args.weights:
        parser.error("--write requires --weights")
    with TemporaryDirectory() as tmp:
        kit = original(Path(tmp))
        if args.weights:
            torch.set_num_threads(1)
            with ZipFile(kit) as z:
                z.extractall(tmp)
            actual = replay(Path(tmp), args.weights)
            if args.write:
                save_replay(actual)
            if not equality(actual, saved()):
                raise ValueError("numerical decision drift")
        out = recount(saved(), kit)
        print(json.dumps(out, indent=2, sort_keys=True, allow_nan=False))
