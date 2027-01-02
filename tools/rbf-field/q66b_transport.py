"""Q66b lossless source transport. Embeddings measure drift, never recover facts.

Prepare the ordered private source.json list, then embed its UTF-8 strings in
order as raw BGE-M3 CLS little-endian float32 rows in source.f32. One return
comparison per asserted occurrence. Empty and deferred records still travel.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import q66b_reader as reader
import ssm_codec as codec
from q53_data import load, save, sha
from q66b_panel import ROOT


def sample(panel, prose):
    """First in frozen file order per case × predicate × people, then all prose."""
    cells = {}
    for r in panel:
        cells.setdefault((r["case"], r["predicate"], r["people"]), r)
    return [*cells.values(), *prose]


def read(r):
    meta = {
        "anchor": r.get("anchor", r.get("date")),
        "author": r.get("author"),
        "recipient": r.get("recipient"),
    }
    trace = reader.extract(r["text"], **meta)
    return {
        "id": r["id"],
        "text": r["text"],
        "context": meta,
        "trace": trace,
        "returns": [
            {"index": i, "caption": reader.encode(e["frame"])}
            for i, e in enumerate(trace["events"])
            if e["status"] == "asserted"
        ],
    }


def stream(records):
    return list(
        dict.fromkeys(
            text
            for rec in records
            for text in (rec["text"], *(c["caption"] for c in rec["returns"]))
        )
    )


def inputs():
    rows = sample(load(ROOT / "panel.json"), load(ROOT / "prose.json"))
    if len(rows) != 152 or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("expected 112 distinct controlled records and 40 prose")
    return rows, [read(r) for r in rows]


def vectors(work, texts):
    """Check the exact text stream and fixed width before opening private rows."""
    path = work / "source.f32"
    if load(work / "source.json") != texts:
        raise ValueError("source stream differs from deterministic reader order")
    if path.stat().st_size != len(texts) * codec.FRAME_BYTES:
        raise ValueError("wrong source matrix size")
    x = np.fromfile(path, dtype="<f4").reshape(len(texts), codec.WIDTH)
    if not np.isfinite(x).all() or not x.any(axis=1).all():
        raise ValueError("non-finite or zero source vector")
    return dict(zip(texts, x, strict=True))


def exact(text, x):
    packet = codec.pack(text, x)
    restored, y = codec.unpack(packet)
    if restored.encode("utf-8") != text.encode("utf-8") or x.tobytes() != y.tobytes():
        raise ValueError("SSM1 did not recover exact text/vector bytes")
    return restored, y, len(packet)


def similarity(x, y):
    """Normalize in binary64. A text match is not required for high cosine."""
    a, b = x.astype(float), y.astype(float)
    return float(np.clip((a @ b) / (np.linalg.norm(a) * np.linalg.norm(b)), -1, 1))


def literal(rec, bank):
    """Carry a source envelope and one independent packet per emitted caption.

    The vector of an envelope is the unmodified source embedding. It is never
    the embedding of the metadata. No event frame is passed to decode().
    """
    raw = rec["text"]
    trace = rec["trace"]
    if trace["verified"] or any(e["verified"] for e in trace["events"]):
        raise ValueError("source predictions must stay unverified")
    # Direct UTF-8 packets and enriched envelopes are alternative source
    # representations, measured separately (no second embedding purchase).
    _, _, raw_bytes = exact(raw, bank[raw])
    envelope = {k: rec[k] for k in ("id", "text", "context", "trace")}
    payload = json.dumps(
        envelope,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    received, x, envelope_bytes = exact(payload, bank[raw])
    unpacked = json.loads(received)
    if (
        unpacked != envelope
        or reader.extract(unpacked["text"], **unpacked["context"]) != unpacked["trace"]
    ):
        raise ValueError("context/trace did not replay")
    asserted = [i for i, e in enumerate(trace["events"]) if e["status"] == "asserted"]
    if [c["index"] for c in rec["returns"]] != asserted:
        raise ValueError("wrong caption count or order")
    pairs = []
    for c in rec["returns"]:
        text = c["caption"]
        delivered, y, size = exact(text, bank[text])
        try:
            frame = reader.decode(delivered)
        except ValueError:
            frame = None
        event = trace["events"][c["index"]]
        score = similarity(x, y)
        pairs.append(
            {
                "index": c["index"],
                "cosine": round(score, 12),
                "one_minus_cosine": round(1 - score, 12),
                "literal_exact": frame == event["frame"],
                "caption_bytes": size,
            }
        )
    conflict = any(e["status"] == "conflict" for e in trace["events"])
    state = (
        "asserted"
        if pairs
        else "conflict"
        if conflict
        else "deferred"
        if trace["deferred"]
        else "empty"
    )
    return {
        "id": rec["id"],
        "state": state,
        "raw_bytes": raw_bytes,
        "envelope_bytes": envelope_bytes,
        "pairs": pairs,
    }


def summarize(docs):
    pairs = [p for d in docs for p in d["pairs"]]
    return {
        "source_packets": len(docs),
        "exact_trace_replays": len(docs),
        "states": {
            k: sum(d["state"] == k for d in docs)
            for k in ("asserted", "conflict", "deferred", "empty")
        },
        "raw_bytes": sum(d["raw_bytes"] for d in docs),
        "envelope_bytes": sum(d["envelope_bytes"] for d in docs),
        "caption_bytes": sum(p["caption_bytes"] for p in pairs),
        "caption_packets": len(pairs),
        "literal_exact": sum(p["literal_exact"] for p in pairs),
        "mean_one_minus_cosine": round(
            sum(p["one_minus_cosine"] for p in pairs) / len(pairs), 12
        )
        if pairs
        else None,
    }


def run(work, out, *, prepare=False):
    rows, records = inputs()
    texts = stream(records)
    if prepare:
        save(work / "source.json", texts)
        return
    bank = vectors(work, texts)
    documents = []
    for r, rec in zip(rows, records, strict=True):
        documents.append(
            {
                "group": r.get("collection", "controlled"),
                "safety": r.get("safety"),
                **literal(rec, bank),
            }
        )
    digest = {
        p.name: sha(p)
        for p in (
            ROOT / "panel.json",
            ROOT / "prose.json",
            Path(reader.__file__),
            Path(codec.__file__),
            work / "source.json",
            work / "source.f32",
        )
    }
    save(
        out,
        {
            "channel": "SSM1 lossless source, explicit metadata and trace. Text-only literal caption reparse. No bare-vector decoding.",
            "sampling": "First record per (case, predicate, people) in panel file order plus all prose. One cosine per asserted event against its entire source.",
            "embedding": "@cf/baai/bge-m3 CLS 1024 little-endian float32",
            "distinct_strings": len(texts),
            "sha256": digest,
            "all": summarize(documents),
            "controlled_safety": summarize([d for d in documents if d["safety"]]),
            "groups": {
                group: summarize([d for d in documents if d["group"] == group])
                for group in sorted({d["group"] for d in documents})
            },
            "documents": documents,
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument(
        "--prepare",
        action="store_true",
        help="Write the unique input stream for embedding",
    )
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    run(
        args.work, args.out or args.work / "source-transport.json", prepare=args.prepare
    )
