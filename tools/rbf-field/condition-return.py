"""Re-embed generated strings only, via the same Workers AI model used in Q13."""

import argparse
import json
import os
import urllib.request
from pathlib import Path

import numpy as np


def fetch(texts):
    account = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    token = os.environ["CLOUDFLARE_API_TOKEN"]
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/baai/bge-m3"
    request = urllib.request.Request(
        url,
        data=json.dumps({"text": texts}).encode(),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        data = json.load(response)
    if not data.get("success"):
        raise RuntimeError("Workers AI did not return vectors")
    x = np.asarray(data["result"]["data"], dtype="<f4")
    if (
        x.shape != (len(texts), 1024)
        or not np.isfinite(x).all()
        or np.any(np.linalg.norm(x, axis=1) == 0)
    ):
        raise ValueError("invalid BGE-M3 response")
    return x


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("arms", nargs="+", choices=[a + s for a in "ABCDE" for s in ("", "n")])
    args = p.parse_args()
    for arm in args.arms:
        pred = json.loads((args.work / (arm + ".json")).read_text())
        texts = list(
            dict.fromkeys(
                t
                for mode in ("direct", "profile")
                for k in ("field", "q15", "q16")
                for t in pred[mode][k]
            )
        )
        out = np.vstack([fetch(texts[i : i + 96]) for i in range(0, len(texts), 96)])
        (args.work / (arm + ".txt")).write_text(
            json.dumps(texts, ensure_ascii=False, separators=(",", ":"))
        )
        out.tofile(args.work / (arm + ".f32"))
