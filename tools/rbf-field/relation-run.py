"""Q41. Freeze blind outputs or inspect a single advisory decision."""

import argparse
import importlib
import json
from pathlib import Path

import numpy as np
import relations as r
from relations import data


def pooled(reader, x, names, anchors):
    near, guess, u, s = reader.pooled.infer(x, names, anchors)
    gain = reader.gain(u)
    return dict(cosine=near, pooled=guess, gain=gain, ask=bool(gain > r.COST)), s


def one(reader, text, x, names, anchors):
    # The decision to request a source is locked before binding or substitution.
    pre, _ = pooled(reader, x, names, anchors)
    pair = r.bind(text, names)
    _, identified, _, _ = reader.pooled.infer(x, names, anchors, pair)
    triples, scores, m = reader.source.infer(text, pair, reader.bank)
    # All arms are evaluated. Only the selected arm enters adaptive.
    chosen = triples["combined"] if pre["ask"] else pre["pooled"]
    return dict(
        source_sha256=data.digest(text.encode()),
        gain=round(pre["gain"], 9),
        ask=pre["ask"],
        verb=r.VERBS[r.best(scores)] if r.best(scores) is not None else None,
        margin=round(float(m["combined"]), 9),
        arms=dict(
            cosine=pre["cosine"],
            pooled=pre["pooled"],
            identified=identified,
            **triples,
            adaptive=chosen
        ),
    )


def freeze(reader, split):
    texts, x, names, anchors = r.inputs(split)
    return [
        one(reader, text, q, names, anchors) for text, q in zip(texts, x, strict=True)
    ]


def candidates(values):
    return [
        [r.VERBS[i], round(float(values[i]), 6)]
        for i in np.argsort(-values, kind="stable")[:3]
    ]


def render(triple):
    if not triple:
        return None
    from grounded import action

    return action(*triple)[0]


def review(reader, x, names, anchors, source=None, bank=None):
    before, prior = pooled(reader, x, names, anchors)
    result = dict(
        status="needs_review",
        verified=False,
        prior=before,
        price=r.COST,
        pooled_verbs=candidates(prior),
        suggestion=before["pooled"],
    )
    if before["ask"]:
        result.update(status="request_source", suggestion=None)
    if source is not None:
        try:
            pair = r.bind(source, names)
        except ValueError as e:
            result.update(status="abstain", reason=str(e), suggestion=None)
            return result
        result.update(assess(reader, source, pair, bank), requested=before["ask"])
    result["proposed_text"] = render(result["suggestion"])
    return result


def assess(reader, text, pair, bank):
    rows, scores, m = reader.source.infer(text, pair, bank)
    agree = rows["marker"] is not None and rows["marker"] == rows["combined"]
    return dict(
        status="needs_review" if agree else "defer",
        verified=False,
        source_sha256=data.digest(text.encode()),
        slots=pair,
        source_verbs=candidates(scores),
        direction_margin=float(m["combined"]),
        marker_only=rows["marker"],
        combined=rows["combined"],
        agreement=agree,
        suggestion=rows["combined"] if agree else None,
    )


def source_only(reader, text, names, folder):
    pair = r.bind(text, names)
    strings = list(r.probes(text, pair))
    bank = dict(zip(strings, r.read_bank(folder, "input", strings), strict=True))
    result = assess(reader, text, pair, bank)
    result["proposed_text"] = render(result["suggestion"])
    return result


def request(text, names):
    # One ordered receipt for custom inputs. The caller explicitly supplies the source.
    names = r.roster(names)
    pair = r.bind(text, names)
    return [text] + data.anchors(names) + list(r.probes(text, pair))


def custom(reader, q, folder):
    names = r.roster(q["names"])
    if set(q) == {"names", "text"}:
        strings = request(q["text"], names)
        x = r.read_bank(folder, "input", strings)
        return review(
            reader, x[0], names, x[1:-2], strings[0], dict(zip(strings[-2:], x[-2:]))
        )
    if set(q) == {"names", "vector"}:
        anchors = r.read_bank(folder, "input", data.anchors(names))
        return review(reader, r.vector(q["vector"]), names, anchors)
    raise ValueError("supply names with text or vector only")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    sub.add_parser("freeze").add_argument("destination", type=Path)
    demo = sub.add_parser("demo")
    demo.add_argument("panel", choices=("q40", "test", "transfer"))
    demo.add_argument("index", type=int)
    demo.add_argument("--source", action="store_true")
    prep = sub.add_parser("prepare")
    prep.add_argument("request", type=Path)
    prep.add_argument("--markers-only", action="store_true")
    infer = sub.add_parser("infer")
    infer.add_argument("request", type=Path)
    infer.add_argument("folder", type=Path)
    infer.add_argument("--markers-only", action="store_true")
    args = p.parse_args()
    try:
        if args.mode in ("prepare", "infer"):
            q = data.read(args.request)
            if not isinstance(q, dict):
                raise ValueError("expected request object")
            if args.markers_only and set(q) != {"names", "text"}:
                raise ValueError("marker path requires names and text")
        if args.mode == "prepare":
            if set(q) == {"names", "text"}:
                result = (
                    list(r.probes(q["text"], r.bind(q["text"], q["names"])))
                    if args.markers_only
                    else request(q["text"], q["names"])
                )
            elif set(q) == {"names", "vector"}:
                r.vector(q["vector"])
                result = data.anchors(r.roster(q["names"]))
            else:
                raise ValueError("expected names and exactly one input")
        else:
            reader = r.Reader()
            if args.mode == "freeze":
                data.save(
                    args.destination, {k: freeze(reader, k) for k in ("test", "q40")}
                )
                return
            if args.mode == "infer":
                result = (
                    source_only(reader, q["text"], q["names"], args.folder)
                    if args.markers_only
                    else custom(reader, q, args.folder)
                )
            else:
                bank = reader.bank
                if args.panel == "transfer":
                    t = importlib.import_module("relation-transfer")
                    texts, x, anchors, bank = t.inputs()
                    names = t.NAMES
                else:
                    texts, x, names, anchors = r.inputs(args.panel)
                if not 0 <= args.index < len(texts):
                    raise ValueError("query index out of range")
                source = texts[args.index] if args.source else None
                result = review(reader, x[args.index], names, anchors, source, bank)
                if source:
                    result["observed"] = source
        print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, IndexError, KeyError, TypeError, OSError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
