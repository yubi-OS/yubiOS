"""Regenerate a review bank from public text or owned hypotheses with Workers AI."""

import argparse, hashlib, os, json, urllib.request
from pathlib import Path
import numpy as np


def record(src, existing=False):
    path = src.with_suffix(".f32")
    obj = json.loads(src.read_text())
    texts = obj["texts"] if isinstance(obj, dict) else obj
    if not isinstance(texts, list) or not all(
        isinstance(t, str) and t.strip() for t in texts
    ):
        raise ValueError("text array")
    independent = src.stem == "independent"
    model = "@cf/baai/" + ("bge-base-en-v1.5" if independent else "bge-m3")
    width = 768 if independent else 1024
    if not existing:
        url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            + os.environ["CLOUDFLARE_ACCOUNT_ID"]
            + "/ai/run/"
            + model
        )
        data = []
        for i in range(0, len(texts), 40):
            chunk = texts[i : i + 40]
            request = urllib.request.Request(
                url,
                json.dumps(dict(text=chunk, pooling="cls")).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + os.environ["CLOUDFLARE_API_TOKEN"],
                },
            )
            with urllib.request.urlopen(request, timeout=120) as f:
                rows = np.asarray(json.load(f)["result"]["data"], dtype="<f4")
            if rows.shape != (len(chunk), width) or not np.isfinite(rows).all():
                raise ValueError("bank")
            data.append(rows.tobytes())
        with path.open("xb") as f:
            f.write(b"".join(data))
    raw = path.read_bytes()
    if len(raw) != len(texts) * width * 4 or not np.all(
        np.linalg.norm(np.frombuffer(raw, "<f4").reshape(-1, width), axis=1) > 0
    ):
        raise ValueError("invalid embeddings")
    meta = dict(
        model=model,
        pooling="cls",
        rows=len(texts),
        width=width,
        textSha256=hashlib.sha256(
            json.dumps(texts, separators=(",", ":")).encode()
        ).hexdigest(),
        sha256=hashlib.sha256(raw).hexdigest(),
    )
    if src.suffix == ".txt":
        src.with_suffix(".json").write_text(json.dumps(dict(meta, texts=texts)))
    return meta


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("sources", type=Path, nargs="+")
    p.add_argument("--existing", action="store_true")
    a = p.parse_args()
    print(json.dumps({f.stem: record(f, a.existing) for f in a.sources}, indent=2))
