#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Deterministically inject /firmware/optee and /reserved-memory/optee@30000000
into Rockchip Linux .dtb blobs for signed UKI .dtbauto embedding.

Preserves existing /firmware children (e.g. RK3588 arm,scmi-smc) and existing
/reserved-memory children (e.g. RK3588 shmem@10f000), all phandles, memreserve
entries, boot_cpuid_phys, and root compatible strings. Idempotent across re-runs.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

FDT_MAGIC = 0xD00DFEED
FDT_BEGIN_NODE = 0x00000001
FDT_END_NODE = 0x00000002
FDT_PROP = 0x00000003
FDT_NOP = 0x00000004
FDT_END = 0x00000009

OPTEE_TZDRAM_REG = struct.pack(">IIII", 0x00000000, 0x30000000, 0x00000000, 0x02400000)


def _align4(n: int) -> int:
    return (n + 3) & ~3


class Node:
    __slots__ = ("name", "props", "children")

    def __init__(self, name: str) -> None:
        self.name = name
        self.props: list[tuple[str, bytes]] = []
        self.children: list[Node] = []

    def get_prop(self, key: str) -> bytes | None:
        for k, v in self.props:
            if k == key:
                return v
        return None

    def set_prop(self, key: str, val: bytes) -> None:
        for i, (k, _) in enumerate(self.props):
            if k == key:
                self.props[i] = (key, val)
                return
        self.props.append((key, val))

    def find_child(self, name: str) -> Node | None:
        for c in self.children:
            if c.name == name:
                return c
        return None

    def ensure_child(self, name: str) -> Node:
        c = self.find_child(name)
        if c is None:
            c = Node(name)
            self.children.append(c)
        return c


def parse_fdt(blob: bytes) -> tuple[Node, list[tuple[int, int]], int]:
    if len(blob) < 40:
        raise ValueError("DTB shorter than 40-byte FDT header")
    (
        magic,
        totalsize,
        off_dt_struct,
        off_dt_strings,
        off_mem_rsvmap,
        version,
        last_comp_version,
        boot_cpuid_phys,
        size_dt_strings,
        size_dt_struct,
    ) = struct.unpack_from(">10I", blob, 0)
    if magic != FDT_MAGIC:
        raise ValueError(f"Bad FDT magic: 0x{magic:08x}")
    if version < 16 or last_comp_version > 17:
        raise ValueError(f"Unsupported FDT version {version}/{last_comp_version}")
    if totalsize > len(blob):
        raise ValueError(f"Truncated DTB: totalsize={totalsize} > len={len(blob)}")

    rsvmap: list[tuple[int, int]] = []
    pos = off_mem_rsvmap
    while True:
        addr, size = struct.unpack_from(">QQ", blob, pos)
        pos += 16
        if addr == 0 and size == 0:
            break
        rsvmap.append((addr, size))

    strings = blob[off_dt_strings : off_dt_strings + size_dt_strings]

    def get_str(noff: int) -> str:
        end = strings.index(b"\x00", noff)
        return strings[noff:end].decode("ascii")

    stack: list[Node] = []
    root: Node | None = None
    p = off_dt_struct
    end_struct = off_dt_struct + size_dt_struct

    while p < end_struct:
        (tok,) = struct.unpack_from(">I", blob, p)
        p += 4
        if tok == FDT_BEGIN_NODE:
            nul = blob.index(b"\x00", p)
            name = blob[p:nul].decode("ascii")
            p = _align4(nul + 1)
            node = Node(name)
            if stack:
                stack[-1].children.append(node)
            else:
                root = node
            stack.append(node)
        elif tok == FDT_END_NODE:
            if not stack:
                raise ValueError("Unbalanced FDT_END_NODE")
            stack.pop()
        elif tok == FDT_PROP:
            plen, nameoff = struct.unpack_from(">II", blob, p)
            p += 8
            val = bytes(blob[p : p + plen])
            p = _align4(p + plen)
            if not stack:
                raise ValueError("FDT_PROP outside node")
            stack[-1].props.append((get_str(nameoff), val))
        elif tok == FDT_NOP:
            continue
        elif tok == FDT_END:
            break
        else:
            raise ValueError(f"Unknown FDT token 0x{tok:08x} at offset {p - 4}")

    if root is None or stack:
        raise ValueError("Malformed FDT structure tree")
    return root, rsvmap, boot_cpuid_phys


def serialize_fdt(root: Node, rsvmap: list[tuple[int, int]], boot_cpuid_phys: int) -> bytes:
    str_buf = bytearray()
    str_offsets: dict[str, int] = {}

    def intern_str(s: str) -> int:
        off = str_offsets.get(s)
        if off is not None:
            return off
        off = len(str_buf)
        str_buf.extend(s.encode("ascii") + b"\x00")
        str_offsets[s] = off
        return off

    struct_buf = bytearray()

    def emit_node(node: Node) -> None:
        struct_buf.extend(struct.pack(">I", FDT_BEGIN_NODE))
        raw_name = node.name.encode("ascii") + b"\x00"
        struct_buf.extend(raw_name)
        pad = _align4(len(raw_name)) - len(raw_name)
        if pad:
            struct_buf.extend(b"\x00" * pad)
        for k, v in node.props:
            noff = intern_str(k)
            struct_buf.extend(struct.pack(">III", FDT_PROP, len(v), noff))
            struct_buf.extend(v)
            vpad = _align4(len(v)) - len(v)
            if vpad:
                struct_buf.extend(b"\x00" * vpad)
        for child in node.children:
            emit_node(child)
        struct_buf.extend(struct.pack(">I", FDT_END_NODE))

    emit_node(root)
    struct_buf.extend(struct.pack(">I", FDT_END))

    rsv_buf = bytearray()
    for addr, size in rsvmap:
        rsv_buf.extend(struct.pack(">QQ", addr, size))
    rsv_buf.extend(struct.pack(">QQ", 0, 0))

    off_mem_rsvmap = 40  # 8-byte aligned (40 == 5 * 8)
    off_dt_struct = _align4(off_mem_rsvmap + len(rsv_buf))
    size_dt_struct = len(struct_buf)
    off_dt_strings = off_dt_struct + size_dt_struct
    size_dt_strings = len(str_buf)
    totalsize = _align4(off_dt_strings + size_dt_strings)
    tail_pad = totalsize - (off_dt_strings + size_dt_strings)

    header = struct.pack(
        ">10I",
        FDT_MAGIC,
        totalsize,
        off_dt_struct,
        off_dt_strings,
        off_mem_rsvmap,
        17,
        16,
        boot_cpuid_phys,
        size_dt_strings,
        size_dt_struct,
    )
    return bytes(header + rsv_buf + struct_buf + str_buf + (b"\x00" * tail_pad))


def inject_optee_nodes(root: Node) -> None:
    rsv = root.ensure_child("reserved-memory")
    if rsv.get_prop("#address-cells") is None:
        rsv.set_prop("#address-cells", struct.pack(">I", 2))
    if rsv.get_prop("#size-cells") is None:
        rsv.set_prop("#size-cells", struct.pack(">I", 2))
    if rsv.get_prop("ranges") is None:
        rsv.set_prop("ranges", b"")

    optee_mem = rsv.ensure_child("optee@30000000")
    optee_mem.set_prop("reg", OPTEE_TZDRAM_REG)
    optee_mem.set_prop("no-map", b"")

    fw = root.ensure_child("firmware")
    optee_fw = fw.ensure_child("optee")
    optee_fw.set_prop("compatible", b"linaro,optee-tz\x00")
    optee_fw.set_prop("method", b"smc\x00")


def verify_patched_fdt(blob: bytes) -> None:
    root, _, _ = parse_fdt(blob)
    fw = root.find_child("firmware")
    assert fw is not None, "missing /firmware"
    optee = fw.find_child("optee")
    assert optee is not None, "missing /firmware/optee"
    assert optee.get_prop("compatible") == b"linaro,optee-tz\x00"
    assert optee.get_prop("method") == b"smc\x00"

    rsv = root.find_child("reserved-memory")
    assert rsv is not None, "missing /reserved-memory"
    assert rsv.get_prop("#address-cells") == struct.pack(">I", 2)
    assert rsv.get_prop("#size-cells") == struct.pack(">I", 2)
    assert rsv.get_prop("ranges") == b""
    omem = rsv.find_child("optee@30000000")
    assert omem is not None, "missing /reserved-memory/optee@30000000"
    assert omem.get_prop("reg") == OPTEE_TZDRAM_REG
    assert omem.get_prop("no-map") == b""


def patch_file(path: Path) -> None:
    raw = path.read_bytes()
    root, rsvmap, boot_cpuid_phys = parse_fdt(raw)
    inject_optee_nodes(root)
    out = serialize_fdt(root, rsvmap, boot_cpuid_phys)
    verify_patched_fdt(out)
    path.write_bytes(out)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(f"usage: {argv[0]} <dtb-path> [<dtb-path> ...]", file=sys.stderr)
        return 2
    for arg in argv[1:]:
        p = Path(arg)
        patch_file(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
