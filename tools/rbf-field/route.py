"""Suggest Schema.org families for a batch of descriptions or BGE-M3 CLS vectors."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import tempfile
import urllib.request
from zipfile import ZipFile

import numpy as np
from scipy.spatial.distance import cdist, pdist, squareform

from full_circle import centers, normalize, project, readout
from occupancy import allocate

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
DEMO = DATA / "applied"
MODEL = "@cf/baai/bge-m3"
ARMS = ("native", "powered")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def reference_bank():
    receipt = load(DATA / "width/archive-receipts.json")["arms"]["ambient"]
    with ZipFile(DATA / "width/bge-m3-bank.zip") as archive:
        raw, labels = archive.read("vectors.f32"), archive.read("rows.json")
    if digest(raw) != receipt["bank_sha256"] or digest(labels) != receipt["rows_sha256"]:
        raise ValueError("unexpected reference archive")
    rows = json.loads(labels)
    return rows, np.frombuffer(raw, dtype="<f4").reshape(len(rows), 1024)


def checked_vectors(array, count):
    if np.asarray(array).dtype.kind not in "iuf":
        raise ValueError("vectors must contain numbers")
    x = np.asarray(array, dtype="<f4")
    if x.shape != (count, 1024) or not np.isfinite(x).all() or (np.linalg.norm(x.astype(float), axis=1) == 0).any():
        raise ValueError("expected one finite nonzero 1024-coordinate CLS vector per record")
    return x


def archived(stem, texts):
    receipt = load(DEMO / f"{stem}-receipt.json")
    raw = (DEMO / f"{stem}.f32").read_bytes()
    if (receipt["model"] != MODEL or receipt["texts"] != texts or receipt["pooling"] != "cls"
            or receipt["shape"] != [len(texts), 1024] or digest(raw) != receipt["sha256"]):
        raise ValueError(f"unmatched {stem} receipt")
    return checked_vectors(np.frombuffer(raw, dtype="<f4").reshape(-1, 1024), len(texts))


def embed(texts):
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not account or not token:
        raise ValueError("live embedding needs CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    vectors = []
    for start in range(0, len(texts), 5):
        batch = texts[start:start + 5]
        request = urllib.request.Request(url, json.dumps({"text": batch}).encode(),
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=75) as response:
            result = json.load(response)
        if not result.get("success") or result["result"].get("pooling") != "cls":
            raise ValueError("Workers AI did not return CLS embeddings")
        vectors.extend(checked_vectors(result["result"]["data"], len(batch)))
    return np.stack(vectors)


def generate_returns(x, arm):
    import torch
    from decoder import decode

    signed = DATA / "reciprocal/signed"
    folder = signed / "checkpoint" if arm == "native" else DATA / "ratios-review/checkpoint"
    parts = sorted(folder.glob("*.pt.gz.[0-9][0-9]"))
    raw = gzip.decompress(b"".join(f.read_bytes() for f in parts))
    if digest(raw) != load(signed / f"{arm}-model.json")["sha256"]:
        raise ValueError(f"unexpected {arm} checkpoint")
    torch.set_num_threads(2)
    with tempfile.TemporaryDirectory() as temp:
        checkpoint = Path(temp) / "model.pt"
        checkpoint.write_bytes(raw)
        return [decode(checkpoint, v)["direct"] for v in x]


def similarity_cutoff(ref):
    cos = ref @ ref.T
    np.fill_diagonal(cos, -np.inf)
    return float(np.quantile(cos.max(axis=1), .05))


def class_scores(refs, queries, labels, families):
    # Q6 normalized RKHS centroid similarity at four times the median bandwidth.
    d2 = pdist(refs, "sqeuclidean")
    gamma = 2 / np.median(d2)
    kernel = np.exp(-gamma * squareform(d2))
    search = np.exp(-gamma * cdist(queries, refs, "sqeuclidean"))
    scores = []
    for family in families:
        mask = labels == family
        norm = np.sqrt(kernel[np.ix_(mask, mask)].mean())
        scores.append(search[:, mask].mean(axis=1) / norm)
    return np.column_stack(scores)


def measure(refs, vectors, bank):
    labels = np.array([r["family"] for r in refs])
    families = np.unique(labels)
    r = normalize(bank.astype(float))
    q = normalize(vectors.astype(float))
    combined = np.vstack((r, q))
    mask = np.arange(len(combined)) < len(refs)
    charts, pcs, scale, _ = project(combined, mask)
    centroid = normalize(np.stack([r[labels == family].mean(0) for family in families]))
    centroid_labels = families[(q @ centroid.T).argmax(axis=1)]
    cutoff = similarity_cutoff(r)
    chord = float(np.median(pdist(r)))
    records = [dict(centroid=c) for c in centroid_labels]
    meta = dict(cutoff=cutoff, power=float(scale), packing_chord=chord, charts={})
    for name, points in charts.items():
        a, b = points[mask], points[~mask]
        scores = class_scores(a, b, labels, families)
        amounts = allocate(dict(reference_vectors=r, query_vectors=q, reference_labels=labels),
                           power="native" if name == "native" else "rms")
        votes, patterns, _, distinct = readout(points, np.where(mask)[0], np.where(~mask)[0], labels)
        cosine = b @ a.T
        near = np.argsort(-cosine, kind="stable")[:, :3]
        meta["charts"][name] = dict(packing=len(centers(b, chord)), patterns=distinct,
            allocated=dict(zip(amounts["classes"], amounts["allocated_amounts"])))
        for i, row in enumerate(records):
            order = np.argsort(-scores[i], kind="stable")
            row[name] = dict(family=families[order[0]], second=families[order[1]],
                margin=float(scores[i, order[0]] - scores[i, order[1]]),
                weights=dict(zip(amounts["classes"], amounts["probabilities"][i])),
                pattern=[refs[k]["term"] for k in patterns[i]], pattern_vote=votes[i],
                pc=pcs[name][~mask][i].tolist(),
                neighbors=[dict(term=refs[j]["term"], family=labels[j], text=refs[j]["text"],
                                cosine=float(cosine[i, j])) for j in near[i]])
    for row in records:
        reasons = []
        if not row["native"]["family"] == row["powered"]["family"] == row["centroid"]:
            reasons.append("Family disagreement")
        if row["native"]["neighbors"][0]["cosine"] < cutoff:
            reasons.append("Low reference similarity")
        row.update(suggestion=None if reasons else row["centroid"], reasons=reasons)
    return records, meta


def summarize(rows):
    labelled = [r for r in rows if "label" in r]
    selected = [r for r in labelled if r["measurements"]["original"]["suggestion"]]
    result = dict(total=len(rows), suggested=sum(bool(r["measurements"]["original"]["suggestion"]) for r in rows),
                  labelled=len(labelled), selected=len(selected))
    if not labelled:
        return result
    result["correct"] = sum(r["label"] == r["measurements"]["original"]["suggestion"] for r in selected)
    result["centroid"] = sum(r["measurements"]["original"]["centroid"] == r["label"] for r in labelled)
    for stage in rows[0]["measurements"]:
        result[stage] = {}
        for arm in ARMS:
            pairs = [(r["measurements"][stage][arm], r["measurements"]["original"][arm]) for r in labelled]
            result[stage][arm] = dict(
                family_correct=sum(pm["family"] == r["label"] for (pm, _), r in zip(pairs, labelled)),
                same_family=sum(a["family"] == b["family"] for a,b in pairs),
                same_pattern=sum(a["pattern"] == b["pattern"] for a,b in pairs))
        views = [r["measurements"][stage] for r in labelled]
        wins = [(v["native"]["family"] == r["label"], v["powered"]["family"] == r["label"])
                for v, r in zip(views, labelled)]
        result[stage]["native_only_correct"] = wins.count((True, False))
        result[stage]["powered_only_correct"] = wins.count((False, True))
    if selected:
        rng = np.random.default_rng(34217)
        gold = np.array([r["label"] for r in labelled])
        fixed = np.array([r["measurements"]["original"]["suggestion"] or "" for r in labelled])
        hits = [np.sum(fixed == rng.permutation(gold)) for _ in range(999)]
        result["shuffle_tail"] = (1 + sum(int(v >= result["correct"]) for v in hits)) / 1000
    return result


def validate(rows, families):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 1000:
        raise ValueError("provide a JSON array containing 1 to 1000 records")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"id", "text", "label", "vector"}:
            raise ValueError("each row accepts id, text, label and vector")
        key = row.get("id")
        if not isinstance(key, str) or not key.strip() or key in seen:
            raise ValueError("each id must be a unique nonempty string")
        seen.add(key)
        if "label" in row and (not isinstance(row["label"], str) or row["label"] not in families):
            raise ValueError(f"unknown family for {key}")
        if "text" in row or "vector" not in row:
            if not isinstance(row.get("text"), str) or not row["text"].strip():
                raise ValueError(f"empty text for {key}")
        if ("vector" in row) != ("vector" in rows[0]):
            raise ValueError("supply vectors for all records or none")


def run(mode, items=None, audit=False):
    rows, bank = reference_bank()
    refs = [i for i, r in enumerate(rows) if r["split"] == "reference"]
    reference = [rows[i] for i in refs]
    if mode == "benchmark":
        field = [i for i, r in enumerate(rows) if r["split"] == "field"]
        items = [dict(id=rows[i]["term"], text=rows[i]["text"], label=rows[i]["family"]) for i in field]
        x = bank[field]
    elif mode == "demo":
        items = load(DEMO / "examples.json")
        x = archived("source", [r["text"] for r in items])
    else:
        validate(items, {r["family"] for r in reference})
        if "vector" in items[0]:
            x = checked_vectors([r["vector"] for r in items], len(items))
            mode = "supplied vectors"
        else:
            x = embed([r["text"] for r in items])
            mode = "live"
    stages = {"original": x}
    generated = {}
    if mode == "demo" or audit:
        for arm in ARMS:
            if mode == "demo":
                texts = load(DEMO / f"{arm}-text.json")
                if len(texts) != len(items):
                    raise ValueError("wrong generation count")
                if audit and texts != generate_returns(x, arm):
                    raise ValueError(f"decoder replay mismatch for {arm}")
                stages[arm] = archived(arm, texts)
            else:
                texts = generate_returns(x, arm)
                stages[arm] = embed(texts)
            generated[arm] = texts
    records = [{k:v for k,v in r.items() if k != "vector"} for r in items]
    metadata = {}
    for stage, vectors in stages.items():
        views, stats = measure(reference, vectors, bank[refs])
        metadata[stage] = dict(stats, sha256=digest(vectors.tobytes()))
        for i, (record, view) in enumerate(zip(records, views, strict=True)):
            if stage == "original":
                record["measurements"] = {}
            else:
                view["generated"] = generated[stage][i]
            record["measurements"][stage] = view
    summary = summarize(records)
    return dict(model=MODEL, mode=mode, references=len(refs), summary=summary,
                reference_sha256=digest(bank[refs].tobytes()),
                stages=metadata, records=records)


def write_report(result, target):
    payload = json.dumps(result, ensure_ascii=False, allow_nan=False)
    if target.suffix == ".html":
        template = Path(__file__).with_name("route.html").read_text()
        payload = template.replace("__DATA__", payload.replace("<", "\\u003c"))
    elif target.suffix != ".json":
        raise ValueError("output must end in .json or .html")
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(payload + "\n")
    try:
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--demo", action="store_true", help="replay 15 archived cases and both decoder returns offline")
    inputs.add_argument("--benchmark", action="store_true", help="score 254 held-out Schema.org terms offline")
    inputs.add_argument("--input", type=Path, help="JSON array with unique id and text or vector, optional label")
    parser.add_argument("--audit", action="store_true",
                        help="generate and re-embed with both decoders, or verify the offline demo strings")
    parser.add_argument("--out", type=Path, required=True, help="reviewable .html or machine-readable .json")
    args = parser.parse_args()
    if args.benchmark and args.audit:
        parser.error("use --demo --audit for offline decoder replay")
    if args.input and args.input.resolve() == args.out.resolve():
        parser.error("input and output must differ")
    if not args.out.parent.is_dir() or args.out.suffix not in (".json", ".html"):
        parser.error("choose an existing output directory and a .json or .html filename")
    try:
        mode = "demo" if args.demo else "benchmark" if args.benchmark else "input"
        result = run(mode, load(args.input) if args.input else None, args.audit)
        write_report(result, args.out)
        print(json.dumps(result["summary"], indent=2))
    except (ValueError, OSError, ImportError) as exc:
        parser.error(str(exc))
