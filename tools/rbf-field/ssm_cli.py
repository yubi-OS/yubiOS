"""Offline, single-observation SSM reader. Each command accepts one JSON object.

    python tools/rbf-field/ssm_cli.py keys events.json
    python tools/rbf-field/ssm_cli.py propose query.json --weights reader.npz
    python tools/rbf-field/ssm_cli.py acquire batch.json --weights reader.npz
    python tools/rbf-field/ssm_cli.py verify sourced.json --weights reader.npz
    python tools/rbf-field/ssm_cli.py readback return.json --weights reader.npz

Default proposals use balanced nearest and readback uses the corrected passive
reader. Pass --experimental-selector to use the Q52 proposal and queue.
Use "-" for stdin. Start with {"events":[["Aya","helped","Bea"]]} and optionally
"key_verbs":["assisted"]. Each verb must work unchanged in past and passive.
The event order defines the bank. Slot 2*i is left acting on right, 2*i+1
the reverse. Embed the 20 strings per event returned by keys in that order.

For propose, add "bank" [N,20,1024] and "vector" [1024], raw BGE-M3 CLS floats.
The candidate is a hypothesis. For verify, add an independent EV02 source record
under "evidence", bound to the SHA-256 of the raw little-endian float32 vector.
An example record for a positive source is

    {"source":"record-1","vector_sha256":"…","claims":[{"event":"Report",
      "actor":"Aya","verb":"helped","patient":"Bea","negative":false}]}

Only "verified" returns text. The source must be trusted externally. A matching
digest binds a row but does not authenticate the source. For readback, supply
just the original events and bank and a new vector embedding the emitted text.
Compare the returned slot with the verified slot outside the receiver.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np


class NearestReader:
    """Use nearest margins and the supplied priority order. Keep passive readback."""

    def __init__(self, reader):
        self.readback = reader.readback
        self._inputs = reader._inputs

    @staticmethod
    def _nearest(x, bank):
        from q52_model import bank_inputs, slots
        from scipy.special import expit

        f = bank_inputs(x, bank)
        margin = f["base"]
        s = slots(f, margin)
        # Same bounded nearest score used by the study for uncertain queries.
        c = np.where(s < 0, 0, expit(np.minimum(350 * abs(margin), 2)))
        return s, margin, c

    def propose(self, x, bank):
        s, m, c = self._nearest(*self._inputs(x, bank))
        return {
            "slot": int(s[0]),
            "reader": "abstain" if s[0] < 0 else "nearest",
            "margin": float(m[0]),
            "confidence": float(c[0]),
        }

    def acquire(self, vectors, bank, budget, fallback=None):
        from q52_model import schedule, unit

        x = unit(vectors)
        if (
            x.ndim != 2
            or not len(x)
            or x.shape[1] != 1024
            or type(budget) is not int
            or not 0 <= budget <= len(x)
        ):
            raise ValueError("invalid query collection or budget")
        rank = np.arange(len(x)) if fallback is None else np.asarray(fallback)
        if (
            rank.shape != (len(x),)
            or rank.dtype.kind not in "fiu"
            or not np.isfinite(rank).all()
            or len(np.unique(rank)) != len(x)
        ):
            raise ValueError("expected one distinct priority rank per row")
        s, _, c = self._nearest(x, unit(bank))
        return {
            "checks": schedule(rank, s, range(len(x)), budget),
            "slots": s.tolist(),
            "switched": [False] * len(x),
            "confidence": c.tolist(),
        }


def add_selector_flag(parser):
    parser.add_argument(
        "--experimental-selector",
        action="store_true",
        help="Use the experimental Q52 proposal and acquisition policy instead of balanced nearest.",
    )


def load_reader(args):
    from q52_model import Reader

    reader = Reader(args.weights)
    return reader if args.experimental_selector else NearestReader(reader)


def _events(request):
    rows = request.get("events")
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a nonempty events array")
    verbs = request.get("key_verbs")
    if "key_verbs" in request and (
        not isinstance(verbs, list) or len(verbs) != len(rows)
    ):
        raise ValueError("one key verb per event required")
    seen = set()
    key_seen = set()
    keys = []
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError("each event needs two names and a verb")
        a, v, b = row
        w = v if verbs is None else verbs[i]
        for s in (a, v, b, w):
            if (
                not isinstance(s, str)
                or s.strip() != s
                or not re.fullmatch(r"[\w][\w '-]{0,79}", s)
            ):
                raise ValueError("invalid name or verb")
        pair = frozenset((a.casefold(), b.casefold()))
        if (
            len(pair) != 2
            or (pair, v.casefold()) in seen
            or (pair, w.casefold()) in key_seen
        ):
            raise ValueError("ambiguous event or reference")
        seen.add((pair, v.casefold()))
        key_seen.add((pair, w.casefold()))
        keys.append((a, w, b))
    return rows, keys


def _vectors(value, shape):
    array = np.asarray(value)
    if array.shape != shape or array.dtype.kind not in "fiu":
        raise ValueError(f"expected numeric shape {shape}")
    with np.errstate(over="ignore"):
        x = array.astype("<f4")
    if not np.isfinite(x).all() or not x.any(axis=-1).all():
        raise ValueError("expected finite nonzero vectors")
    return x


def _verify(x, evidence, triple):
    from semantic_packet import pack, unpack

    if evidence is None:
        return {"status": "missing"}
    if not isinstance(evidence, dict):
        return {"status": "invalid"}
    try:
        row, record, _ = unpack(pack(x, evidence))
    except (ValueError, TypeError, KeyError) as exc:
        return {"status": "conflict" if str(exc) == "conflict" else "invalid"}
    if row.tobytes() != x.tobytes() or record != evidence:
        return {"status": "invalid"}
    claims = record["claims"]
    if not claims:
        return {"status": "unknown"}
    if len(claims) != 1:
        return {"status": "conflict"}
    a, v, b = triple
    if claims[0] != {
        "event": "Report",
        "actor": a,
        "verb": v,
        "patient": b,
        "negative": False,
    }:
        return {"status": "no"}
    return {
        "status": "verified",
        "source": record["source"],
        "text": f"Report — {b} was {v} by {a}.",
    }


def run(mode, request, reader=None):
    """The reader receives only the single embedding and its frozen key bank."""
    allowed = {"events", "key_verbs"}
    if mode not in ("keys", "propose", "verify", "readback", "acquire"):
        raise ValueError("invalid mode")
    if mode != "keys":
        allowed.update(("vector", "bank"))
    if mode == "acquire":
        allowed.remove("vector")
        allowed.update(("vectors", "budget", "fallback"))
    if mode == "verify":
        allowed.add("evidence")
    if not isinstance(request, dict) or not set(request) <= allowed:
        raise ValueError(f"unexpected fields for {mode}")
    events, refs = _events(request)
    if mode == "keys":
        from q50_data import keys

        return [keys(*ref) for ref in refs]
    if mode == "acquire":
        rows = request.get("vectors")
        if not isinstance(rows, list) or not rows:
            raise ValueError("expected vectors")
        return reader.acquire(
            _vectors(rows, (len(rows), 1024)),
            _vectors(request.get("bank"), (len(events), 20, 1024)),
            request.get("budget"),
            request.get("fallback"),
        )
    x = _vectors(request.get("vector"), (1024,))
    k = _vectors(request.get("bank"), (len(events), 20, 1024))
    if mode == "readback":
        result = {"slot": reader.readback(x, k), "status": "readback"}
    else:
        # Keep the raw source row intact even if the reader normalizes in place.
        decision = reader.propose(x.copy(), k)
        result = {
            "slot": decision["slot"],
            "reader": decision["reader"],
            "confidence": float(decision["confidence"]),
            "margin": float(decision["margin"]),
            "status": "unverified",
            "vector_sha256": hashlib.sha256(x.tobytes()).hexdigest(),
        }
    slot = result["slot"]
    if (
        isinstance(slot, bool)
        or not isinstance(slot, (int, np.integer))
        or not -1 <= slot < 2 * len(events)
    ):
        raise ValueError("invalid reader slot")
    result["slot"] = int(slot)
    if slot == -1:
        result["status"] = "abstain"
        return result
    row = events[slot // 2]
    triple = row[::-1] if slot % 2 else row
    if mode == "verify":
        result.update(_verify(x, request.get("evidence"), triple))
    else:
        result["candidate"] = triple
    return result


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "mode", choices=("keys", "propose", "verify", "readback", "acquire")
    )
    parser.add_argument("input", nargs="?", default="-")
    parser.add_argument("--weights", type=Path)
    add_selector_flag(parser)
    args = parser.parse_args(argv)
    if args.mode != "keys" and not args.weights:
        parser.error("--weights is required for inference")
    try:
        text = (
            sys.stdin.read()
            if args.input == "-"
            else Path(args.input).read_text(encoding="utf-8")
        )
        request = json.loads(text, object_pairs_hook=_unique)
        reader = None
        if args.mode != "keys":
            reader = load_reader(args)
        print(
            json.dumps(
                run(args.mode, request, reader), ensure_ascii=False, allow_nan=False
            )
        )
    except (ValueError, OverflowError, OSError) as exc:
        print(json.dumps({"status": "error", "reason": str(exc)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
