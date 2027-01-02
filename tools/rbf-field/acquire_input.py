"""Rebuild the Q19 evidence manifest from the same release as Q18."""
import argparse
import html
import json
from pathlib import Path
import re

from route import DATA, MODEL, digest, embed, load
from selection import write

HERE = DATA / "acquisition"
QUERIES = DATA / "selection/queries.json"
EXAMPLES = "9df6e30b130614e9bb224b82b7426de24cb8c535f8c5a24752b6b53f228d04e7"


def clean(s):
    s = re.sub(r"<[^>]+>", " ", html.unescape(s))
    s = re.sub(r"(?:https?://|www\.)\S+|\S+@\S+|\+?\d[\d ().-]{7,}\d", " ", s, flags=re.I)
    s = re.sub(r"^\s*\d+\s+(?=[^,.;]{1,45}\b(?:st|street|ave|avenue|dr|drive|lane|road|rd)\b)",
               "", s, flags=re.I)
    return " ".join(s.split())


def extract(path):
    raw = path.read_bytes()
    if digest(raw) != EXAMPLES:
        raise ValueError("wrong Schema.org source")
    blocks = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',
                        raw.decode(), re.I | re.S)
    records, texts = [], []
    for row in load(QUERIES):
        number = row["blocks"][0]
        obj = json.loads(blocks[number - 1])
        parts = {}
        for field in ("name", "headline", "description"):
            value = obj.get(field)
            if isinstance(value, str) and clean(value):
                parts[field] = clean(value)
        text = " ".join(parts.values())[:240].strip()
        record = dict(id=row["id"], block=number, fields=list(parts), chars=len(text))
        if text:
            record.update(index=len(texts), sha256=digest(text.encode()))
            texts.append(text)
        records.append(record)
    return dict(examples_sha256=EXAMPLES, queries_sha256=digest(QUERIES.read_bytes()),
                rows=records), texts


def archive(folder, raw):
    manifest = folder / "manifest.json"
    n = sum("index" in r for r in load(manifest)["rows"])
    if len(raw) != 4096 * n:
        raise ValueError("unexpected evidence byte count")
    shards = []
    for i, start in enumerate(range(0, len(raw), 32 * 4096)):
        name = f"context-{i:02}.f32"
        chunk = raw[start:start+32*4096]
        (folder / name).write_bytes(chunk)
        shards.append(dict(file=name, sha256=digest(chunk)))
    write(folder / "receipt.json", dict(model=MODEL, pooling="cls", encoding="float32-le",
          shape=[n, 1024], manifest_sha256=digest(manifest.read_bytes()),
          sha256=digest(raw), parts=shards))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("examples", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--live", action="store_true", help="send cleaned public text to Cloudflare")
    args = p.parse_args()
    manifest, texts = extract(args.examples)
    args.out.mkdir(parents=True, exist_ok=False)
    write(args.out / "manifest.json", manifest)
    print(len(texts), "available out of", len(manifest["rows"]))
    if args.live:
        archive(args.out, embed(texts).tobytes())
