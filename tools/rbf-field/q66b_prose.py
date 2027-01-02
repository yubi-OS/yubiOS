"""Public replay for the two historical Q66b pilots.

Run with a destination directory to save all decisions and counts. With no
argument, regenerate the entire trial and check the archived result. The only
reader inputs are the document and its published date and correspondents.
"""

import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import q65e_source
from q53_data import load, save, sha
from q66b_evaluate import ARMS, deliver, infer, measure, unpack
from q66b_metrics import FIELDS, counts, total
from q66b_panel import ROOT

RESULT = "prose-results.json"
INPUTS = {
    "prose.json": "876f8438ac0e8fc429b112c98aa4191f8d454d6a04e82858ad1c46afa39c5bb0",
    "prose-gold.json": "75af1ca0441218bdc479143112baa79e816b836dfd31bff22d0492728558d41c",
    "prose-b.json": "999c8e38e859f0319d366bf7b7a414372ad24c82ceb41acf473b3b85684333a7",
    "prose-final.json": "d243dee1ae824c88759a556f16fde90483a8f31cea476176c16eca2bbc9428e8",
}


def predict(rows):
    model = q65e_source.fit()
    predictions = {}
    for row in rows:
        key, text = row["id"], row["text"]
        if key in predictions or sha256(text.encode()).hexdigest() != row["sha256"]:
            raise ValueError("duplicate ID or altered document " + key)
        predictions[key] = infer(
            text,
            row["date"],
            model,
            author=row["author"],
            recipient=row["recipient"],
        )
    return predictions


def metrics(target, frames, state, lost=0):
    """Track emission, strict recovery, and anchored transfers separately."""
    scores = measure(target, frames, state, lost)
    anchored = [f for f in target if f["day"] not in (None, "unknown")]
    resolved = [f for f in frames if f["day"] not in (None, "unknown")]
    scores.update(
        positive_docs=int(bool(target)),
        positive_covered=int(bool(target and frames)),
        positive_exact=int(bool(target) and scores["exact"]),
        dated_docs=int(bool(anchored)),
        dated_covered=int(bool(anchored and resolved)),
        dated_gold=len(anchored),
        dated_proposals=len(resolved),
        dated_matched=counts(anchored, resolved)["matched"],
        unresolved_gold=sum(e["day"] == "unknown" for e in target),
    )
    return scores


def score(rows, predictions, labels):
    """Reparse literal delivery from each saved frame before reading the gold."""
    keys = {r["id"] for r in rows}
    if len(keys) != len(rows) or keys != labels.keys() or keys != predictions.keys():
        raise ValueError("document ID mismatch")
    groups = defaultdict(list)
    returns = {}
    for row in rows:
        key, group = row["id"], row["collection"]
        if set(predictions[key]) != set(ARMS):
            raise ValueError("reader mismatch on " + key)
        for arm in ARMS:
            state, frames = unpack(predictions[key][arm])
            back = deliver(arm, frames)
            if frames:
                returns.setdefault(key, {})[arm] = [
                    [f[k] for k in FIELDS] for f in back
                ]
            target = [e for e in labels[key] if e["status"] == "asserted"]
            for step, events in (("source", frames), ("delivered", back)):
                groups[group, arm, step].append(
                    metrics(target, events, state, len(frames) - len(events))
                )
    summary = {}
    for (group, arm, step), stats in groups.items():
        summary.setdefault(group, {}).setdefault(arm, {})[step] = total(stats)
    return {"groups": summary, "returned_nonempty_inputs": returns}


def replay():
    for fname, digest in INPUTS.items():
        if sha(ROOT / fname) != digest:
            raise ValueError("input drift for " + fname)
    rows = load(ROOT / "prose.json")
    predictions = predict(rows)
    return {
        "pilot_only": True,
        "inputs": INPUTS,
        "fields": list(FIELDS),
        "decisions": predictions,
        **score(rows, predictions, load(ROOT / "prose-final.json")),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", nargs="?", type=Path)
    args = parser.parse_args()
    result = replay()
    if args.work:
        save(args.work / RESULT, result)
    elif result != load(ROOT / RESULT):
        raise ValueError("public replay differs from archived trial")
    print((args.work or ROOT) / RESULT)
