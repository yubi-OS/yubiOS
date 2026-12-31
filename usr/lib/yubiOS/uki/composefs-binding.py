#!/usr/bin/python3 -I
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Check the primary composefs identity in a yubiOS UKI. Signature checks are separate."""

import fcntl
import os
from pathlib import Path
import re
import struct
import sys


def cmdline_digests(line):
    # Main UKIs put V1 first, followed by a distinct bare compatibility
    # digest. bootc tries them in order. Reject a reversed or ambiguous pair.
    values = {}
    for word in line.split():
        if word == "--":
            break
        if "composefs" in word and any(c in word for c in ("'", '"', "\\")):
            raise ValueError("ambiguous composefs argument")
        key, _, value = word.partition("=")
        if key == "composefs.digest":
            kind, _, value = value.partition(":")
            if kind not in ("v1-sha512-12", "v2-sha512-12"):
                raise ValueError("unsupported composefs format or optional verity")
            version = kind[:2]
        elif key == "composefs":
            version = "v2"
        else:
            continue
        if version in values or not re.fullmatch(r"[0-9a-f]{128}", value):
            raise ValueError("duplicate, malformed or optional composefs digest")
        values[version] = value
    if not values:
        raise ValueError("missing composefs digest")
    if "v1" in values and next(iter(values)) != "v1":
        raise ValueError("unexpected composefs digest order")
    return values


def uki_digests(path):
    # Read VirtualSize bytes, never the raw alignment padding or strings in
    # another section. The main images use a single profile on x64 and AA64.
    with open(path, "rb") as stream:
        size = os.fstat(stream.fileno()).st_size

        def read(offset, length):
            if offset + length > size:
                raise ValueError("truncated UKI")
            stream.seek(offset)
            return stream.read(length)

        if read(0, 2) != b"MZ":
            raise ValueError("missing DOS header")
        pe, = struct.unpack("<I", read(60, 4))
        sig, machine, count, optional = struct.unpack("<4sHH12xH", read(pe, 22))
        if (sig != b"PE\0\0" or machine not in (0x8664, 0xAA64) or
                not 0 < count <= 96 or optional < 112 or read(pe + 24, 2) != b"\x0b\x02"):
            raise ValueError("invalid PE32+ header")
        table = pe + 24 + optional
        sections = {}
        for i in range(count):
            name, length, raw, offset = struct.unpack("<8sI4xII", read(table + 40 * i, 24))
            name = name.rstrip(b"\0")
            if name == b".profile":
                raise ValueError("multiple UKI profiles unsupported")
            if name not in (b".cmdline", b".linux", b".initrd"):
                continue
            if (name in sections or not 0 < length <= raw or
                    offset < table + 40 * count or offset + raw > size):
                raise ValueError(f"duplicate or invalid {name!r} section")
            sections[name] = offset, length
        if len(sections) != 3:
            raise ValueError("need .linux, .initrd and .cmdline in sealed UKI")
        offset, length = sections[b".cmdline"]
        if length > 65536:
            raise ValueError("oversized .cmdline")
        data = read(offset, length).rstrip(b"\0")
        if b"\0" in data:
            raise ValueError("ambiguous .cmdline")
        return cmdline_digests(data.decode())


def measured_digest(image):
    # linux/fsverity.h FS_IOC_MEASURE_VERITY, identical on x86_64 and arm64.
    # The images/<digest> link normally points into the composefs object store.
    buf = bytearray(struct.pack("=HH64x", 0, 64))
    with open(image, "rb") as stream:
        fcntl.ioctl(stream, 0xC0046686, buf)
    if struct.unpack_from("=HH", buf) != (2, 64):  # FS_VERITY_HASH_ALG_SHA512
        raise ValueError("expected enabled SHA-512 fs-verity")
    return buf[4:].hex()


def main(args):
    if len(args) == 2 and args[0] == "cmdline":
        print(next(iter(cmdline_digests(Path(args[1]).read_text()).values())))
        return
    if len(args) == 4 and args[0] == "pair":
        _, v1, v2, uki = args
        if v1 == v2 or uki_digests(uki) != {"v1": v1, "v2": v2}:
            raise ValueError(f"{uki} .cmdline does not bind the expected V1/V2 pair")
        return
    expected, uki, *repo = args
    if not re.fullmatch(r"[0-9a-f]{128}", expected) or len(repo) > 1:
        raise ValueError("expected one full composefs SHA-512 digest")
    if next(iter(uki_digests(uki).values())) != expected:
        raise ValueError(f"{uki} .cmdline does not bind {expected}")
    if repo and measured_digest(Path(repo[0]) / "images" / expected) != expected:
        raise ValueError(f"fs-verity measurement differs from {expected}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ValueError, OSError, struct.error) as exc:
        sys.exit(f"UKI binding check failed: {exc}")
