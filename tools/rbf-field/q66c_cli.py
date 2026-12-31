"""Experimental Q66c. No production default changes or network access."""

import argparse
import json
from pathlib import Path

import q66b_reader as literal
import q66c_bind
from q53_data import load, sha
from q66_source import asserted
from q66c_panel import ROOT


def source(text, *, anchor=None, author=None, recipient=None):
    trace = q66c_bind.extract(text, anchor=anchor, author=author, recipient=recipient)
    events = asserted(trace)
    captions = [literal.encode(f) for f in events]
    back = [literal.decode(s) for s in captions]
    if back != events:
        raise ValueError("nonliteral return")
    return {**trace, "captions": captions, "readback": back, "verified": False}


def decode(path, weights, cache=None, filter_name="no_filter"):
    import ssm
    import ssm_codec
    from q66c_switch import Switch
    from q66c_unknown import SEAL, accept, support

    row = ssm_codec._raw(path)
    ssm._vectors(row[None, :], 1)
    gen = Switch(weights)
    if sha(ROOT / "unknown.json") != SEAL:
        raise ValueError("threshold drift")
    rules = load(ROOT / "unknown.json")["rules"]
    if filter_name not in rules:
        raise ValueError("unrecognized support rule")
    evidence = support(gen.base, row)
    meta = {
        "verified": False,
        "qualified_day_supported": False,
        "filter": filter_name,
        "support": evidence,
    }
    if not accept(evidence, rules[filter_name]["thresholds"]):
        return {
            **meta,
            "route": "defer",
            "reason": "low support" if evidence[0] else "non-event route",
            "options": [],
            "selected": None,
        }
    chosen, probs = gen.read(row)
    keys = ssm.Embeddings(cache, False) if cache else None
    selector = ssm._selector("q65e", weights) if cache else None
    return {
        **ssm.decode(row, gen, keys, selector=selector),
        **meta,
        "count": chosen,
        "switch_scores": probs,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = p.add_subparsers(required=True, dest="mode")
    s = modes.add_parser("source")
    s.add_argument("path", type=Path)
    for name in ("anchor", "author", "recipient"):
        s.add_argument("--" + name)
    d = modes.add_parser("decode")
    d.add_argument("path", type=Path)
    d.add_argument("--weights", required=True, type=Path)
    d.add_argument("--cache", type=Path)
    d.add_argument(
        "--filter",
        choices=list(load(ROOT / "unknown.json")["rules"]),
        default="no_filter",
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
            out = decode(args.path, args.weights, args.cache, args.filter)
        print(json.dumps(out, allow_nan=False, ensure_ascii=False))
    except (ValueError, OSError, KeyError, RuntimeError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
