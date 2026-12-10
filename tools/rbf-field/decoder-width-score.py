"""Measure source similarity and recovered Q9 patterns for one completed decoder width."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import pdist

from full_circle import centers, normalize, project, readout

ARMS = ("48", "96", "192", "rank", "ambient")


def write_json(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    tmp.replace(path)


def verify_receipt(work, arm, predictions, original, returned, row_bytes):
    pairs = [[r["term"], r["text"]] for r in predictions]
    encoded = json.dumps(pairs, ensure_ascii=False, separators=(",", ":")).encode()
    digest = lambda data: hashlib.sha256(data).hexdigest()
    expected = dict(format="q13-return-v1", model="@cf/baai/bge-m3", arm=arm,
                    count=len(pairs), dimension=1024, rows_sha256=digest(row_bytes),
                    bank_sha256=digest(original.tobytes()), ordered_term_text_sha256=digest(encoded),
                    returned_sha256=digest(returned.tobytes()))
    path = work/f"returned-{arm}.receipt.json"
    if path.exists():
        actual = json.loads(path.read_text())
    else:
        # Only the exact historical bundle is eligible for retrospective verification.
        archive = Path(__file__).resolve().parents[2]/"papers/data/rbf-field/width/archive-receipts.json"
        actual = json.loads(archive.read_text())["arms"][arm]
    if actual != expected:
        raise ValueError(f"Q13 receipt mismatch for {arm}: verify the bank, ordered text and returned vectors")


def score(work, output, arm):
    row_bytes = (work/"rows.json").read_bytes()
    rows = json.loads(row_bytes)
    names = [r["term"] for r in rows]
    labels = np.array([r["family"] for r in rows])
    refs = np.array([i for i,r in enumerate(rows) if r["split"] == "reference"])
    field = np.array([i for i,r in enumerate(rows) if r["split"] == "field"])
    preds = json.loads((output/f"width-{arm}.json").read_text())
    if [r["term"] for r in preds] != [names[i] for i in field]:
        raise ValueError("prediction/field ordering mismatch")
    original = np.fromfile(work/"vectors.f32", dtype="<f4").reshape(-1, 1024)
    returned = np.fromfile(work/f"returned-{arm}.f32", dtype="<f4").reshape(-1, 1024)
    if original.shape != (658,1024) or returned.shape != (254,1024) or len(refs) != 404:
        raise ValueError("incorrect bank dimensions")
    verify_receipt(work, arm, preds, original, returned, row_bytes)
    vectors = np.vstack((original, returned)).astype(float)
    if not np.isfinite(vectors).all() or not np.all(np.linalg.norm(vectors,axis=1)>0):
        raise ValueError("invalid vector")
    mask = np.zeros(len(vectors), dtype=bool)
    mask[refs] = True
    charts, _, _, _ = project(normalize(vectors), mask)
    powered = charts["powered"]
    query = np.arange(len(returned)) + len(original)
    votes, keys, _, _ = readout(powered, refs, query, labels)
    _, orig_keys, _, _ = readout(powered, refs, field, labels)
    native = charts["native"]
    cosines = np.sum(native[field] * native[query], axis=1)
    details = []
    for j,i in enumerate(field):
        details.append(dict(term=names[i], cosine=float(cosines[j]), family=labels[i], vote=votes[j],
                            source_pattern=[names[k] for k in orig_keys[j]],
                            returned_pattern=[names[k] for k in keys[j]]))
    z = powered[:len(rows)] - powered[refs].mean(0)
    _, singular, axes = np.linalg.svd(z[refs], full_matrices=False)
    rank = int(np.sum(singular > singular[0]*np.finfo(float).eps*max(z[refs].shape)))
    width = {"rank":rank,"ambient":1024}.get(arm)
    if width is None:
        width = int(arm)
    ref_energy, held_energy = 1., 1.
    if arm != "ambient":
        ref_energy = float(np.sum(singular[:width]**2)/np.sum(singular**2))
        held_energy = float(np.sum((z[field] @ axes[:width].T)**2)/np.sum(z[field]**2))
    chord = float(np.median(pdist(native[refs])))
    bank_hash = hashlib.sha256(original.tobytes()).hexdigest()
    q12 = json.loads((Path(__file__).resolve().parents[2]/"papers/data/rbf-field/decoder-budget.json").read_text())
    summary = dict(arm=arm, width=width, reference_rank=rank, seed=34210, test_terms=len(field),
                   bank_sha256=bank_hash, q12_bank_match=bank_hash==q12["input_f32_sha256"],
                   generated_vectors_sha256=hashlib.sha256(returned.tobytes()).hexdigest(),
                   prefix_parameters=(width+1)*192, reference_energy=ref_energy, field_energy=held_energy,
                   cosine=float(cosines.mean()), family_correct=int((np.asarray(votes)==labels[field]).sum()),
                   pattern_matches=sum(a==b for a,b in zip(orig_keys,keys)),
                   fixed_chord_packing=len(centers(powered[query], chord)))
    write_json(output/f"score-{arm}.json", dict(summary=summary, terms=details))


def compare(output):
    results = [json.loads((output/f"score-{arm}.json").read_text()) for arm in ARMS]
    base = results[0]
    terms = [r["term"] for r in base["terms"]]
    rng = np.random.default_rng(34213)
    draws = rng.integers(len(terms),size=(10000,len(terms)))
    baseline = np.array([r["cosine"] for r in base["terms"]])
    summaries = []
    for result in results:
        if [r["term"] for r in result["terms"]] != terms or result["summary"]["bank_sha256"] != base["summary"]["bank_sha256"]:
            raise ValueError("comparison needs a common ordered test set and bank")
        shift = np.array([r["cosine"] for r in result["terms"]])-baseline
        summaries.append(dict(**result["summary"],delta=float(shift.mean()),
                              paired_ci95=np.quantile(shift[draws].mean(axis=1),[.025,.975]).tolist()))
    write_json(output/"summary.json",summaries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("arm",choices=[*ARMS,"compare"])
    args = parser.parse_args()
    if args.arm == "compare":
        compare(args.output)
    else:
        score(args.work,args.output,args.arm)
