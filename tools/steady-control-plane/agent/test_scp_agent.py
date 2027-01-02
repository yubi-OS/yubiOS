# SPDX-License-Identifier: LGPL-2.1-or-later
"""Offline tests. No external URLs, owner tokens, or changes to host configuration."""

import base64
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import ssl
from types import SimpleNamespace
import tempfile
import time
import unittest
from unittest.mock import patch

import scp_agent as scp


def decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.opts = SimpleNamespace(command="pair", state_dir=self.root / "state",
                                    origin=scp.ORIGIN, cert=self.root / "client.crt",
                                    key=self.root / "client.key")
        self.device = "7" * 32
        self.nonce = "s" * 43
        self.code = "c" * 43
        self.output = io.StringIO()
        stack = redirect_stdout(self.output)
        stack.__enter__()
        self.addCleanup(stack.__exit__, None, None, None)
        for item in [patch.object(scp.getpass, "getpass", return_value=self.code),
                     patch.object(scp, "post", side_effect=self.fake_post)]:
            mock = item.start()
            self.addCleanup(item.stop)
        self.post = mock

    def fake_post(self, tls, route, data):
        if route == "/v1/me/challenges":
            self.assertEqual(data, {"id": self.device})
            return {"nonce": self.nonce, "expiresAt": int(time.time()) + 60}
        self.assertEqual(set(data), {"payload", "signature"})
        inner = json.loads(decode(data["payload"]))
        self.assertEqual(inner["origin"], scp.ORIGIN)
        self.assertEqual(inner["v"], 1)
        if route == "/v1/enroll":
            self.assertEqual(inner["kind"], "enroll")
            self.assertEqual(inner["code"], self.code)
            self.pub = decode(inner["publicKey"])
        else:
            self.assertEqual(route, "/v1/me/reports")
            self.assertEqual(inner["kind"], "inventory")
            self.assertEqual(inner["id"], self.device)
            self.assertEqual(inner["nonce"], self.nonce)
            self.assertEqual(set(inner["inventory"]),
                             {"arch", "osVersion", "kernel", "bootId",
                              "oci", "secureBoot", "usrReadOnly"})
        pub, sig, message = (self.root / name for name in ["public", "sig", "payload"])
        pub.write_bytes(bytes.fromhex("302a300506032b6570032100") + self.pub)
        sig.write_bytes(decode(data["signature"]))
        message.write_bytes(data["payload"].encode("ascii"))
        scp.openssl("pkeyutl", "-rawin", "-verify", "-pubin", "-inkey", pub,
                    "-keyform", "DER", "-in", message, "-sigfile", sig)
        if route == "/v1/enroll":
            return {"id": self.device, "fingerprint": hashlib.sha256(self.pub).hexdigest(),
                    "status": "pending"}
        return {"accepted": True, "ignored": "must never be executed"}

    def pair(self):
        scp.run(self.opts)
        self.opts.command = "report"
        self.opts.origin = self.opts.cert = self.opts.key = None

    def test_local_csr_is_offline_and_never_overwrites(self):
        self.opts.origin = self.opts.cert = self.opts.key = None
        self.opts.command = "init-tls"
        scp.run(self.opts)
        key, csr = (self.opts.state_dir / name for name in ("client.key", "client.csr"))
        self.assertEqual(key.stat().st_mode & 0o777, 0o600)
        self.assertEqual(csr.stat().st_mode & 0o777, 0o600)
        scp.openssl("req", "-in", csr, "-verify", "-noout")
        self.assertEqual(scp.openssl("pkey", "-in", key, "-pubout"),
                         scp.openssl("req", "-in", csr, "-noout", "-pubkey"))
        self.assertNotIn("PRIVATE KEY", self.output.getvalue())
        with self.assertRaises(scp.Failure):
            scp.run(self.opts)
        self.post.assert_not_called()

    def test_no_pair_without_mtls(self):
        self.opts.cert = None
        with self.assertRaises(scp.Failure):
            scp.run(self.opts)
        self.post.assert_not_called()

    def test_pair_status_and_report(self):
        self.pair()
        self.assertEqual(self.opts.state_dir.stat().st_mode & 0o777, 0o700)
        files = list(self.opts.state_dir.iterdir())
        self.assertEqual(len(files), 2)
        for f in files:
            self.assertEqual(f.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(self.code.encode(), f.read_bytes())
        self.opts.command = "status"
        scp.run(self.opts)
        self.post.assert_called_once()
        self.opts.command = "report"
        with patch.object(scp, "booted_digest", return_value=None):
            scp.run(self.opts)
        self.assertEqual(self.post.call_count, 3)
        self.assertNotIn(self.code, self.output.getvalue())
        self.assertIn(hashlib.sha256(self.pub).hexdigest(), self.output.getvalue())

    def test_expired_challenge_is_never_reported(self):
        self.pair()
        self.post.side_effect = None
        self.post.return_value = {"nonce": self.nonce, "expiresAt": 1}
        with patch.object(scp, "inventory", return_value={}), self.assertRaises(scp.Failure):
            scp.run(self.opts)
        self.assertEqual(self.post.call_count, 2)

    def test_bad_confirmation_never_saves_enrollment(self):
        self.post.side_effect = None
        self.post.return_value = {"id": self.device, "status": "pending", "fingerprint": "0" * 64}
        with self.assertRaises(scp.Failure):
            scp.run(self.opts)
        self.assertFalse((self.opts.state_dir / "device.json").exists())

    def test_refuse_external_origin_and_unsafe_state(self):
        self.opts.origin = "https://example.invalid"
        with self.assertRaises(scp.Failure):
            scp.run(self.opts)
        self.opts.origin = scp.ORIGIN
        self.opts.state_dir.symlink_to(self.root)
        with self.assertRaises(scp.Failure):
            scp.run(self.opts)
        self.post.assert_not_called()

    def test_refuse_readable_private_key(self):
        self.pair()
        (self.opts.state_dir / "inventory.pem").chmod(0o644)
        with self.assertRaises(scp.Failure):
            scp.run(self.opts)
        self.post.assert_called_once()

    def test_oci_only_from_booted_deployment(self):
        digest = "sha256:" + "a" * 64
        with patch.object(scp.subprocess, "run") as runner:
            obj = {"status": {"booted": {"image": {"imageDigest": digest}}}}
            runner.return_value.stdout = json.dumps(obj)
            self.assertEqual(scp.booted_digest(), digest)
            runner.return_value.stdout = json.dumps(obj).replace("booted", "staged")
            self.assertIsNone(scp.booted_digest())
            runner.side_effect = PermissionError()
            self.assertIsNone(scp.booted_digest())
            self.assertEqual(runner.call_args.args[0], ["/usr/bin/bootc", "status", "--json"])

    def test_secure_boot_unknown(self):
        with patch.object(scp, "SECURE_BOOT") as efi:
            for raw, expected in [(b"", None), (b"aaaa\x00", False), (b"aaaa\x01", True)]:
                efi.read_bytes.return_value = raw
                self.assertIs(scp.secure_boot(), expected)
            efi.read_bytes.side_effect = PermissionError()
            self.assertIsNone(scp.secure_boot())


class TransportTests(unittest.TestCase):
    def test_mtls_required(self):
        with self.assertRaises(scp.Failure):
            scp.post(None, "/v1/me/challenges", {})

    @patch.object(scp, "private")
    @patch.object(scp.ssl.SSLContext, "load_cert_chain")
    def test_no_redirects_or_insecure_tls(self, chain, private):
        with patch.object(scp.http.client, "HTTPSConnection") as client:
            client.return_value.getresponse.return_value.status = 302
            with self.assertRaises(scp.Failure):
                scp.post(["/local/client.crt", "/local/client.key"], "/v1/enroll", {})
            chain.assert_called_once_with("/local/client.crt", "/local/client.key", password=b"")
            private.assert_called_once_with(Path("/local/client.key"))
            client.assert_called_once()
            client.return_value.request.assert_called_once()
            self.assertIn("yubiOS-SCP", client.return_value.request.call_args.args[3]["User-Agent"])
            ctx = client.call_args.kwargs["context"]
            self.assertTrue(ctx.check_hostname)
            self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
            self.assertEqual(ctx.minimum_version, ssl.TLSVersion.TLSv1_3)

    def test_no_arbitrary_route_or_privileged_mode(self):
        with self.assertRaises(scp.Failure):
            scp.post(None, "/v1/apply", {})
        with patch.object(os, "geteuid", return_value=0), self.assertRaises(scp.Failure):
            scp.run(None)


if __name__ == "__main__":
    unittest.main()
