"""Optional Cloudflare input adapter. Source records stay local."""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

import numpy as np
from q52_model import Reader
from ssm_cli import _unique, run


def cloudflare(texts):
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", account) or not token:
        raise ValueError(
            "set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN for live embeddings"
        )
    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + account
        + "/ai/run/@cf/baai/bge-m3"
    )
    request = Request(
        url,
        data=json.dumps({"text": texts, "pooling": "cls"}).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
    )
    with urlopen(request, timeout=120) as response:
        result = json.load(response)
    if not result.get("success") or "data" not in result.get("result", {}):
        raise ValueError("embedding request failed")
    return result["result"]["data"]


def process(data, reader, embed):
    """The caller supplies an independent record bound to the exact text."""
    if not isinstance(data, dict) or set(data) - {
        "events",
        "key_verbs",
        "observation",
        "record",
    }:
        raise ValueError("unexpected request fields")
    observation = data.get("observation")
    if not isinstance(observation, str) or not observation.strip():
        raise ValueError("expected observation text")
    events = data.get("events")
    source = data.get("record")
    if source is not None and (
        not isinstance(source, dict)
        or set(source) != {"observation", "source", "claims"}
        or source["observation"] != observation
    ):
        raise ValueError("record is not bound to this observation")
    menu = run("keys", {k: data[k] for k in ("events", "key_verbs") if k in data}, None)
    rows = [observation] + [line for bank in menu for line in bank]
    z = np.asarray(embed(rows))
    if z.shape != (len(rows), 1024):
        raise ValueError("expected one BGE-M3 vector per text")
    payload = {"events": events, "bank": z[1:].reshape(-1, 20, 1024), "vector": z[0]}
    proposed = run("propose", payload, reader)
    if source is None or proposed["slot"] < 0:
        return proposed
    # Preserve the text binding above. A checksum alone cannot authenticate a record.
    evidence = {
        "source": source["source"],
        "claims": source["claims"],
        "vector_sha256": proposed["vector_sha256"],
    }
    verified = run("verify", {**payload, "evidence": evidence}, reader)
    if verified["status"] != "verified":
        return verified
    y = np.asarray(embed([verified["text"]]))
    if y.shape != (1, 1024):
        raise ValueError("invalid return embedding")
    result = run(
        "readback", {"events": events, "bank": payload["bank"], "vector": y[0]}, reader
    )
    verified["readback_slot"] = result["slot"]
    verified["preserved"] = result["slot"] == verified["slot"]
    return verified


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("request", type=Path)
    ap.add_argument(
        "--weights", type=Path, default=Path(__file__).with_name("reader.npz")
    )
    ap.add_argument(
        "--cloudflare",
        action="store_true",
        required=True,
        help="Send the observation, reference sentences and any verified passive to Cloudflare Workers AI for embedding.",
    )
    args = ap.parse_args()
    try:
        data = json.loads(args.request.read_text(), object_pairs_hook=_unique)
        print(
            json.dumps(
                process(data, Reader(args.weights), cloudflare), ensure_ascii=False
            )
        )
    except (OSError, ValueError, TypeError, URLError) as error:
        print(json.dumps({"status": "error", "reason": str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
