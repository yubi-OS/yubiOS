#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Opt-in SCP staging inventory. All network operations originate here."""

import argparse
import base64
import getpass
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import re
import ssl
import stat
import subprocess
import sys
import time
import warnings

ORIGIN = "https://scp-devices-staging.yubi-os.com"
STATE = Path.home() / ".local/state/steady-control-plane"
SECURE_BOOT = Path("/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c")
OPENSSL = "/usr/bin/openssl"


class Failure(Exception):
    """Only fixed, locally chosen messages may be displayed."""


def require(ok, message="Unexpected inventory or protocol field"):
    if not ok:
        raise Failure(message)


def private(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(kind(info.st_mode) and info.st_uid == os.geteuid()
            and stat.S_IMODE(info.st_mode) == (0o700 if directory else 0o600)
            and (directory or info.st_nlink == 1), "Unsafe local state permissions or ownership")


def create(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


def compact(data):
    return json.dumps(data, separators=(",", ":")).encode("ascii")


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def openssl(*args, fds=()):
    return subprocess.run([OPENSSL, *args], stdin=subprocess.DEVNULL, capture_output=True,
                          pass_fds=fds, check=True, timeout=10).stdout


def identity(key):
    private(key)
    spki = openssl("pkey", "-in", key, "-pubout", "-outform", "DER")
    require(len(spki) == 44 and spki[:12] == bytes.fromhex("302a300506032b6570032100"))
    return b64(spki[12:]), hashlib.sha256(spki[12:]).hexdigest()


def envelope(key, kind, **fields):
    payload = b64(compact({"v": 1, "origin": ORIGIN, "kind": kind, **fields}))
    # Ed25519 one-shot signing needs a file with a known length. Keep it in RAM.
    with os.fdopen(os.memfd_create("scp-envelope"), "wb") as f:
        f.write(payload.encode("ascii"))
        f.flush()
        sig = openssl("pkeyutl", "-rawin", "-sign", "-inkey", key,
                      "-in", f"/proc/self/fd/{f.fileno()}", fds=(f.fileno(),))
    require(len(sig) == 64)
    return {"payload": payload, "signature": b64(sig)}


def post(tls, path, data):
    # No redirects, inherited proxy, remotely supplied addresses, cookies or shell.
    require(path in ("/v1/enroll", "/v1/me/challenges", "/v1/me/reports"))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_default_certs()
    require(isinstance(tls, list) and len(tls) == 2, "Device mTLS credentials required")
    cert, key = tls
    require(Path(cert).is_absolute() and Path(key).is_absolute())
    private(Path(key))
    ctx.load_cert_chain(cert, key, password=b"")
    conn = http.client.HTTPSConnection(ORIGIN.removeprefix("https://"), context=ctx, timeout=15)
    try:
        conn.request("POST", path, compact(data), {
            "Content-Type": "application/json",
            "User-Agent": "yubiOS-SCP/1.0 (device inventory)",
        })
        response = conn.getresponse()
        require(200 <= response.status < 300, f"SCP request declined (HTTP {response.status})")
        require(response.headers.get_content_type() == "application/json")
        raw = response.read(8193)
        require(len(raw) <= 8192)
        body = json.loads(raw)
        require(isinstance(body, dict))
        return body
    finally:
        conn.close()


def booted_digest():
    try:
        p = subprocess.run(["/usr/bin/bootc", "status", "--json"], timeout=10,
                           stdin=subprocess.DEVNULL, capture_output=True, check=True)
        digest = json.loads(p.stdout)["status"]["booted"]["image"]["imageDigest"]
        if isinstance(digest, str) and re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
            return digest
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        pass
    return None


def secure_boot():
    try:
        data = SECURE_BOOT.read_bytes()
        if len(data) == 5 and data[4] in (0, 1):
            return bool(data[4])
    except OSError:
        pass
    return None


def inventory():
    host = os.uname()
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(host.machine)
    require(arch, "Unsupported architecture")
    version = platform.freedesktop_os_release().get("VERSION_ID", "unknown")
    require(re.fullmatch(r"[A-Za-z0-9._+-]{1,80}", version))
    require(re.fullmatch(r"[A-Za-z0-9._+-]{1,120}", host.release))
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    require(re.fullmatch(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", boot))
    try:
        ro = bool(os.statvfs("/usr").f_flag & os.ST_RDONLY)
    except OSError:
        ro = None
    return {"arch": arch, "osVersion": version, "kernel": host.release,
            "bootId": boot, "oci": booted_digest(), "secureBoot": secure_boot(),
            "usrReadOnly": ro}


def run(args):
    require(os.geteuid() != 0, "Run as an unprivileged user")
    root = args.state_dir
    key, config = root / "inventory.pem", root / "device.json"
    if args.command in ("pair", "init-tls"):
        if args.command == "pair":
            require(args.origin == ORIGIN, "Expected the SCP staging device origin")
            require(args.cert and args.key, "Specify both --cert and --key")
        else:
            require(not (args.origin or args.cert or args.key), "Connection options are for pair only")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        private(root, directory=True)
        if args.command == "init-tls":
            tls_key, csr = root / "client.key", root / "client.csr"
            require(not config.exists() and not csr.exists(), "Existing enrollment or CSR")
            if not tls_key.exists():
                create(tls_key, openssl("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048"))
            private(tls_key)
            create(csr, openssl("req", "-new", "-sha256", "-key", tls_key,
                                "-subj", "/CN=yubiOS SCP inventory"))
            print("Submit only this CSR to the owner for certificate issuance:", csr)
            return
        tls = [str(args.cert.absolute()), str(args.key.absolute())]
        require(not config.exists(), "Already paired locally")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            code = getpass.getpass("One-time pairing code: ").strip()
        require(re.fullmatch(r"[A-Za-z0-9_-]{20,128}", code), "Invalid pairing code")
        if not key.exists():
            create(key, openssl("genpkey", "-algorithm", "ED25519"))
        public, fingerprint = identity(key)
        body = post(tls, "/v1/enroll", envelope(key, "enroll", code=code, publicKey=public))
        require(body.get("status") == "pending" and body.get("fingerprint") == fingerprint
                and isinstance(body.get("id"), str) and re.fullmatch(r"[a-f0-9]{32}", body["id"]))
        create(config, compact({"id": body["id"], "fingerprint": fingerprint, "tls": tls}))
        print("Pending. Compare the full fingerprint in SCP before approval.")
        print("Device", body["id"], "SHA256", fingerprint)
        return

    require(not (args.origin or args.cert or args.key), "Connection options are for pair only")
    private(root, directory=True)
    private(config)
    local = json.loads(config.read_bytes())
    _, fingerprint = identity(key)
    device = local["id"]
    require(local["fingerprint"] == fingerprint and re.fullmatch(r"[a-f0-9]{32}", device))
    if args.command == "status":
        print("Local identity", device, "SHA256", fingerprint)
        return

    data = inventory()
    challenge = post(local["tls"], "/v1/me/challenges", {"id": device})
    nonce, expires = challenge.get("nonce"), challenge.get("expiresAt")
    require(isinstance(nonce, str) and re.fullmatch(r"[A-Za-z0-9_-]{20,128}", nonce))
    require(type(expires) is int and time.time() < expires, "Invalid or expired challenge")
    signed = envelope(key, "inventory", id=device, nonce=nonce, inventory=data)
    require(post(local["tls"], "/v1/me/reports", signed).get("accepted") is True)
    print("Inventory accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=STATE)
    parser.add_argument("--origin")
    parser.add_argument("--cert", type=Path, help="External device TLS certificate")
    parser.add_argument("--key", type=Path, help="External device TLS key file, mode 0600")
    parser.add_argument("command", choices=["init-tls", "pair", "status", "report"])
    os.umask(0o077)
    try:
        run(parser.parse_args())
    except Failure as exc:
        sys.exit(str(exc))
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException,
            getpass.GetPassWarning, subprocess.SubprocessError):
        sys.exit("Inventory failed. Check local state, terminal, OpenSSL, TLS and connectivity.")


if __name__ == "__main__":
    main()
