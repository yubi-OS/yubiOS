"""Verify pinned source graph and bind external panels to regenerable inputs."""

import csv, hashlib, json, sys
from pathlib import Path
from integration_data import save, get
from review_bank import record


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify(root):
    source = root / "schema.csv"
    if (
        digest(source)
        != "27c98363f5a79c269f936f15d2d02eaaf1808750d96e9ed2f3e583f6845760d0"
    ):
        raise ValueError("Schema.org CSV drift")
    with source.open(newline="") as f:
        graph = {
            r["id"].split("/")[-1]: sorted(
                s.strip().split("/")[-1] for s in r["subTypeOf"].split(",") if s.strip()
            )
            for r in csv.DictReader(f)
        }
    if graph != {k: sorted(v) for k, v in get("integration/parents.json").items()}:
        raise ValueError("parent graph mismatch")
    files = [
        "schema.csv",
        "wordnet.zip",
        "ewt",
        "onto.json",
        "flan/model.safetensors",
        "flan/tokenizer.json",
        "flan/tokenizer_config.json",
        "flan/config.json",
        "flan/special_tokens_map.json",
        "bridge.pt",
        "scaled/lexical.pt",
        "scaled/bridge.pt",
    ]
    inputs = {p: digest(root / p) for p in files}
    for name, meta in get("integration/banks.json").items():
        if record(root / (name + ".json"), True) != meta:
            raise ValueError(name)
    if record(root / "voice.json", True) != get("integration/voice.json")["receipt"]:
        raise ValueError("voice")
    for item in get("integration/pretraining.json"):
        p = root / "glosses" / item["start"]
        if (
            digest(p.with_suffix(".txt")) != item["textSHA"]
            or digest(p.with_suffix(".f32")) != item["sha256"]
        ):
            raise ValueError("training bank")
    return dict(
        sha256=inputs, parents=len(graph), model="google/flan-t5-small", examples=50000
    )


if __name__ == "__main__":
    save("inputs.json", verify(Path(sys.argv[1])))
