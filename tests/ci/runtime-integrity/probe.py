# SPDX-License-Identifier: LGPL-2.1-or-later
"""Kernel errno checks for the isolated ADR-035 guest."""
import errno
import fcntl
from pathlib import Path
import struct
import subprocess
import sys


def seal(path):
    # FS_IOC_ENABLE_VERITY, version 1, SHA-256, 4 KiB blocks, no salt.
    with path.open("rb") as fd:
        try:
            fcntl.ioctl(fd, 0x40806685, struct.pack("IIII112x", 1, 1, 4096, 0))
        except OSError as exc:
            if exc.errno != errno.EEXIST:
                raise


def measure(path):
    with path.open("rb") as fd:
        buf = bytearray(struct.pack("HH", 0, 64) + bytes(64))
        fcntl.ioctl(fd, 0xC0046686, buf, True)  # FS_IOC_MEASURE_VERITY
        alg, length = struct.unpack_from("HH", buf)
        if (alg, length) != (1, 32):
            raise SystemExit(f"Bad fs-verity measurement for {path}")
        return buf[4:36].hex()


def replace_object():
    # Substitute a different verity-enabled file at the original digest path.
    # Keep both the executable format and the sealed metadata intact.
    (obj,) = Path("/ci/objects").glob("*/*")
    expected = obj.parent.name + obj.name
    if measure(obj) != expected:
        raise SystemExit("Wrong control object")
    data = bytearray(obj.read_bytes())
    data[-1] ^= 1
    replacement = Path("/ci/changed")
    replacement.write_bytes(data)
    seal(replacement)
    actual = measure(replacement)
    if actual == expected:
        raise SystemExit("Backing digest did not change")
    replacement.replace(obj)
    print(f"OMN211 object={expected} substituted={actual}")


def expect_errno(operation, expected):
    try:
        operation()
    except OSError as exc:
        if exc.errno == expected:
            print("OMN211 errno=" + errno.errorcode[expected])
            return
        raise
    raise SystemExit(f"Expected errno {expected}, operation succeeded")


match sys.argv[1]:
    case "seal" | "metadata":
        meta = Path("/ci/meta")
        if sys.argv[1] == "seal":
            seal(meta)
            (obj,) = Path("/ci/objects").glob("*/*")
            seal(obj)
        digest = measure(meta)
        if digest != Path("/ci/expected").read_text().strip():
            raise SystemExit("composefs metadata does not match the original digest")
        print(f"OMN211 metadata={digest}")
    case "tamper":
        replace_object()
    case "write":
        expect_errno(lambda: Path("/usr/bin/yubios-tamper").touch(exist_ok=False), errno.EROFS)
    case "execute":
        # subprocess propagates the actual execve errno. A nonzero child exit,
        # signal, missing interpreter or permission denial cannot pass.
        expect_errno(lambda: subprocess.run(["/usr/bin/true"], check=True), errno.EIO)
    case _:
        raise SystemExit("Unknown probe")
