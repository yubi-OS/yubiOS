"""Q66c event-specific research reader. One query, optional inventory screen, no default changes."""

import argparse
import json
from pathlib import Path

import q66b_reader
import q66c_scope
import ssm
import ssm_codec
from q66_source import asserted
from q66c_event import Event
from q66c_inventory import evidence


def source(text, *, anchor=None, author=None, recipient=None):
    trace = q66c_scope.extract(text, anchor=anchor, author=author, recipient=recipient)
    events = asserted(trace)
    captions = [q66b_reader.encode(f) for f in events]
    received = [q66b_reader.decode(t) for t in captions]
    if events != received:
        raise ValueError("source return drift")
    return {**trace, "captions": captions, "readback": received, "verified": False}


def decode(path, weights, cache=None, inventory=False):
    row = ssm_codec._raw(path)
    ssm._vectors(row[None, :], 1)
    policy = "inventory" if inventory else "no_filter"
    support = evidence(weights, row[None, :])
    meta = {
        "filter": policy,
        "support": support,
        "verified": False,
        "qualified_day_supported": False,
    }
    if not support["passes"][policy][0]:
        return {
            **meta,
            "route": "defer",
            "reason": "insufficient inventory support"
            if support["passes"]["no_filter"][0]
            else "no event route",
            "options": [],
            "selected": None,
        }
    generator = Event(weights)
    embeddings = ssm.Embeddings(cache, False) if cache else None
    selector = ssm._selector("q65e", weights) if cache else None
    out = ssm.decode(row, generator, embeddings, selector=selector)
    return {**out, **meta, "quantity": generator.details(row)}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = p.add_subparsers(dest="mode", required=True)
    s = sub.add_parser("source")
    s.add_argument("path", type=Path)
    for field in ("anchor", "author", "recipient"):
        s.add_argument("--" + field)
    d = sub.add_parser("decode")
    d.add_argument("path", type=Path)
    d.add_argument("--weights", type=Path, required=True)
    d.add_argument("--cache", type=Path)
    d.add_argument(
        "--inventory",
        action="store_true",
        help="Experimental rejection rule. May discard familiar events.",
    )
    args = p.parse_args(argv)
    try:
        if args.mode == "source":
            out = source(
                args.path.read_bytes().decode(),
                anchor=args.anchor,
                author=args.author,
                recipient=args.recipient,
            )
        else:
            out = decode(args.path, args.weights, args.cache, args.inventory)
        print(json.dumps(out, allow_nan=False, ensure_ascii=False))
    except (ValueError, OSError, KeyError, RuntimeError) as err:
        p.error(str(err))


if __name__ == "__main__":
    main()
