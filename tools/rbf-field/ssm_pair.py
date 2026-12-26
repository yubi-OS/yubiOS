"""Single-pair Q54 inference. A framed record includes all passage windows.

python ssm_pair.py read sample.sse --weights . --constraints
python ssm_pair.py write pair.json sample.sse --cloudflare
"""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np
import ssm_codec
from q53_adapt import spans
from q53_model import load_weights
from q54_constraints import constraints
from q54_model import classify
from q54_scope import scoped
from q54_strict import strict


def texts(p, h):
    if not all(isinstance(t, str) and t.strip() for t in (p, h)):
        raise ValueError("supply nonempty passage and claim")
    # Equal strings are repeated for the first two frame positions.
    return [p, h, *[s for s in spans(p) if s not in (p, h)]]


def write_pair(p, h, bank, compact=False):
    body = bytearray(b"SSE1")
    for s in texts(p, h):
        frame = ssm_codec.pack(s, bank[s], compact)
        body += struct.pack("<I", len(frame)) + frame
    return bytes(body) + hashlib.sha256(body).digest()


def read_pair(payload):
    raw = payload[:-32]
    if not raw.startswith(b"SSE1") or hashlib.sha256(raw).digest() != payload[-32:]:
        raise ValueError("invalid evidence record")
    bank = {}
    strings = []
    i = 4
    while i < len(raw):
        if i + 4 > len(raw):
            raise ValueError("incomplete length")
        size = int.from_bytes(raw[i : i + 4], "little")
        i += 4
        if size > len(raw) - i:
            raise ValueError("incomplete record")
        s, x = ssm_codec.unpack(raw[i : i + size])
        if s in bank and bank[s].tobytes() != x.tobytes():
            raise ValueError("inconsistent embeddings")
        strings.append(s)
        bank[s] = x
        i += size
    if len(strings) < 2 or strings != texts(*strings[:2]):
        raise ValueError("wrong evidence windows")
    return strings[0], strings[1], bank


def infer(payload, hybrid, model, logic=False):
    if type(logic) is not bool and logic not in ("scoped", "strict"):
        raise ValueError("invalid reasoning mode")
    p, h, bank = read_pair(payload)
    out = classify(p, h, bank, hybrid, model)
    reader = {"strict": strict, "scoped": scoped}.get(logic, constraints)
    witness = reader(p, h) if logic else None
    return {
        "passage": p,
        "claim": h,
        "learned": out,
        "constraints": witness,
        "decision": (witness or out)["prediction"],
        "verified": False,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    modes = ap.add_subparsers(dest="mode", required=True)
    write = modes.add_parser(
        "write", help="Send this passage, windows and claim to Cloudflare for embedding"
    )
    write.add_argument("pair", type=Path)
    write.add_argument("dst", type=Path)
    write.add_argument("--cloudflare", action="store_true", required=True)
    write.add_argument("--compact", action="store_true")
    read = modes.add_parser("read", help="Offline decision from a single framed record")
    read.add_argument("src", type=Path)
    read.add_argument("--weights", type=Path, required=True)
    rules = read.add_mutually_exclusive_group()
    rules.add_argument(
        "--strict", action="store_true", help="Defer mixed event and order clauses"
    )
    rules.add_argument(
        "--scoped",
        action="store_true",
        help="Bind counts to subject, verb and item, with order and inventory fallback",
    )
    rules.add_argument(
        "--constraints",
        action="store_true",
        help="Enable the restricted integer and strict-order fragment",
    )
    a = ap.parse_args(argv)
    try:
        if a.mode == "write":
            from ssm_text import cloudflare

            if a.dst.exists():
                raise FileExistsError(a.dst)
            pair = json.loads(a.pair.read_text(encoding="utf8"))
            p, h = pair["passage"], pair["claim"]
            items = list(dict.fromkeys(texts(p, h)))
            x = np.asarray(cloudflare(items), dtype="<f4")
            bank = dict(zip(items, x, strict=True))
            payload = write_pair(p, h, bank, a.compact)
            ssm_codec._write([(a.dst, payload)])
        else:
            hybrid = load_weights(a.weights / "hybrid.npz")
            with np.load(a.weights / "contrast.npz", allow_pickle=False) as fp:
                model = dict(fp)
            print(
                json.dumps(
                    infer(
                        a.src.read_bytes(),
                        hybrid,
                        model,
                        "strict"
                        if a.strict
                        else "scoped"
                        if a.scoped
                        else a.constraints,
                    ),
                    ensure_ascii=False,
                    allow_nan=False,
                )
            )
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, ImportError) as exc:
        print(f"ssm_pair: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
