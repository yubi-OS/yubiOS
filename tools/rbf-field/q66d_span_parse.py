"""Optional, label-blind spaCy CLI. Replay reads the saved arcs without spaCy."""

import argparse
import hashlib
import json
import time
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
DATA = ROOT / "q66d"
ARCS = DATA / "span-arcs.json"
CASES = DATA / "span-cases.json"
PARSER = {"spacy": "3.8.11", "en_core_web_sm": "3.8.0", "exclude": ["ner"]}
PANELS = {
    "letters": ROOT / "q66b/prose.json",
    "lists": ROOT / "q66c/trial/source.json",
    "challenge": CASES,
    "evidence": DATA / "evidence-panel.json",
}


def key(text):
    return hashlib.sha256(text.encode()).hexdigest()


def pipeline():
    import spacy

    nlp = spacy.load("en_core_web_sm", exclude=PARSER["exclude"])
    if (
        spacy.__version__ != PARSER["spacy"]
        or nlp.meta["version"] != PARSER["en_core_web_sm"]
    ):
        raise ValueError("parser version mismatch")
    return nlp


def parse(nlp, text):
    # Historical page headers and salutations must not absorb the body as a relative clause.
    tokens = []
    offset = 0
    for paragraph in text.split("\n\n"):
        base = len(tokens)
        if paragraph.strip():
            tokens.extend(
                [
                    [
                        offset + t.idx,
                        offset + t.idx + len(t),
                        t.pos_,
                        t.dep_,
                        base + t.head.i,
                        base + t.sent.start,
                    ]
                    for t in nlp(paragraph)
                ]
            )
        offset += len(paragraph) + 2
    return tokens


def main(write):
    nlp = pipeline()
    nlp("Warm up.")
    documents = {}
    for name, path in PANELS.items():
        times = []
        for row in json.loads(path.read_text()):
            text = row["text"]
            start = time.perf_counter_ns()
            documents[key(text)] = parse(nlp, text)
            times.append(time.perf_counter_ns() - start)
        print(name, "median parse ms", round(median(times) / 1e6, 3))
    payload = {"parser": PARSER, "documents": documents}
    if write:
        ARCS.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
        )
    elif json.loads(ARCS.read_text()) != payload:
        raise ValueError("dependency arcs changed")


if __name__ == "__main__":
    command = argparse.ArgumentParser()
    command.add_argument("--write", action="store_true")
    main(command.parse_args().write)
