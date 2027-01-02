"""Create Q18's value-free property queries from the pinned Schema.org release."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

from route import MODEL, embed, load

TYPES = "27c98363f5a79c269f936f15d2d02eaaf1808750d96e9ed2f3e583f6845760d0"
EXAMPLES = "9df6e30b130614e9bb224b82b7426de24cb8c535f8c5a24752b6b53f228d04e7"
FAMILIES = {"Action", "CreativeWork", "Intangible", "Event", "Organization", "Place"}


def read(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"unexpected release file {path}")
    return raw.decode()


def build(folder):
    types = read(folder / "schemaorg-current-https-types.csv", TYPES)
    examples = read(folder / "schemaorg-all-examples.txt", EXAMPLES)
    parent = {r["id"].split("/")[-1]: r["subTypeOf"].split(", ")[0].split("/")[-1]
              for r in csv.DictReader(types.splitlines(keepends=True))}
    blocks = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', examples, re.I | re.S)
    groups = {}
    for number, block in enumerate(blocks, 1):
        try:
            obj = json.loads(block)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("@type"), str):
            continue
        root = obj["@type"]
        while parent.get(root) and parent[root] != "Thing":
            root = parent[root]
        keys = tuple(sorted(k for k in obj if k.isalpha()))
        if root in FAMILIES and len(keys) >= 3:
            groups.setdefault(keys, []).append((number, root))
    rows = []
    for keys, sources in sorted(groups.items()):
        if len({root for _, root in sources}) != 1:
            continue
        words = [re.sub(r"(?<=[a-z])(?=[A-Z])", " ", k).lower() for k in keys]
        rows.append(dict(id=f"P{len(rows)+1:03}", text=" ".join(words), label=sources[0][1],
                         blocks=[n for n, _ in sources]))
    if len(set(r["text"] for r in rows)) != len(rows):
        raise ValueError("colliding property phrases")
    print(len(blocks), "blocks,", len(groups), "property sets,", len(rows), "retained")
    return rows


def archive(folder, raw):
    rows = load(folder / "queries.json")
    if len(raw) != len(rows) * 4096:
        raise ValueError("expected one float32 vector per query")
    pieces = []
    for i, start in enumerate(range(0, len(raw), 24 * 4096)):
        name = f"properties-{i:02}.f32"
        block = raw[start:start + 24 * 4096]
        (folder / name).write_bytes(block)
        pieces.append(dict(file=name, sha256=sha256(block).hexdigest()))
    receipt = dict(model=MODEL, pooling="cls", shape=[len(rows), 1024], encoding="float32-le",
                   inputs_sha256=sha256((folder / "queries.json").read_bytes()).hexdigest(),
                   sha256=sha256(raw).hexdigest(), parts=pieces)
    (folder / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("release", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--live", action="store_true", help="send property phrases to Workers AI")
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    records = build(args.release)
    (args.out / "queries.json").write_text(json.dumps(records, indent=2) + "\n")
    if args.live:
        archive(args.out, embed([r["text"] for r in records]).tobytes())
