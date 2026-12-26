"""Rank passages, return exact evidence, and show uncertainty for the closest passage.

python ssm_evidence.py sample.json
python ssm_evidence.py input.json --cloudflare

Cached input: claim, passages (or passage), vectors in [claim, *passages] order,
and windows, an object mapping any remaining sentence windows to their vectors.
Live input: omit vectors and windows. The passage texts, claim and selected
sentence windows will be sent to Cloudflare. No label verifies a fact.
"""

import argparse
import json
import sys
from pathlib import Path
from zipfile import BadZipFile

import numpy as np
from q53_adapt import explain, pair_features, spans
from q53_model import load_weights
from ssm_infer import MAX_BYTES, _unique, _vectors, process


def read(data, reader, adapter, embed=None):
    if not isinstance(data, dict):
        raise TypeError("expected request object")
    request = data.copy()
    if embed is not None and "windows" in request:
        raise ValueError("omit cached windows in live mode")
    windows = request.pop("windows", {})
    if not isinstance(windows, dict):
        raise TypeError("invalid cached windows")
    bank = {}

    def capture(texts):
        values = embed(texts)
        arr, _ = _vectors(values, len(texts))
        bank.update(zip(texts, arr, strict=True))
        return arr

    result = process(request, reader, capture if embed is not None else None)
    ranked = [
        {"text": r["passage"], "index": r["passage_index"], "cosine": r["cosine"]}
        for r in result["candidates"]
    ]
    output = {
        "evidence": ranked,
        "verified": False,
        "status": "estimate",
        "decision": "abstain",
        "reason": "retrieval_tie",
    }
    if result["passage_index"] is None:
        return output
    if embed is None:
        texts = [
            request["claim"],
            *(request["passages"] if "passages" in request else [request["passage"]]),
        ]
        bank.update(zip(texts, request["vectors"], strict=True))
    p, h = ranked[0]["text"], request["claim"]
    missing = [s for s in spans(p) if s not in bank]
    if len(missing) > 128:
        raise ValueError("too many sentence windows")
    if missing:
        if embed is not None:
            capture(missing)
        else:
            if not set(missing) <= windows.keys():
                raise ValueError("missing cached sentence vectors")
            values, _ = _vectors([windows[s] for s in missing], len(missing))
            bank.update(zip(missing, values, strict=True))
    output.update(explain(pair_features(p, h, bank, reader), adapter))
    output["reason"] = None if output["decision"] != "abstain" else "unresolved_set"
    return output


def models(folder):
    with np.load(folder / "adapter.npz", allow_pickle=False) as raw:
        adapter = dict(raw)
    expected = {"center": (42,), "spread": (42,), "beta": (42, 3), "floors": (3,)}
    if any(
        adapter[k].shape != s or not np.isfinite(adapter[k]).all()
        for k, s in expected.items()
    ):
        raise ValueError("adapter")
    return load_weights(folder / "hybrid.npz"), adapter


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("request", type=Path)
    ap.add_argument(
        "--cloudflare",
        action="store_true",
        help="Send input texts and sentence windows to Cloudflare Workers AI.",
    )
    ap.add_argument("--folder", type=Path, default=Path(__file__).resolve().parent)
    opt = ap.parse_args(argv)
    try:
        with opt.request.open("rb") as f:
            raw = f.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("request too large")
        item = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        embed = None
        if opt.cloudflare:
            from ssm_text import cloudflare

            embed = cloudflare
        print(
            json.dumps(
                read(item, *models(opt.folder), embed),
                ensure_ascii=False,
                allow_nan=False,
                indent=2,
            )
        )
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        OSError,
        OverflowError,
        RecursionError,
        BadZipFile,
        EOFError,
    ) as error:
        print(json.dumps({"status": "error", "reason": str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
