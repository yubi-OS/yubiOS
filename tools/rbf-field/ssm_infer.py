"""Compare an English claim with one passage or search a small collection.

    python ssm_infer.py cached.json
    python ssm_infer.py live.json --cloudflare

For a single passage, live.json can contain
    {"claim":"The shop is open.", "passage":"The shop is closed."}

For a collection use
    {"claim":"The shop is open.", "passages":["The shop is closed.","It is noon."]}

Offline requests must also supply "vectors", one BGE-M3 CLS vector of 1,024
numbers per text in order, claim first. The live option sends only those texts
to Cloudflare. Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN to use it.

Candidates show the three closest passages and independent pair estimates.
Only the uniquely closest passage can supply the overall decision. An unknown
prediction means the model considers the evidence inconclusive. Abstention
means the reader withheld its estimate. No result is verified.
"""

import argparse
import json
import sys
from pathlib import Path
from zipfile import BadZipFile

import numpy as np
from q53_model import judge, load_weights

MAX_BYTES = 8 * 1024 * 1024
MAX_PASSAGES = 128
MAX_CHARS = 8192
MAX_TOTAL = 65536
TIE = 1e-7


def _texts(data, live):
    if not isinstance(data, dict) or ("passage" in data) == ("passages" in data):
        raise ValueError("supply exactly one of passage or passages")
    field = "passage" if "passage" in data else "passages"
    expected = {"claim", field}
    if not live:
        expected.add("vectors")
    if set(data) != expected:
        raise ValueError("expected only " + ", ".join(sorted(expected)))
    passages = [data[field]] if field == "passage" else data[field]
    if not isinstance(passages, list) or not 1 <= len(passages) <= MAX_PASSAGES:
        raise ValueError(f"expected 1 to {MAX_PASSAGES} passages")
    texts = [data["claim"], *passages]
    if any(
        not isinstance(s, str) or len(s) > MAX_CHARS or not any(map(str.isalnum, s))
        for s in texts
    ):
        raise ValueError(
            f"each text must be nonempty and at most {MAX_CHARS} characters"
        )
    if sum(map(len, texts)) > MAX_TOTAL:
        raise ValueError(f"expected at most {MAX_TOTAL} characters combined")
    return texts


def _vectors(rows, n):
    if isinstance(rows, np.ndarray):
        if rows.dtype.kind not in "iuf" or rows.shape != (n, 1024):
            raise ValueError("invalid embedding matrix")
    elif (
        not isinstance(rows, list)
        or len(rows) != n
        or any(
            not isinstance(row, list)
            or len(row) != 1024
            or any(type(x) not in (int, float) for x in row)
            for row in rows
        )
    ):
        raise ValueError("expected one 1024-number vector per text, claim first")
    with np.errstate(over="ignore", invalid="ignore"):
        x = np.asarray(rows, dtype=np.float64)
        norms = np.linalg.norm(x, axis=1)
    if not np.isfinite(norms).all() or np.any(norms <= 1e-8):
        raise ValueError("expected finite nonzero embeddings")
    return x, x / norms[:, None]


def process(data, w, embed=None):
    """Rank by cosine and classify each retained pair in passage-to-claim order."""
    texts = _texts(data, embed is not None)
    rows = data["vectors"] if embed is None else embed(texts)
    x, unit = _vectors(rows, len(texts))
    cosine = (unit[1:] @ unit[0]).clip(-1, 1)
    ranked = np.argsort(-cosine, kind="stable")[:3].tolist()
    candidates = []
    for i in ranked:
        pair = judge(texts[i + 1], texts[0], x[i + 1], x[0], w)
        candidates.append(
            {
                "passage_index": i,
                "passage": texts[i + 1],
                "cosine": float(cosine[i]),
                **pair,
                "status": "estimate",
                "verified": False,
            }
        )
    first = candidates[0]
    tied = len(ranked) > 1 and first["cosine"] - candidates[1]["cosine"] <= TIE
    decision = "abstain" if tied else first["decision"]
    reason = "retrieval_tie" if tied else "below_cut" if decision == "abstain" else None
    return {
        "status": "estimate",
        "verified": False,
        "decision": decision,
        "reason": reason,
        "passage_index": None if tied else ranked[0],
        "candidates": candidates,
    }


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("request", type=Path, help="UTF-8 JSON input, up to 8 MiB")
    ap.add_argument(
        "--weights", type=Path, default=Path(__file__).with_name("hybrid.npz")
    )
    ap.add_argument(
        "--cloudflare",
        action="store_true",
        help="Send the claim and passages to Cloudflare for embeddings. Omit vectors.",
    )
    args = ap.parse_args(argv)
    try:
        with args.request.open("rb") as src:
            raw = src.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("request exceeds 8 MiB")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        embed = None
        if args.cloudflare:
            from ssm_text import cloudflare

            embed = cloudflare
        result = process(data, load_weights(args.weights), embed)
        print(json.dumps(result, allow_nan=False))
    except (
        OSError,
        ValueError,
        TypeError,
        OverflowError,
        RecursionError,
        KeyError,
        IndexError,
        BadZipFile,
        EOFError,
    ) as exc:
        print(json.dumps({"status": "error", "reason": str(exc)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
