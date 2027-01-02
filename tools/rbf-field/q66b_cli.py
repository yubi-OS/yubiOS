"""Offline Q66b experiment. SSM's default readers stay unchanged.

python q66b_cli.py source report.txt --anchor 2031-02-01
python q66b_cli.py decode dated.f32 --weights kit [--cache captions.json]

Only source mode accepts a reference clock and speaker metadata. Decode
expects one dated BGE-M3 CLS observation. Omit the cache to list proposals
before obtaining feedback. A day-of-month prediction cannot qualify a fact.
"""

import argparse
import json
from pathlib import Path
from zipfile import BadZipFile

import q66b_reader as reader
from q66_source import asserted


def source(text, *, anchor=None, author=None, recipient=None):
    trace = reader.extract(text, anchor=anchor, author=author, recipient=recipient)
    frames = asserted(trace)
    captions = [reader.encode(f) for f in frames]
    returned = [reader.decode(s) for s in captions]
    if returned != frames:
        raise ValueError("canonical readback mismatch")
    return {**trace, "captions": captions, "readback": returned, "verified": False}


class DatedOffers:
    """Plug the learned quantity into the 29-option generator before lookup."""

    def __init__(self, weights):
        from q55b_generate import Generator
        from q63_predicate import AllVerbs
        from q66b_quantity import Dated

        self.wide = AllVerbs(Generator(weights))
        self.head = Dated()

    def propose(self, row):
        return self.head.propose(self.wide, row)


def decode(path, weights, cache=None):
    import ssm
    import ssm_codec
    import torch

    row = ssm_codec._raw(path)
    ssm._vectors(row[None, :], 1)
    torch.set_num_threads(1)
    generator = DatedOffers(weights)
    feedback = ssm.Embeddings(cache, False) if cache is not None else None
    selector = ssm._selector("q65e", weights) if feedback is not None else None
    out = ssm.decode(row, generator, feedback, selector=selector)
    estimates = generator.head.read(row)
    return {
        **out,
        "verified": False,
        "qualified_day_supported": False,
        "diagnostics": {
            "count": estimates["count"][0],
            "day_of_month": estimates["day"][0],
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_subparsers(required=True, dest="mode")
    text = modes.add_parser(
        "source", help="Read UTF-8 text and reparse asserted captions"
    )
    text.add_argument("report", type=Path)
    text.add_argument("--anchor", help="local ISO document date")
    text.add_argument("--author")
    text.add_argument("--recipient")
    bare = modes.add_parser(
        "decode",
        help="Propose or select from one 1024-coordinate little-endian float32 vector",
    )
    bare.add_argument("vector", type=Path)
    bare.add_argument(
        "--weights", type=Path, required=True, help="installed standard SSM kit"
    )
    bare.add_argument(
        "--cache",
        type=Path,
        help="offline JSON caption list with same-stem .f32 matrix, enables Q65e selection",
    )
    args = parser.parse_args(argv)
    try:
        if args.mode == "source":
            result = source(
                args.report.read_bytes().decode("utf-8"),
                anchor=args.anchor,
                author=args.author,
                recipient=args.recipient,
            )
        else:
            result = decode(args.vector, args.weights, args.cache)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        ImportError,
        RuntimeError,
        BadZipFile,
    ) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
