"""One UTF-8 source and its 1,024 little-endian float32 BGE-M3 CLS coordinates.

pack preserves source bytes explicitly. The checksum detects damage but cannot
establish that an offline vector was computed from the supplied text. Compact
pack keeps the source exact and rounds the vector. Armor is printable binary
transport. Describe generates an unverified caption from a bare vector.
"""

import argparse
import base64
import hashlib
import lzma
import struct
import sys
import zlib
from contextlib import ExitStack
from pathlib import Path
from zipfile import BadZipFile

import numpy as np
import vector_codec as rbf

WIDTH = 1024
FRAME_BYTES = 4 * WIDTH
MAX_TEXT = 1 << 20
MAX_RBF = 8192
MAGIC = b"SSM1"
HEADER = struct.Struct("<4sBII")  # magic, compact, source bytes, compressed bytes
PEAK = struct.Struct("<f")
TAG = 32
LIMIT = 32767
CAPACITY = FRAME_BYTES - HEADER.size - TAG - PEAK.size - 2 * WIDTH
MAX_PACKET = MAX_TEXT + 65536 + MAX_RBF
PREFIX = "RBF1:"


def _check(vector):
    row = np.asarray(vector)
    if (
        row.shape != (WIDTH,)
        or row.dtype != np.dtype("<f4")
        or not np.isfinite(row).all()
    ):
        raise ValueError("expected 1024 finite little-endian float32 coordinates")
    return row


def _exact(payload):
    # Verify the declared shape and mode before invoking the general matrix codec.
    hdr = rbf.canonical({"mode": "float", "shape": [1, WIDTH], "version": 1})
    if len(payload) > MAX_RBF or not payload.startswith(
        b"RBF1" + struct.pack("<I", len(hdr)) + hdr
    ):
        raise ValueError("expected one RBF1 float vector")
    try:
        return _check(rbf.decode(payload)[0])
    except lzma.LZMAError as exc:
        raise ValueError("corrupt vector") from exc


def armor(vector):
    """Canonical, printable, lossless vector transport with no source text."""
    return PREFIX + base64.b64encode(rbf.encode(_check(vector)[None])).decode("ascii")


def unarmor(text):
    if (
        not isinstance(text, str)
        or not text.startswith(PREFIX)
        or len(text) > 2 * MAX_RBF
    ):
        raise ValueError("expected RBF1 armor")
    payload = base64.b64decode(text[len(PREFIX) :], validate=True)
    if text != PREFIX + base64.b64encode(payload).decode("ascii"):
        raise ValueError("noncanonical armor")
    return _exact(payload)


def pack(text, vector, compact=False):
    """Return a lossless SSM1 frame or a fixed-size frame with quantized vector."""
    if not isinstance(text, str) or type(compact) is not bool:
        raise ValueError("expected Unicode text and a boolean compact flag")
    row = _check(vector)
    source = text.encode("utf-8")
    if len(source) > MAX_TEXT:
        raise ValueError("source exceeds 1 MiB")
    compressed = zlib.compress(source, level=9)
    body = HEADER.pack(MAGIC, compact, len(source), len(compressed)) + compressed
    if compact:
        if len(compressed) > CAPACITY:
            raise ValueError(
                f"compressed source exceeds {CAPACITY} bytes, use lossless mode"
            )
        peak = float(np.abs(row).max())
        # Compute ratios in binary64 to handle subnormal and large float32 values.
        q = np.rint(row.astype(float) / (peak or 1) * LIMIT).astype("<i2")
        body += PEAK.pack(peak) + q.tobytes() + bytes(CAPACITY - len(compressed))
    else:
        body += rbf.encode(row[None])
    return body + hashlib.sha256(body).digest()


def unpack(payload):
    """Restore text directly from the frame and decode its vector offline."""
    if (
        not isinstance(payload, bytes)
        or not HEADER.size + TAG <= len(payload) <= MAX_PACKET
    ):
        raise ValueError("invalid SSM1 frame size")
    body = payload[:-TAG]
    if hashlib.sha256(body).digest() != payload[-TAG:]:
        raise ValueError("damaged SSM1 frame")
    magic, compact, size, compressed_size = HEADER.unpack_from(body)
    start = HEADER.size + compressed_size
    if (
        magic != MAGIC
        or compact > 1
        or size > MAX_TEXT
        or start >= len(body)
        or (compact and (compressed_size > CAPACITY or len(payload) != FRAME_BYTES))
    ):
        raise ValueError("invalid SSM1 header")
    reader = zlib.decompressobj()
    try:
        source = reader.decompress(body[HEADER.size : start], size + 1)
    except zlib.error as exc:
        raise ValueError("damaged source") from exc
    if not reader.eof or reader.unused_data or len(source) != size:
        raise ValueError("invalid source length")
    text = source.decode("utf-8")
    if not compact:
        return text, _exact(body[start:])
    peak = PEAK.unpack_from(body, start)[0]
    start += PEAK.size
    q = np.frombuffer(body, "<i2", count=WIDTH, offset=start).astype(float)
    if (
        not np.isfinite(peak)
        or np.signbit(peak)
        or np.abs(q).max() != (LIMIT if peak else 0)
        or any(body[start + 2 * WIDTH :])
    ):
        raise ValueError("invalid compact vector or padding")
    return text, _check((q / LIMIT * peak).astype("<f4"))


def _read(path, limit):
    with path.open("rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"{path} exceeds {limit} bytes")
    return raw


def _raw(path):
    return _check(np.frombuffer(_read(path, FRAME_BYTES), "<f4"))


def _live(text):
    from ssm_text import cloudflare

    rows = np.asarray(cloudflare([text]))
    if rows.shape != (1, WIDTH) or rows.dtype.kind not in "fi":
        raise ValueError("expected one BGE-M3 vector")
    return _check(rows[0].astype("<f4"))


def _write(outputs):
    # Open every output exclusively before writing. Undo partial outputs on failure.
    created = []
    try:
        with ExitStack() as stack:
            handles = []
            for path, data in outputs:
                handle = stack.enter_context(path.open("xb"))
                created.append(path)
                handles.append((handle, data))
            for handle, data in handles:
                handle.write(data)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="command", required=True)
    for name, description in [
        ("pack", "source UTF-8 to SSM1 packet"),
        ("unpack", "SSM1 packet to UTF-8 and float32"),
        ("armor", "float32 to printable RBF1"),
        ("unarmor", "printable RBF1 to float32"),
        ("embed", "UTF-8 to float32 via Workers AI"),
        ("describe", "float32 to an unverified neural caption"),
    ]:
        sub = commands.add_parser(name, help=description, allow_abbrev=False)
        sub.add_argument("src", type=Path)
        sub.add_argument("dst", type=Path)
        if name in ("pack", "embed"):
            group = sub.add_mutually_exclusive_group(required=True)
            group.add_argument(
                "--cloudflare",
                action="store_true",
                help="Send the source to Cloudflare @cf/baai/bge-m3 (CLS).",
            )
            if name == "pack":
                group.add_argument(
                    "--embedding",
                    type=Path,
                    help="Supplied raw little-endian float32 row",
                )
                sub.add_argument(
                    "--compact",
                    action="store_true",
                    help="Keep exact text and quantize the vector into a 4096-byte packet.",
                )
        elif name == "unpack":
            sub.add_argument("vector_out", type=Path)
        elif name == "describe":
            sub.add_argument("--weights", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        if a.dst.exists():
            raise FileExistsError(f"output exists: {a.dst}")
        if a.command in ("pack", "embed"):
            text = _read(a.src, MAX_TEXT).decode("utf-8")
            row = _live(text) if a.cloudflare else _raw(a.embedding)
            data = row.tobytes() if a.command == "embed" else pack(text, row, a.compact)
        elif a.command == "unpack":
            frame = _read(a.src, MAX_PACKET)
            text, row = unpack(frame)
            _write([(a.dst, text.encode("utf-8")), (a.vector_out, row.tobytes())])
            if HEADER.unpack_from(frame)[1]:
                print("Compact frame. Source exact, vector quantized.", file=sys.stderr)
            return 0
        elif a.command == "armor":
            data = armor(_raw(a.src)).encode("ascii")
        elif a.command == "unarmor":
            data = unarmor(_read(a.src, MAX_RBF * 2).decode("ascii")).tobytes()
        else:
            from q54_decoder import decode

            data = decode(a.weights, _raw(a.src)[None])[0].encode("utf-8")
            print(
                "Unverified neural caption. No source text was supplied.",
                file=sys.stderr,
            )
        _write([(a.dst, data)])
    except (
        ValueError,
        OSError,
        TypeError,
        ImportError,
        RuntimeError,
        KeyError,
        BadZipFile,
    ) as exc:
        print(f"ssm_codec: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
