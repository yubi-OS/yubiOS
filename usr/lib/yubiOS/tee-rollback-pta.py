#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""yubiOS OP-TEE rollback / SeFuse PTA client (OMN-46, OMN-212, ADR-038).

Stdlib-only client for the two yubiOS OP-TEE pseudo TAs. All TEE device
access of the rollback tooling lives in this file, so rollback-counter.sh,
rotpk-preflight.sh and enroll-rpmb.sh keep their "no TEE code" contract.

PTA 1 yubios.rollback.pta  8f3c1e2a-4b6d-4c1e-9a51-0e7b2d46c388
  CMD 0 GET          OUT,OUT          p0=(hw_index, capacity) p1=(raw_w0, raw_w1)
  CMD 1 GET_STATE    OUT,OUT,OUT      p0=(hw_index, capacity)
                                      p1=(sim_index, mode_flags | backend_id << 8)
                                      p2=(raw_w0, raw_w1)
  CMD 2 CHECK_SVN    IN,OUT           p0=(image_svn, use_sim) p1=(floor_svn, verdict)
  CMD 3 SIM_ADVANCE  IN,OUT,OUT       p0=(target, expected_sim) p1=(new_sim, capacity)
                                      p2=(delta_w0, delta_w1)
  CMD 4 SIM_RESET    -
  CMD 5 FUSE_ARM     IN,OUT           p0=(target, expected_hw) p1=(challenge, ttl_sec)
  CMD 6 FUSE_COMMIT  IN,IN,OUT        p0=(target, expected_hw) p1=(challenge, 0x46555345)
                                      p2=(new_hw, capacity)
  CMD 7 RPMB_ADVANCE IN,OUT           p0=(target, expected_hw) p1=(new_hw, capacity)
  mode_flags: 0x01 `SIM_SUPPORTED`, 0x02 `FUSE_UNLOCK` (fuse-arm build), 0x04 `FUSE_ARMED`,
              0x08 SIM_ACTIVE, 0x10 BLOCKED_HUK, 0x20 RPMB_NO_KEY
  backend_id: 1 rk3588-otp, 2 rk3399-rpmb, 3 qemu-ram

PTA 2 yubios.rk3399.sefuse.pta  7a4e2b91-5c38-4d0f-8e62-1b9c3d57e399
  CMD 0 STATUS        OUT,OUT          p0=(huk_state, sefuse_flags) p1=(word0, word31)
  CMD 1 PROBE_PUBLIC  OUT,OUT,OUT,OUT  p0=(word0, word31) p1=(word16, word17)
                                       p2=(nz_mask_1_15, nz_mask_24_30)
                                       p3=(nz_mask_16_23, huk_word_base)
  huk_state: 0 efuse1-unprogrammed, 1 efuse1-provisioned, 2 efuse1-partial,
             3 ephemeral-sim
  sefuse_flags: 0x01 word0_nz, 0x02 rotpk_16_23_nz, 0x04 word31_nz,
                0x08 sefuse_huk_cfg, 0x10 sefuse_huk_sim_cfg, 0x20 cfg_insecure

Usage:
  tee-rollback-pta.py get [--json]
  tee-rollback-pta.py state [--json]
  tee-rollback-pta.py check-svn <image_svn> [--sim] [--json]
  tee-rollback-pta.py sim-advance <target> <expected_sim>
  tee-rollback-pta.py sim-reset
  tee-rollback-pta.py fuse-arm <target> <expected_hw>
  tee-rollback-pta.py fuse-commit <target> <expected_hw> <challenge>
  tee-rollback-pta.py rpmb-advance <target> <expected_hw>
  tee-rollback-pta.py sefuse-status [--json]
  tee-rollback-pta.py sefuse-probe [--json]

Exit codes:
  0 ok
  1 other error (BAD_PARAMETERS, CORRUPT_OBJECT, permission, ...)
  2 usage error
  3 downgrade refused (verdict 1, or TEE_ERROR_SECURITY)
  4 compare-and-swap or state mismatch (TEE_ERROR_BAD_STATE)
  5 PTA absent or no TEE device (TEE_ERROR_ITEM_NOT_FOUND)
  6 command not compiled into this firmware (TEE_ERROR_NOT_IMPLEMENTED or
    TEE_ERROR_NOT_SUPPORTED)
  7 unprovisioned / no data (TEE_ERROR_NO_DATA)

Environment:
  YUBIOS_TEE_DEV          TEE character device (default
                          ${YUBIOS_PREFLIGHT_SYSROOT}/dev/tee0, else /dev/tee0)
  YUBIOS_TEE_MOCK_STATE   JSON state file. When set, the same PTA command,
                          verdict, compare-and-swap and challenge state
                          machine runs against that file instead of the
                          kernel ioctl interface (unit tests only).
"""

import ctypes
import errno
import fcntl
import json
import os
import struct
import sys
import time

# <linux/tee.h>
TEE_IOC_OPEN_SESSION = 0x8010A402
TEE_IOC_INVOKE = 0x8010A403
TEE_IOC_CLOSE_SESSION = 0x8004A405
ATTR_NONE, ATTR_VIN, ATTR_VOUT = 0, 1, 2
TEE_LOGIN_PUBLIC = 0

TEE_SUCCESS = 0x00000000
TEE_ERROR_ACCESS_DENIED = 0xFFFF0001
TEE_ERROR_BAD_PARAMETERS = 0xFFFF0006
TEE_ERROR_BAD_STATE = 0xFFFF0007
TEE_ERROR_ITEM_NOT_FOUND = 0xFFFF0008
TEE_ERROR_NOT_IMPLEMENTED = 0xFFFF0009
TEE_ERROR_NOT_SUPPORTED = 0xFFFF000A
TEE_ERROR_NO_DATA = 0xFFFF000B
TEE_ERROR_SECURITY = 0xFFFF000F
TEE_ERROR_CORRUPT_OBJECT = 0xF0100001

ERROR_NAMES = {
    TEE_ERROR_ACCESS_DENIED: "ACCESS_DENIED",
    TEE_ERROR_BAD_PARAMETERS: "BAD_PARAMETERS",
    TEE_ERROR_BAD_STATE: "BAD_STATE",
    TEE_ERROR_ITEM_NOT_FOUND: "ITEM_NOT_FOUND",
    TEE_ERROR_NOT_IMPLEMENTED: "NOT_IMPLEMENTED",
    TEE_ERROR_NOT_SUPPORTED: "NOT_SUPPORTED",
    TEE_ERROR_NO_DATA: "NO_DATA",
    TEE_ERROR_SECURITY: "SECURITY",
    TEE_ERROR_CORRUPT_OBJECT: "CORRUPT_OBJECT",
}
NAME_TO_ERROR = {v: k for k, v in ERROR_NAMES.items()}

ROLLBACK_UUID = bytes.fromhex("8f3c1e2a4b6d4c1e9a510e7b2d46c388")
SEFUSE_UUID = bytes.fromhex("7a4e2b915c384d0f8e621b9c3d57e399")

CMD_GET, CMD_GET_STATE, CMD_CHECK_SVN, CMD_SIM_ADVANCE = 0, 1, 2, 3
CMD_SIM_RESET, CMD_FUSE_ARM, CMD_FUSE_COMMIT, CMD_RPMB_ADVANCE = 4, 5, 6, 7
CMD_SEFUSE_STATUS, CMD_SEFUSE_PROBE = 0, 1
FUSE_MAGIC = 0x46555345  # "FUSE"

FLAG_SIM_SUPPORTED = 0x01
FLAG_FUSE_UNLOCK = 0x02
FLAG_FUSE_ARMED = 0x04
FLAG_SIM_ACTIVE = 0x08
FLAG_BLOCKED_HUK = 0x10
FLAG_RPMB_NO_KEY = 0x20
FLAG_NAMES = (
    (FLAG_SIM_SUPPORTED, "sim_supported"),
    (FLAG_FUSE_UNLOCK, "fuse_arm_build"),
    (FLAG_FUSE_ARMED, "fuse_armed"),
    (FLAG_SIM_ACTIVE, "sim_active"),
    (FLAG_BLOCKED_HUK, "blocked_huk"),
    (FLAG_RPMB_NO_KEY, "rpmb_no_key"),
)
BACKENDS = {1: "rk3588-otp", 2: "rk3399-rpmb", 3: "qemu-ram"}
BACKEND_IDS = {v: k for k, v in BACKENDS.items()}

SEFUSE_FLAG_NAMES = (
    (0x01, "word0_nz"),
    (0x02, "rotpk_16_23_nz"),
    (0x04, "word31_nz"),
    (0x08, "sefuse_huk_cfg"),
    (0x10, "sefuse_huk_sim_cfg"),
    (0x20, "cfg_insecure"),
)
HUK_STATES = {
    0: "efuse1-unprogrammed",
    1: "efuse1-provisioned",
    2: "efuse1-partial",
    3: "ephemeral-sim",
}

EXIT_OK, EXIT_ERR, EXIT_USAGE, EXIT_REFUSED = 0, 1, 2, 3
EXIT_BAD_STATE, EXIT_ABSENT, EXIT_NOT_IMPL, EXIT_NO_DATA = 4, 5, 6, 7

PROG = "tee-rollback-pta"


class TeeError(Exception):
    """A PTA open or invoke that returned a TEE error code."""

    def __init__(self, ret, where):
        super().__init__(where)
        self.ret = ret
        self.where = where

    def name(self):
        return ERROR_NAMES.get(self.ret, "0x%08x" % self.ret)


def exit_code_for(ret):
    if ret == TEE_ERROR_SECURITY:
        return EXIT_REFUSED
    if ret == TEE_ERROR_BAD_STATE:
        return EXIT_BAD_STATE
    if ret == TEE_ERROR_ITEM_NOT_FOUND:
        return EXIT_ABSENT
    if ret in (TEE_ERROR_NOT_IMPLEMENTED, TEE_ERROR_NOT_SUPPORTED):
        return EXIT_NOT_IMPL
    if ret == TEE_ERROR_NO_DATA:
        return EXIT_NO_DATA
    return EXIT_ERR


def not_implemented(ret):
    return ret in (TEE_ERROR_NOT_IMPLEMENTED, TEE_ERROR_NOT_SUPPORTED)


def unary(n):
    """Raw OTP words (unary from bit 0 of word 0x54, then 0x55) for index n."""
    n = max(0, int(n))
    w0 = 0xFFFFFFFF if n >= 32 else (1 << n) - 1
    rest = max(0, n - 32)
    w1 = 0xFFFFFFFF if rest >= 32 else (1 << rest) - 1
    return w0, w1


# ── kernel client (/dev/tee0 through <linux/tee.h> ioctls) ───────────────────

_PARAM = struct.Struct("<QQQQ")


class KernelTee:
    """Minimal OP-TEE client over the Linux TEE subsystem ioctls."""

    def __init__(self, path):
        self.path = path
        self.fd = None

    def __enter__(self):
        try:
            self.fd = os.open(self.path, os.O_RDWR | os.O_CLOEXEC)
        except FileNotFoundError:
            raise TeeError(TEE_ERROR_ITEM_NOT_FOUND, "no TEE device %s" % self.path)
        except OSError as exc:
            if exc.errno in (errno.ENODEV, errno.ENXIO):
                raise TeeError(TEE_ERROR_ITEM_NOT_FOUND, "no TEE device %s" % self.path)
            raise
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def _ioctl(self, req, header, params):
        buf = bytearray(header + b"".join(_PARAM.pack(*p) for p in params))
        cbuf = (ctypes.c_char * len(buf)).from_buffer(buf)
        arg = struct.pack("<QQ", ctypes.addressof(cbuf), len(buf))
        fcntl.ioctl(self.fd, req, arg)
        out = bytes(buf)
        del cbuf
        return out

    def open_session(self, uuid):
        header = struct.pack("<16s16sIIIIII", uuid, b"\0" * 16, TEE_LOGIN_PUBLIC, 0, 0, 0, 0, 4)
        out = self._ioctl(TEE_IOC_OPEN_SESSION, header, [(ATTR_NONE, 0, 0, 0)] * 4)
        session, ret, _origin = struct.unpack_from("<III", out, 40)
        if ret != TEE_SUCCESS:
            raise TeeError(ret, "open_session")
        return session

    def close_session(self, session):
        fcntl.ioctl(self.fd, TEE_IOC_CLOSE_SESSION, struct.pack("<I", session))

    def invoke(self, uuid, cmd, params):
        """params: up to 4 (attr, a, b). Returns (ret, [(a, b)] * 4)."""
        session = self.open_session(uuid)
        try:
            full = [(attr, a, b, 0) for attr, a, b in params]
            full += [(ATTR_NONE, 0, 0, 0)] * (4 - len(full))
            header = struct.pack("<IIIIII", cmd, session, 0, 0, 0, 4)
            out = self._ioctl(TEE_IOC_INVOKE, header, full)
            ret, _origin = struct.unpack_from("<II", out, 12)
            vals = []
            for i in range(4):
                _attr, a, b, _c = _PARAM.unpack_from(out, 24 + 32 * i)
                vals.append((a & 0xFFFFFFFF, b & 0xFFFFFFFF))
            return ret, vals
        finally:
            self.close_session(session)


# ── mock client (same state machine, JSON state file) ────────────────────────

class MockTee:
    """Runs the locked PTA ABI against a JSON state file (unit tests).

    State keys (all optional):
      tee_present (bool, default true)
      rollback: present, get_state, backend, capacity, hw_index, sim_index,
                flags (static mode bits), armed, next_challenge, ttl, now,
                fail {"<cmd>": "<ERROR_NAME>"}
      sefuse:   present, huk_state, flags, words {"0","16","17","31"},
                mask_1_15, mask_24_30, mask_16_23, huk_word_base,
                fail {"<cmd>": "<ERROR_NAME>"}
      calls:    appended "<pta>:<cmd>" log
    """

    def __init__(self, path):
        self.path = path
        with open(path, encoding="utf-8") as fh:
            self.state = json.load(fh)

    def __enter__(self):
        if not self.state.get("tee_present", True):
            raise TeeError(TEE_ERROR_ITEM_NOT_FOUND, "no TEE device (mock)")
        return self

    def __exit__(self, *exc):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.state, fh, indent=1, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, self.path)

    def _now(self, rb):
        return int(rb["now"]) if rb.get("now") is not None else int(time.time())

    def invoke(self, uuid, cmd, params):
        pta = "rollback" if uuid == ROLLBACK_UUID else "sefuse"
        self.state.setdefault("calls", []).append("%s:%d" % (pta, cmd))
        section = self.state.get(pta)
        if not section or not section.get("present", True):
            return TEE_ERROR_ITEM_NOT_FOUND, [(0, 0)] * 4
        forced = (section.get("fail") or {}).get(str(cmd))
        if forced:
            return NAME_TO_ERROR.get(forced, TEE_ERROR_CORRUPT_OBJECT), [(0, 0)] * 4
        vin = [(a, b) for (_attr, a, b) in params] + [(0, 0)] * 4
        if pta == "rollback":
            return self._rollback(section, cmd, vin)
        return self._sefuse(section, cmd)

    def _rollback(self, rb, cmd, vin):
        zero = [(0, 0)] * 4
        backend = rb.get("backend", "rk3588-otp")
        cap = int(rb.get("capacity", 64))
        hw = int(rb.get("hw_index", 0))
        sim = int(rb.get("sim_index", hw))
        flags = int(rb.get("flags", FLAG_SIM_SUPPORTED))

        def words(n):
            return unary(n) if backend != "rk3399-rpmb" else (n, 0)

        def live_flags():
            f = flags & ~(FLAG_FUSE_ARMED | FLAG_SIM_ACTIVE)
            if rb.get("armed"):
                f |= FLAG_FUSE_ARMED
            if sim != hw:
                f |= FLAG_SIM_ACTIVE
            return f

        if cmd == CMD_GET:
            return TEE_SUCCESS, [(hw, cap), words(hw), (0, 0), (0, 0)]
        if cmd == CMD_GET_STATE:
            if not rb.get("get_state", True):
                return TEE_ERROR_NOT_IMPLEMENTED, zero
            bid = BACKEND_IDS.get(backend, 0)
            return TEE_SUCCESS, [(hw, cap), (sim, live_flags() | (bid << 8)), words(hw), (0, 0)]
        if not rb.get("get_state", True):
            return TEE_ERROR_NOT_IMPLEMENTED, zero
        if cmd == CMD_CHECK_SVN:
            image_svn, use_sim = vin[0]
            floor = sim if use_sim else hw
            return TEE_SUCCESS, [(0, 0), (floor, 1 if image_svn < floor else 0), (0, 0), (0, 0)]
        if cmd == CMD_SIM_ADVANCE:
            if not flags & FLAG_SIM_SUPPORTED:
                return TEE_ERROR_NOT_IMPLEMENTED, zero
            target, expected = vin[0]
            if target > cap:
                return TEE_ERROR_BAD_PARAMETERS, zero
            if expected != sim:
                return TEE_ERROR_BAD_STATE, zero
            if target < sim:
                return TEE_ERROR_SECURITY, zero
            rb["sim_index"] = target
            new_w, old_w = words(target), words(hw)
            delta = (new_w[0] & ~old_w[0] & 0xFFFFFFFF, new_w[1] & ~old_w[1] & 0xFFFFFFFF)
            return TEE_SUCCESS, [(0, 0), (target, cap), delta, (0, 0)]
        if cmd == CMD_SIM_RESET:
            rb["sim_index"] = hw
            rb["armed"] = None
            return TEE_SUCCESS, zero
        if cmd == CMD_FUSE_ARM:
            if not flags & FLAG_FUSE_UNLOCK or backend == "rk3399-rpmb":
                return TEE_ERROR_NOT_IMPLEMENTED, zero
            target, expected = vin[0]
            if target > cap:
                return TEE_ERROR_BAD_PARAMETERS, zero
            if expected != hw:
                return TEE_ERROR_BAD_STATE, zero
            if target <= hw:
                return TEE_ERROR_SECURITY, zero
            challenge = int(rb.get("next_challenge", 0x5EC0A11E)) & 0xFFFFFFFF
            ttl = int(rb.get("ttl", 120))
            rb["armed"] = {"target": target, "expected": expected, "challenge": challenge,
                           "deadline": self._now(rb) + ttl}
            return TEE_SUCCESS, [(0, 0), (challenge, ttl), (0, 0), (0, 0)]
        if cmd == CMD_FUSE_COMMIT:
            if not flags & FLAG_FUSE_UNLOCK or backend == "rk3399-rpmb":
                return TEE_ERROR_NOT_IMPLEMENTED, zero
            (target, expected), (challenge, magic) = vin[0], vin[1]
            if magic != FUSE_MAGIC:
                return TEE_ERROR_BAD_PARAMETERS, zero
            armed = rb.get("armed")
            rb["armed"] = None  # single shot
            if not armed or self._now(rb) > int(armed["deadline"]):
                return TEE_ERROR_BAD_STATE, zero
            if (armed["target"], armed["expected"], armed["challenge"]) != (target, expected, challenge):
                return TEE_ERROR_BAD_STATE, zero
            if hw != expected:
                return TEE_ERROR_BAD_STATE, zero
            rb["hw_index"] = target
            rb["sim_index"] = target
            rb.setdefault("fused", []).append(target)
            return TEE_SUCCESS, [(0, 0), (0, 0), (target, cap), (0, 0)]
        if cmd == CMD_RPMB_ADVANCE:
            if backend != "rk3399-rpmb":
                return TEE_ERROR_NOT_IMPLEMENTED, zero
            if flags & (FLAG_BLOCKED_HUK | FLAG_RPMB_NO_KEY):
                return TEE_ERROR_NO_DATA, zero
            target, expected = vin[0]
            if target > cap:
                return TEE_ERROR_BAD_PARAMETERS, zero
            if expected != hw:
                return TEE_ERROR_BAD_STATE, zero
            if target < hw:
                return TEE_ERROR_SECURITY, zero
            rb["hw_index"] = target
            rb["sim_index"] = target
            return TEE_SUCCESS, [(0, 0), (target, cap), (0, 0), (0, 0)]
        return TEE_ERROR_NOT_IMPLEMENTED, zero

    @staticmethod
    def _sefuse(sf, cmd):
        w = {str(k): int(v) for k, v in (sf.get("words") or {}).items()}
        if cmd == CMD_SEFUSE_STATUS:
            return TEE_SUCCESS, [(int(sf.get("huk_state", 0)), int(sf.get("flags", 0))),
                                 (w.get("0", 0), w.get("31", 0)), (0, 0), (0, 0)]
        if cmd == CMD_SEFUSE_PROBE:
            return TEE_SUCCESS, [(w.get("0", 0), w.get("31", 0)), (w.get("16", 0), w.get("17", 0)),
                                 (int(sf.get("mask_1_15", 0)), int(sf.get("mask_24_30", 0))),
                                 (int(sf.get("mask_16_23", 0)), int(sf.get("huk_word_base", 0)))]
        return TEE_ERROR_NOT_IMPLEMENTED, [(0, 0)] * 4


def open_client():
    mock = os.environ.get("YUBIOS_TEE_MOCK_STATE")
    if mock:
        return MockTee(mock)
    dev = os.environ.get("YUBIOS_TEE_DEV")
    if not dev:
        root = os.environ.get("YUBIOS_PREFLIGHT_SYSROOT", "/") or "/"
        dev = os.path.join(root, "dev", "tee0")
    return KernelTee(dev)


# ── command layer (shared by mock and kernel clients) ─────────────────────────

def call(tee, uuid, cmd, params, where):
    ret, vals = tee.invoke(uuid, cmd, params)
    if ret != TEE_SUCCESS:
        raise TeeError(ret, where)
    return vals


def flags_dict(flags, table):
    return {name: bool(flags & bit) for bit, name in table}


def mode_for(flags, legacy):
    if legacy:
        return "legacy-readonly"
    if flags & FLAG_BLOCKED_HUK:
        return "blocked-huk"
    if flags & FLAG_RPMB_NO_KEY:
        return "rpmb-no-key"
    if flags & FLAG_FUSE_UNLOCK:
        return "hardware-armed"
    if flags & FLAG_SIM_SUPPORTED:
        return "simulation"
    return "read-only"


def read_state(tee):
    """GET_STATE, falling back to GET on firmware that predates it."""
    try:
        v = call(tee, ROLLBACK_UUID, CMD_GET_STATE,
                 [(ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0)], "GET_STATE")
        legacy = False
        hw, cap = v[0]
        sim, packed = v[1]
        w0, w1 = v[2]
        flags, backend_id = packed & 0xFF, (packed >> 8) & 0xFF
        backend = BACKENDS.get(backend_id, "unknown")
    except TeeError as exc:
        if not not_implemented(exc.ret):
            raise
        v = call(tee, ROLLBACK_UUID, CMD_GET, [(ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0)], "GET")
        legacy = True
        hw, cap = v[0]
        w0, w1 = v[1]
        sim, flags, backend_id, backend = hw, 0, BACKEND_IDS["rk3588-otp"], "rk3588-otp"
    return {
        "pta_available": True,
        "hw_index": hw,
        "capacity": cap,
        "sim_index": sim,
        "mode_flags": flags,
        "backend_id": backend_id,
        "backend": backend,
        "mode": mode_for(flags, legacy),
        "legacy": legacy,
        "raw_words": ["0x%08x" % w0, "0x%08x" % w1],
        "flags": flags_dict(flags, FLAG_NAMES),
    }


def huk_status_for(huk_state, flags):
    """Maps the SeFuse STATUS onto /run/yubiOS/huk-status vocabulary."""
    insecure = bool(flags & 0x20)
    if insecure and huk_state == 0:
        return "zero-stub"
    if huk_state == 1 and not insecure:
        return "provisioned-secure"
    return "unprovisioned"


def kv(d, keys):
    return " ".join("%s=%s" % (k, d[k]) for k in keys)


def emit(args_json, d, keys):
    if args_json:
        print(json.dumps(d, sort_keys=True))
    else:
        print(kv(d, keys))


def parse_u32(text, what):
    try:
        value = int(text, 0)
    except ValueError:
        raise SystemExit(usage_error("%s must be an integer: %r" % (what, text)))
    if not 0 <= value <= 0xFFFFFFFF:
        raise SystemExit(usage_error("%s out of range: %r" % (what, text)))
    return value


def usage_error(msg):
    print("%s: %s" % (PROG, msg), file=sys.stderr)
    print("usage: see %s --help" % PROG, file=sys.stderr)
    return EXIT_USAGE


def run(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return EXIT_OK if argv else EXIT_USAGE
    sub, rest = argv[0], argv[1:]
    want_json = "--json" in rest
    use_sim = "--sim" in rest
    pos = [a for a in rest if a not in ("--json", "--sim")]
    unknown = [a for a in pos if a.startswith("--")]
    if unknown:
        return usage_error("unknown option %s" % unknown[0])
    arity = {"get": 0, "state": 0, "check-svn": 1, "sim-advance": 2, "sim-reset": 0,
             "fuse-arm": 2, "fuse-commit": 3, "rpmb-advance": 2, "sefuse-status": 0,
             "sefuse-probe": 0}
    if sub not in arity:
        return usage_error("unknown subcommand %s" % sub)
    if len(pos) != arity[sub]:
        return usage_error("%s takes %d argument(s)" % (sub, arity[sub]))
    nums = [parse_u32(p, "argument") for p in pos]

    with open_client() as tee:
        if sub == "get":
            v = call(tee, ROLLBACK_UUID, CMD_GET, [(ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0)], "GET")
            d = {"index": v[0][0], "capacity": v[0][1],
                 "words": "0x%08x,0x%08x" % v[1]}
            emit(want_json, d, ("index", "capacity", "words"))
            return EXIT_OK
        if sub == "state":
            d = read_state(tee)
            d["words"] = ",".join(d["raw_words"])
            d["flags_hex"] = "0x%02x" % d["mode_flags"]
            if want_json:
                d.pop("words")
                print(json.dumps(d, sort_keys=True))
            else:
                print("hw=%d capacity=%d sim=%d mode=%s backend=%s flags=%s words=%s" % (
                    d["hw_index"], d["capacity"], d["sim_index"], d["mode"], d["backend"],
                    d["flags_hex"], d["words"]))
            return EXIT_OK
        if sub == "check-svn":
            image_svn = nums[0]
            try:
                v = call(tee, ROLLBACK_UUID, CMD_CHECK_SVN,
                         [(ATTR_VIN, image_svn, 1 if use_sim else 0), (ATTR_VOUT, 0, 0)], "CHECK_SVN")
                floor, verdict, source = v[1][0], v[1][1], "sim" if use_sim else "hw"
            except TeeError as exc:
                if not not_implemented(exc.ret) or use_sim:
                    raise
                # Pre-Wave-3 firmware: compare against GET in userspace.
                g = call(tee, ROLLBACK_UUID, CMD_GET, [(ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0)], "GET")
                floor, source = g[0][0], "legacy-get"
                verdict = 1 if image_svn < floor else 0
            d = {"image_svn": image_svn, "floor": floor, "source": source,
                 "verdict": "refused" if verdict else "allow"}
            emit(want_json, d, ("image_svn", "floor", "source", "verdict"))
            return EXIT_REFUSED if verdict else EXIT_OK
        if sub == "sim-advance":
            v = call(tee, ROLLBACK_UUID, CMD_SIM_ADVANCE,
                     [(ATTR_VIN, nums[0], nums[1]), (ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0)], "SIM_ADVANCE")
            d = {"sim": v[1][0], "capacity": v[1][1], "delta": "0x%08x,0x%08x" % v[2]}
            emit(want_json, d, ("sim", "capacity", "delta"))
            return EXIT_OK
        if sub == "sim-reset":
            call(tee, ROLLBACK_UUID, CMD_SIM_RESET, [], "SIM_RESET")
            emit(want_json, {"sim_reset": "ok"}, ("sim_reset",))
            return EXIT_OK
        if sub == "fuse-arm":
            v = call(tee, ROLLBACK_UUID, CMD_FUSE_ARM,
                     [(ATTR_VIN, nums[0], nums[1]), (ATTR_VOUT, 0, 0)], "FUSE_ARM")
            d = {"challenge": "0x%08x" % v[1][0], "ttl": v[1][1], "target": nums[0]}
            emit(want_json, d, ("challenge", "ttl", "target"))
            return EXIT_OK
        if sub == "fuse-commit":
            v = call(tee, ROLLBACK_UUID, CMD_FUSE_COMMIT,
                     [(ATTR_VIN, nums[0], nums[1]), (ATTR_VIN, nums[2], FUSE_MAGIC), (ATTR_VOUT, 0, 0)],
                     "FUSE_COMMIT")
            d = {"hw": v[2][0], "capacity": v[2][1]}
            emit(want_json, d, ("hw", "capacity"))
            return EXIT_OK
        if sub == "rpmb-advance":
            v = call(tee, ROLLBACK_UUID, CMD_RPMB_ADVANCE,
                     [(ATTR_VIN, nums[0], nums[1]), (ATTR_VOUT, 0, 0)], "RPMB_ADVANCE")
            d = {"hw": v[1][0], "capacity": v[1][1]}
            emit(want_json, d, ("hw", "capacity"))
            return EXIT_OK
        if sub == "sefuse-status":
            v = call(tee, SEFUSE_UUID, CMD_SEFUSE_STATUS, [(ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0)], "STATUS")
            huk_state, sflags = v[0]
            d = {"huk_state": huk_state,
                 "efuse1": HUK_STATES.get(huk_state, "unknown"),
                 "huk_status": huk_status_for(huk_state, sflags),
                 "sefuse_flags": "0x%02x" % sflags,
                 "cfg_insecure": 1 if sflags & 0x20 else 0,
                 "word0": "0x%08x" % v[1][0], "word31": "0x%08x" % v[1][1],
                 "flags": flags_dict(sflags, SEFUSE_FLAG_NAMES)}
            emit(want_json, d, ("huk_state", "efuse1", "huk_status", "sefuse_flags",
                                "cfg_insecure", "word0", "word31"))
            return EXIT_OK
        if sub == "sefuse-probe":
            v = call(tee, SEFUSE_UUID, CMD_SEFUSE_PROBE,
                     [(ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0)],
                     "PROBE_PUBLIC")
            s = call(tee, SEFUSE_UUID, CMD_SEFUSE_STATUS, [(ATTR_VOUT, 0, 0), (ATTR_VOUT, 0, 0)], "STATUS")
            huk_state, sflags = s[0]
            # Public words only: PROBE_PUBLIC never returns the HUK words.
            d = {"word0": "0x%08x" % v[0][0], "word31": "0x%08x" % v[0][1],
                 "word16": "0x%08x" % v[1][0], "word17": "0x%08x" % v[1][1],
                 "nonzero_mask_1_15": "0x%08x" % v[2][0], "nonzero_mask_24_30": "0x%08x" % v[2][1],
                 "nonzero_mask_16_23": "0x%08x" % v[3][0], "huk_word_base": v[3][1],
                 "huk_state": huk_state, "efuse1": HUK_STATES.get(huk_state, "unknown"),
                 "huk_status": huk_status_for(huk_state, sflags),
                 "sefuse_flags": "0x%02x" % sflags}
            emit(want_json, d, ("efuse1", "huk_status", "word0", "word31", "word16", "word17",
                                "nonzero_mask_1_15", "nonzero_mask_24_30", "nonzero_mask_16_23",
                                "huk_word_base"))
            return EXIT_OK
    return EXIT_USAGE


def main():
    try:
        return run(sys.argv[1:])
    except TeeError as exc:
        print("%s: %s ret=0x%08x (%s)" % (PROG, exc.where, exc.ret, exc.name()), file=sys.stderr)
        return exit_code_for(exc.ret)
    except PermissionError as exc:
        print("%s: %s" % (PROG, exc), file=sys.stderr)
        return EXIT_ERR
    except OSError as exc:
        print("%s: TEE ioctl failed: %s" % (PROG, exc), file=sys.stderr)
        return EXIT_ERR
    except (ValueError, KeyError) as exc:
        print("%s: bad state: %s" % (PROG, exc), file=sys.stderr)
        return EXIT_ERR


if __name__ == "__main__":
    sys.exit(main())
