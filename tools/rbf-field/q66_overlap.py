"""Exact Q66 text and six-field overlap with the archived SSM screening history.

A vocabulary exclusion is weaker than historical novelty. This retrospective
screen reports both and never filters the preregistered sample.
"""

import argparse
from pathlib import Path

from q53_data import load, save, sha
from q55_frames import PAST, PEOPLE, fact
from q65_panel import signature
from q65d_confirm_panel import CONDITIONS
from q65e_panel import history
from q66_panel import ROOT


def prior(primary):
    texts, facts = history(primary)
    for row in load(primary / "panel.json"):
        text = row["text"]
        texts.add(text)
        if row["type"] in ("request", "agenda"):
            texts.add(
                text.replace(" on Monday afternoon.", ".").replace(" on Saturday.", ".")
            )
        facts.update(map(signature, row["facts"]))
    for row in load(primary / "warrants.json"):
        texts.update(row[key] for key in CONDITIONS)
        facts.add(signature(row["fact"]))
    return texts, facts


def lexical(values, vocabulary, historical):
    extra = values.difference(vocabulary)
    return {
        "distinct": len(values),
        "outside_vocabulary": len(extra),
        "outside_but_seen": sorted(extra.intersection(historical)),
        "absent_from_labels": sorted(values.difference(historical)),
    }


def screen(rows, texts, facts):
    historical = [dict(x) for x in facts]
    parties = ("actor", "recipient")
    old_people = {x[k] for x in historical for k in parties}
    old_verbs = {x["verb"] for x in historical}
    instances = [(r, signature(fact(f))) for r in rows for f in r["facts"]]
    projected = {s for _, s in instances}
    current = [dict(s) for s in projected]
    extra_verb = [r for r, s in instances if dict(s)["verb"] not in old_verbs]
    return {
        "reports": len(rows),
        "unique_texts": len({r["text"] for r in rows}),
        "text_hits": sorted(r["id"] for r in rows if r["text"] in texts),
        "projected_instances": len(instances),
        "projected_distinct": len(projected),
        "projected_seen_distinct": len(projected & facts),
        "projected_seen_instances": sum(s in facts for _, s in instances),
        "projected_seen_reports": sorted({r["id"] for r, s in instances if s in facts}),
        "names": lexical({x[k] for x in current for k in parties}, PEOPLE, old_people),
        "verbs": lexical({x["verb"] for x in current}, PAST, old_verbs),
        "absent_verb_instances": len(extra_verb),
        "absent_verb_clusters": sorted({r["cluster"] for r in extra_verb}),
    }


def audit(primary):
    texts, facts = prior(primary)
    panel = load(ROOT / "panel.json")
    docs = load(ROOT / "natural.json")
    vectors = [
        {"id": i, "text": t, "facts": [r["fact"]], "cluster": r["block"]}
        for i, (t, r) in enumerate(
            zip(load(ROOT / "sources.json"), load(ROOT / "gold.json"), strict=True)
        )
    ]
    return {
        "screen": "Exact strings and projected annotated fields. No inference about pretraining.",
        "text_history": len(texts),
        "fact_history": len(facts),
        "inputs": {
            f: sha(ROOT / f)
            for f in ("panel.json", "natural.json", "sources.json", "gold.json")
        },
        "controlled": screen(panel, texts, facts),
        "vector": screen(vectors, texts, facts),
        "natural": {
            "reports": len(docs),
            "text_hits": sorted(d["id"] for d in docs if d["text"] in texts),
            "scope": "Whole document text only. Named authors recur by collection.",
        },
        "source_vector_shared_texts": len(
            {d["text"] for d in panel + docs} & {r["text"] for r in vectors}
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    save(args.output, audit(args.primary))
