"""Run the Q67e controlled reader on text or a bare vector. No label access."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import q65_events
import q65e_source
import torch
from q54_decoder import unit
from q61_run import Frozen
from q61_sources import carrier
from q64_ledger import review
from q64b_panel import accepted
from q66_transport import codec
from q67_replay import (
    AllVerbs,
    Generator,
    Reader,
    compute,
    equality,
    receive,
    return_menus,
    return_requests,
    route,
)
from q67_source import supplement
from q67_trace import ROOT, commit, frame
from q67e_human import OUT, verify


def digest(b):
    return hashlib.sha256(b).hexdigest()


def source_input():
    """Freeze one bare report per preassigned cluster without reference to labels."""
    verify(ROOT.parents[2], OUT / "reader.sha256")
    docs = json.loads((OUT / "fallback.json").read_bytes())
    groups = {}
    for d in docs:
        groups.setdefault(d["cluster"], []).append(d["text"])
    bare = [min(groups[g], key=lambda s: digest(s.encode())) for g in sorted(groups)]
    return [d["text"] for d in docs], bare


def stream(name, base=OUT):
    values = {}
    files = sorted((base / "streams").glob(name + "-*.npz"))
    for i, file in enumerate(files):
        if file.name != f"{name}-{i:02}.npz":
            raise ValueError("missing part")
        with np.load(file, allow_pickle=False) as f:
            texts = f["texts"].tolist()
            x = f["vectors"].astype("<f4")
        if (
            x.shape != (len(texts), 1024)
            or not np.isfinite(x).all()
            or not np.linalg.norm(x, axis=1).all()
        ):
            raise ValueError("malformed observations")
        for t, v in zip(texts, x, strict=True):
            if t in values:
                raise ValueError("duplicate prompt")
            values[t] = v
    return values


def inventory(base=OUT):
    """Ordered hashes over canonical little-endian float32 rows, independent of packing."""
    tags = ("eBare", "eCarrier", "eKey", "eKeyOld", "eBack", "eBackOld")
    sources = {}
    seen = set()
    files = set()
    for tag in tags:
        values = stream(tag, base)
        if seen.intersection(values):
            raise ValueError("repeated cross-stream request")
        seen.update(values)
        parts = sorted(f.name for f in (base / "streams").glob(tag + "-*.npz"))
        files.update(parts)
        sources[tag] = {
            "parts": parts,
            "count": len(values),
            "texts_sha256": digest(
                json.dumps(
                    list(values), ensure_ascii=False, separators=(",", ":")
                ).encode()
            ),
            "float32_sha256": digest(b"".join(v.tobytes() for v in values.values())),
        }
    if files != {f.name for f in (base / "streams").glob("*.npz")}:
        raise ValueError("unexpected numerical part")
    return {
        "encoder": "@cf/baai/bge-m3",
        "pooling": "cls",
        "dimensions": 1024,
        "streams": sources,
    }


def extend(bank, tag, wanted):
    """New and reused keys share no rows. No nearest-neighbor cache lookups."""
    expected = set(wanted) - bank.keys()
    new = stream(tag)
    old = stream(tag + "Old")
    if (
        set(old) & new.keys()
        or set(new) | old.keys() != expected
        or list(new) != sorted(new)
        or list(old) != sorted(old)
    ):
        raise ValueError("incomplete or reordered key streams " + tag)
    bank.update(old)
    bank.update(new)
    return {"new": len(new), "reused": len(old)}


def bind(source, texts, base, wide, reader, bank):
    """Select Q65e on the full menu and require literal equality for the Q67 arm."""
    carriers = stream("eCarrier")
    required = sorted(
        {
            carrier(s, *m["span"])
            for s, ts in zip(texts, source, strict=True)
            for m in accepted(ts)
        }
    )
    if list(carriers) != required:
        raise ValueError("span order mismatch")
    result, _ = compute(reader, base, wide, list(carriers.values()), bank)
    index = {s: i for i, s in enumerate(carriers)}
    commitments = []
    winners = set()
    for text, trace in zip(texts, source, strict=True):
        row = []
        for target in accepted(trace):
            key = carrier(text, *target["span"])
            record = result[index[key]]
            entry = {
                "carrier": index[key],
                "span": target["span"],
                "bound": None,
                "guarded": None,
            }
            menu = record.get("menu", [])
            matches = [i for i, t in enumerate(menu) if frame(t) == target["frame"]]
            if matches:
                cos = unit(np.stack([bank[t] for t in menu])) @ unit(carriers[key])[0]
                best = max(matches, key=lambda j: (cos[j], -j))
                entry["bound"] = commit(menu, best).record()
                entry["bound_differences"] = (cos - cos[best]).tolist()
                winners.add(menu[best])
                n = record["cost"]
                mode = "wide" if n == 29 else "nine"
                j = record[mode]["picks"]["guarded"]
                if j in matches:
                    entry["guarded"] = commit(menu[:n], j).record()
                    winners.add(menu[j])
            row.append(entry)
        commitments.append(row)
    return result, commitments, winners


def verify_api(model, texts, base, cache, source, commits, answers):
    """Re-run the actual shipping event path. Fail on any independent choice drift."""
    evidence = []
    for s, m, c in zip(texts, source, commits, strict=True):
        rec = q65_events.decode(s, model, base, cache, q65e=True)
        if rec["scope"] != m or rec["verified"]:
            raise ValueError("scope changed")
        evidence.append(rec["evidence"])
        for got, expected in zip(rec["events"], c, strict=True):
            pick = got["selection"]
            b = expected["bound"]
            if (
                got["span"] != expected["span"]
                or got["verified"]
                or (pick is None) != (b is None)
            ):
                raise ValueError("binding changed")
            if pick is None:
                continue
            back = answers[b["caption"]]
            if (
                (pick["index"], pick["caption"], pick["frame"])
                != (b["index"], b["caption"], b["fields"])
                or got["readback"]["actor"] != back["passive_actor"]
                or abs(got["readback"]["margin"] - back["passive_margin"]) > 1e-12
            ):
                raise ValueError("event API and independent replay disagree")
    return evidence


def run(weights, prepare=None):
    texts, bare = source_input()
    model = q65e_source.fit()
    src = [q65e_source.infer(model, s) for s in texts]
    receipt = [supplement(t, z) for t, z in zip(texts, src, strict=True)]
    carriers = stream("eCarrier")
    reports = stream("eBare")
    if list(reports) != bare:
        raise ValueError("bare order")
    gen = Generator(weights)
    wide = AllVerbs(gen)
    reader = Reader(weights)
    allx = carriers | reports
    if len(allx) != len(carriers) + len(reports):
        raise ValueError("overlap")
    bank = {}
    menus = [route(gen, wide, x)[0] for x in allx.values()]
    stats = {"keys": extend(bank, "eKey", {t for m in menus for t in m})}
    if set(bank) & allx.keys():
        raise ValueError("source in key bank")
    bare_records, bare_choices = compute(
        reader, gen, wide, list(reports.values()), bank
    )
    records, commits, choices = bind(src, texts, gen, wide, reader, bank)
    winners = sorted(set(bare_choices) | choices)
    returns = return_menus(gen, wide, winners, bank)
    extra = return_requests(returns, bank)
    if prepare:
        prepare.write_text(json.dumps(extra) + "\n")
        return
    stats["feedback"] = extend(bank, "eBack", extra)
    answers = receive(reader, returns, bank)
    evidence = verify_api(
        model, texts, gen, Frozen(bank | carriers), src, commits, answers
    )
    return {
        "source": src,
        "receipt_only_changes": {
            str(i): z for i, z in enumerate(receipt) if z != src[i]
        },
        "carrier_records": records,
        "commitments": commits,
        "evidence": evidence,
        "guarded_evidence": [
            review(s, [z["guarded"]["fields"] if z["guarded"] else None for z in r])
            for s, r in zip(texts, commits, strict=True)
        ],
        "bare_records": bare_records,
        "returns": answers,
        "inputs": stats,
        "codec": codec(list(allx), np.stack(list(allx.values()))),
    }


def saved():
    return json.loads(gzip.decompress((OUT / "decisions.json.gz").read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    g = parser.add_mutually_exclusive_group()
    g.add_argument("--prepare", type=Path)
    g.add_argument("--write", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    data = run(args.weights, args.prepare)
    if data:
        if args.write:
            buf = json.dumps(
                data, sort_keys=True, allow_nan=False, separators=(",", ":")
            ).encode()
            (OUT / "decisions.json.gz").write_bytes(gzip.compress(buf, mtime=0))
        if not equality(json.loads(json.dumps(data, allow_nan=False)), saved()):
            raise ValueError("Q67e replay drift")
        print(
            "Confirmed event and bare decisions, full returns and signed score differences."
        )
