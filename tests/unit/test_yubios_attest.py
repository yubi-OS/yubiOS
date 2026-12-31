#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""
End-to-end verification suite for yubiOS-attest (library, systemd/D-Bus daemon,
CLI client, single-use pairing code, hardware PKCS#11 vs test sim PIV policy,
observed runtime enforcement flags, Cloud Assured Node 2-node quorum enforcement,
and single-use quorum challenge anti-replay).
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
ATTEST_DIR = ROOT_DIR / "usr/lib/yubiOS/attest"
DAEMON_BIN = ATTEST_DIR / "yubios-attestd"
CLI_BIN = ATTEST_DIR / "yubios-attest-cli"

sys.path.insert(0, str(ATTEST_DIR))
import yubios_attest as ya


class TestYubiOSAttestEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="yubios-attest-e2e-"))
        cls.env = os.environ.copy()
        cls.env["YUBIOS_ATTEST_PIV_MODE"] = "sim"

        cls.ssh_key = cls.tmp_root / "id_yubico_ed25519_sk"
        subprocess.run(
            ["ssh-keygen", "-t", "ed25519", "-N", "", "-C", "yubikey-piv-9a@yubiOS", "-f", str(cls.ssh_key)],
            check=True, capture_output=True,
        )
        cls.env["YUBIOS_ATTEST_TEST_SSH_KEY"] = str(cls.ssh_key)

        try:
            agent_sock = cls.tmp_root / "ssh_agent.sock"
            agent_res = subprocess.run(
                ["ssh-agent", "-a", str(agent_sock), "-s"],
                check=True, capture_output=True, text=True,
            )
            for line in agent_res.stdout.splitlines():
                if line.startswith("SSH_AUTH_SOCK="):
                    cls.env["SSH_AUTH_SOCK"] = line.split("=", 1)[1].split(";", 1)[0]
                elif line.startswith("SSH_AGENT_PID="):
                    cls.env["SSH_AGENT_PID"] = line.split("=", 1)[1].split(";", 1)[0]
            subprocess.run(["ssh-add", str(cls.ssh_key)], env=cls.env, check=True, capture_output=True)
        except Exception:
            cls.env.pop("SSH_AUTH_SOCK", None)

        cls.sysroot = cls.tmp_root / "sysroot"
        (cls.sysroot / "sys/kernel/security/tpm0").mkdir(parents=True, exist_ok=True)
        (cls.sysroot / "sys/kernel/security/tpm0/binary_bios_measurements").write_bytes(b"\x00\x01\x02\x03TCG_EVENTLOG")
        (cls.sysroot / "sys/firmware/efi/efivars").mkdir(parents=True, exist_ok=True)
        (cls.sysroot / "sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c").write_bytes(
            b"\x06\x00\x00\x00\x01"
        )
        (cls.sysroot / "sys/firmware/efi/efivars/SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c").write_bytes(
            b"\x06\x00\x00\x00\x00"
        )
        (cls.sysroot / "proc").mkdir(parents=True, exist_ok=True)
        (cls.sysroot / "proc/cmdline").write_text("root=LABEL=yubios-root ro composefs=8f4e2b9a1c3d5e7f\n")
        (cls.sysroot / "proc/mounts").write_text("composefs / composefs ro,relatime,verity 0 0\n")
        (cls.sysroot / "proc/modules").write_text("tpm_ftpm_tee 16384 0 - Live 0x0000000000000000\n")
        (cls.sysroot / "run/yubiOS").mkdir(parents=True, exist_ok=True)
        (cls.sysroot / "run/yubiOS/chipsec.status").write_text("RESULT=PASSED\n")
        cls.env["YUBIOS_ATTEST_SYSROOT"] = str(cls.sysroot)

        cls.notify_sock_path = cls.tmp_root / "sd_notify.sock"
        cls.notify_sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        cls.notify_sock.bind(str(cls.notify_sock_path))
        cls.notify_sock.settimeout(5.0)

        cls.alpha_state = cls.tmp_root / "alpha_state"
        cls.alpha_run = cls.tmp_root / "alpha_run"
        cls.alpha_sock = cls.alpha_run / "attest.sock"

        cls.beta_state = cls.tmp_root / "beta_state"
        cls.beta_run = cls.tmp_root / "beta_run"
        cls.beta_sock = cls.beta_run / "attest.sock"

        cls.cloud_state = cls.tmp_root / "cloud_state"
        cls.cloud_run = cls.tmp_root / "cloud_run"
        cls.cloud_sock = cls.cloud_run / "attest.sock"

        env_alpha = cls.env.copy()
        env_alpha["NOTIFY_SOCKET"] = str(cls.notify_sock_path)

        env_cloud = cls.env.copy()
        env_cloud["YUBIOS_NODE_ROLE"] = "cloud-vtpm"
        env_cloud["YUBIOS_ATTEST_REQUIRE_PAIR_QUORUM"] = "1"
        env_cloud["YUBIOS_ARCH"] = "arm64"

        cls.proc_alpha = subprocess.Popen(
            [
                sys.executable, str(DAEMON_BIN),
                "--state-dir", str(cls.alpha_state),
                "--run-dir", str(cls.alpha_run),
                "--host-id", "yubios-host-alpha",
                "--tpm-mode", "sim",
                "--piv-mode", "sim",
                "--sysroot", str(cls.sysroot),
                "--os-version", "45.20261114.0",
            ],
            env=env_alpha,
        )
        cls.proc_beta = subprocess.Popen(
            [
                sys.executable, str(DAEMON_BIN),
                "--state-dir", str(cls.beta_state),
                "--run-dir", str(cls.beta_run),
                "--host-id", "yubios-host-beta",
                "--tpm-mode", "sim",
                "--piv-mode", "sim",
                "--sysroot", str(cls.sysroot),
                "--os-version", "45.20261114.0",
            ],
            env=cls.env,
        )
        cls.proc_cloud = subprocess.Popen(
            [
                sys.executable, str(DAEMON_BIN),
                "--state-dir", str(cls.cloud_state),
                "--run-dir", str(cls.cloud_run),
                "--host-id", "yubios-cloud-gcp-c4a-01",
                "--node-role", "cloud-vtpm",
                "--require-pair-quorum",
                "--tpm-mode", "sim",
                "--piv-mode", "sim",
                "--sysroot", str(cls.sysroot),
                "--os-version", "45.20261114.0",
            ],
            env=env_cloud,
        )

        ready_msg = cls.notify_sock.recv(1024).decode("utf-8")
        assert "READY=1" in ready_msg, f"Expected READY=1 from sd_notify, got {ready_msg}"

        for sock in (cls.alpha_sock, cls.beta_sock, cls.cloud_sock):
            for _ in range(50):
                if sock.exists():
                    break
                time.sleep(0.1)
            assert sock.exists(), f"Daemon socket {sock} did not appear"

        cls.mock_ssh = cls.tmp_root / "mock-ssh"
        cls.mock_ssh.write_text(
            f"""#!/usr/bin/env bash
if [[ "$*" != *"ForwardAgent=no"* ]]; then
  echo "SECURITY FAIL: ForwardAgent=no missing from ssh invocation: $*" >&2
  exit 99
fi
unset SSH_AUTH_SOCK
exec "{sys.executable}" "{CLI_BIN}" --socket "{cls.beta_sock}" stdio-peer
"""
        )
        cls.mock_ssh.chmod(0o755)

    @classmethod
    def tearDownClass(cls):
        for p in (
            getattr(cls, "proc_alpha", None),
            getattr(cls, "proc_beta", None),
            getattr(cls, "proc_cloud", None),
        ):
            if p:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except Exception:
                    p.kill()
        if hasattr(cls, "notify_sock"):
            cls.notify_sock.close()
        if cls.env.get("SSH_AGENT_PID"):
            subprocess.run(["ssh-agent", "-k"], env=cls.env, capture_output=True)
        shutil.rmtree(cls.tmp_root, ignore_errors=True)

    def _run_cli(self, sock: Path, args: list) -> dict:
        res = subprocess.run(
            [sys.executable, str(CLI_BIN), "--socket", str(sock)] + args,
            env=self.env,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"CLI {args} failed ({res.returncode}): {res.stderr}\n{res.stdout}")
        return json.loads(res.stdout)

    def _rpc_raw(self, sock: Path, method: str, params: dict) -> dict:
        req = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(str(sock))
            s.sendall((json.dumps(req) + "\n").encode("utf-8"))
            return json.loads(s.recv(65536).decode("utf-8"))

    def test_01_dbus_introspect_and_status(self):
        resp = self._rpc_raw(self.alpha_sock, "org.freedesktop.DBus.Introspectable.Introspect", {})["result"]
        self.assertTrue(resp["ok"])
        self.assertIn("org.yubios.Attest1", resp["xml"])
        self.assertEqual(resp["peer_cred"]["uid"], os.getuid())

        st = self._run_cli(self.alpha_sock, ["status"])
        self.assertEqual(st["host_id"], "yubios-host-alpha")
        self.assertEqual(st["piv_mode"], "sim")
        self.assertTrue(st["ssh_agent_key_present"])
        self.assertEqual(len(st["pcr_sha256"]), 8)

    def test_02_local_attest_with_piv_and_ssh_agent(self):
        out_file = self.tmp_root / "local_bundle.json"
        res = self._run_cli(self.alpha_sock, ["local-attest", "--ssh-agent", "--out", str(out_file)])
        self.assertTrue(out_file.exists())
        self.assertEqual(res["verification"]["status"], "PAIRED_AND_PINNED")
        self.assertTrue(res["verification"]["piv_verified"])
        self.assertTrue(res["verification"]["ssh_agent_verified"])
        self.assertEqual(res["verification"]["tpms_attest"]["magic"], 0xFF544347)

    def test_03_single_use_pairing_and_replay_rejection(self):
        pair_init = self._run_cli(self.beta_sock, ["pair-init", "--peer", "yubios-host-alpha"])
        code = pair_init["pairing_code"]
        self.assertTrue(code.startswith("YUBI-"))

        pair_res = self._run_cli(
            self.alpha_sock,
            [
                "pair-ssh",
                "--peer", "yubios-host-beta",
                "--code", code,
                "--ssh-target", "root@yubios-host-beta",
                "--ssh-cmd", str(self.mock_ssh),
            ],
        )
        self.assertEqual(pair_res["mutual_pairing"], "ESTABLISHED")
        self.assertEqual(pair_res["responder_verified_initiator"]["status"], "PAIRED_AND_PINNED")
        self.assertTrue(pair_res["responder_verified_initiator"]["piv_verified"])
        self.assertTrue(pair_res["responder_verified_initiator"]["ssh_agent_verified"])
        self.assertEqual(pair_res["initiator_verified_responder"]["status"], "PAIRED_AND_PINNED")
        self.assertTrue(pair_res["initiator_verified_responder"]["piv_verified"])

        with self.assertRaises(RuntimeError) as ctx:
            self._run_cli(
                self.alpha_sock,
                [
                    "pair-ssh",
                    "--peer", "yubios-host-beta",
                    "--code", code,
                    "--ssh-target", "root@yubios-host-beta",
                    "--ssh-cmd", str(self.mock_ssh),
                ],
            )
        self.assertIn("Invalid or unknown single-use pairing code", str(ctx.exception))

    def test_04_mutual_verify_and_tamper_rollback_detection(self):
        ver1 = self._run_cli(
            self.alpha_sock,
            [
                "mutual-verify",
                "--peer", "yubios-host-beta",
                "--ssh-target", "root@yubios-host-beta",
                "--ssh-cmd", str(self.mock_ssh),
            ],
        )
        self.assertEqual(ver1["mutual_attestation"], "VERIFIED")
        self.assertEqual(ver1["responder_verified_initiator"]["audit_count"], 2)
        self.assertEqual(ver1["initiator_verified_responder"]["audit_count"], 2)

        beta_pin_on_alpha = self.alpha_state / "peers/yubios-host-beta.json"
        pin_data = json.loads(beta_pin_on_alpha.read_text())
        orig_ver = pin_data["pinned_os_version"]
        pin_data["pinned_os_version"] = "99.99999999.0"
        beta_pin_on_alpha.write_text(json.dumps(pin_data, indent=2))
        try:
            with self.assertRaises(RuntimeError) as ctx:
                self._run_cli(
                    self.alpha_sock,
                    [
                        "mutual-verify",
                        "--peer", "yubios-host-beta",
                        "--ssh-target", "root@yubios-host-beta",
                        "--ssh-cmd", str(self.mock_ssh),
                    ],
                )
            self.assertIn("OS version downgrade detected", str(ctx.exception))
        finally:
            pin_data["pinned_os_version"] = orig_ver
            beta_pin_on_alpha.write_text(json.dumps(pin_data, indent=2))

        beta_pcr_file = self.beta_state / "tpm_pcr_state.json"
        beta_pcrs = json.loads(beta_pcr_file.read_text())
        orig_pcr11 = beta_pcrs["11"]
        beta_pcrs["11"] = "deadbeef" * 8
        beta_pcr_file.write_text(json.dumps(beta_pcrs, indent=2))
        try:
            with self.assertRaises(RuntimeError) as ctx:
                self._run_cli(
                    self.alpha_sock,
                    [
                        "mutual-verify",
                        "--peer", "yubios-host-beta",
                        "--ssh-target", "root@yubios-host-beta",
                        "--ssh-cmd", str(self.mock_ssh),
                    ],
                )
            self.assertIn("Measured-boot PCR 11 drift detected", str(ctx.exception))
        finally:
            beta_pcrs["11"] = orig_pcr11
            beta_pcr_file.write_text(json.dumps(beta_pcrs, indent=2))

    def test_05_systemd_units_and_lex_sort_compliance(self):
        svc_txt = (ROOT_DIR / "usr/lib/systemd/system/yubiOS-attestd.service").read_text()
        sock_txt = (ROOT_DIR / "usr/lib/systemd/system/yubiOS-attestd.socket").read_text()
        required_directives = [
            "ConditionSecurity=measured-os",
            "Type=notify",
            "ProtectSystem=strict",
            "ProtectHome=yes",
            "PrivateTmp=yes",
            "NoNewPrivileges=yes",
            "CapabilityBoundingSet=",
            "RestrictFileSystems=~@network",
            "DevicePolicy=closed",
            "DeviceAllow=/dev/tpmrm0 rw",
            "MemoryDenyWriteExecute=yes",
            "SystemCallFilter=@system-service",
            "IPAddressDeny=any",
        ]
        for d in required_directives:
            self.assertIn(d, svc_txt, f"Missing hardening directive: {d}")
        self.assertIn("ConditionSecurity=measured-os", sock_txt)
        self.assertIn("PassCredentials=yes", sock_txt)
        self.assertGreater("yubiOS-attest.conf", "static-nodes-permissions.conf")

    def test_06_production_piv_rejects_software_keys_and_sim_bundles(self):
        prod_dir = self.tmp_root / "prod_piv_state"
        yk_prod = ya.YubiKeyStrongBox(prod_dir, piv_slot="9a", piv_mode="pkcs11")
        self.assertFalse(yk_prod.piv_priv.exists())
        with self.assertRaises(RuntimeError) as ctx:
            yk_prod.sign_piv(b"test-payload")
        self.assertIn("pkcs11", str(ctx.exception).lower())

        sim_dir = self.tmp_root / "sim_piv_state"
        yk_sim = ya.YubiKeyStrongBox(sim_dir, piv_slot="9a", piv_mode="sim")
        sim_block = yk_sim.sign_piv(b"test-payload")
        self.assertEqual(sim_block["piv_mode"], "sim")
        self.assertTrue(ya.YubiKeyStrongBox.verify_piv(b"test-payload", sim_block, allow_sim_piv=True))
        with self.assertRaises(ValueError) as vctx:
            ya.YubiKeyStrongBox.verify_piv(b"test-payload", sim_block, allow_sim_piv=False)
        self.assertIn("piv_mode=sim", str(vctx.exception))

    def test_07_observed_os_enforced_flags_require_runtime_evidence(self):
        empty_sysroot = self.tmp_root / "empty_sysroot"
        empty_sysroot.mkdir(parents=True, exist_ok=True)
        core = ya.AttestDaemonCore(
            state_dir=self.tmp_root / "flags_state",
            run_dir=self.tmp_root / "flags_run",
            host_id="flags-test",
            tpm_mode="sim",
            piv_mode="pkcs11",
            sysroot=empty_sysroot,
        )
        flags_empty = core.get_os_enforced_flags(auth_sock="")
        self.assertEqual(flags_empty & ya.OS_FLAG_MEASURED_OS, 0)
        self.assertEqual(flags_empty & ya.OS_FLAG_SECURE_BOOT_ENFORCED, 0)
        self.assertEqual(flags_empty & ya.OS_FLAG_DM_VERITY_ACTIVE, 0)
        self.assertEqual(flags_empty & ya.OS_FLAG_CHIPSEC_PASSED, 0)
        self.assertEqual(flags_empty & ya.OS_FLAG_NO_VFIO_ENFORCED, 0)

        efivars = empty_sysroot / "sys/firmware/efi/efivars"
        efivars.mkdir(parents=True, exist_ok=True)
        (efivars / "SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c").write_bytes(b"\x06\x00\x00\x00\x01")
        self.assertEqual(core.get_os_enforced_flags(auth_sock="") & ya.OS_FLAG_SECURE_BOOT_ENFORCED, 0)
        (efivars / "SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c").write_bytes(b"\x06\x00\x00\x00\x00")
        self.assertNotEqual(core.get_os_enforced_flags(auth_sock="") & ya.OS_FLAG_SECURE_BOOT_ENFORCED, 0)

        (empty_sysroot / "proc").mkdir(parents=True, exist_ok=True)
        (empty_sysroot / "proc/cmdline").write_text("composefs=deadbeef1234\n")
        (empty_sysroot / "proc/mounts").write_text("/dev/sda2 / ext4 rw,relatime 0 0\n")
        self.assertEqual(core.get_os_enforced_flags(auth_sock="") & ya.OS_FLAG_DM_VERITY_ACTIVE, 0)
        (empty_sysroot / "proc/mounts").write_text("composefs / composefs ro,relatime,verity 0 0\n")
        self.assertNotEqual(core.get_os_enforced_flags(auth_sock="") & ya.OS_FLAG_DM_VERITY_ACTIVE, 0)

        (empty_sysroot / "run/yubiOS").mkdir(parents=True, exist_ok=True)
        (empty_sysroot / "run/yubiOS/chipsec.status").write_text("RESULT=FAILED\n")
        self.assertEqual(core.get_os_enforced_flags(auth_sock="") & ya.OS_FLAG_CHIPSEC_PASSED, 0)
        (empty_sysroot / "run/yubiOS/chipsec.status").write_text("RESULT=PASSED\n")
        self.assertNotEqual(core.get_os_enforced_flags(auth_sock="") & ya.OS_FLAG_CHIPSEC_PASSED, 0)

    def test_08_cloud_vtpm_to_local_strongbox_pair_quorum_attestation(self):
        cloud_st = self._run_cli(self.cloud_sock, ["status"])
        self.assertEqual(cloud_st["host_id"], "yubios-cloud-gcp-c4a-01")
        self.assertEqual(cloud_st["node_role"], "cloud-vtpm")
        self.assertTrue(cloud_st["require_pair_quorum"])
        self.assertEqual(cloud_st["arch"], "arm64")

        # 1. Verify single-peer pairing (pair-ssh / PairBeginResponder) is rejected on the Cloud Assured Node
        c_single = self._run_cli(self.cloud_sock, ["pair-init", "--peer", "yubios-host-alpha"])
        with self.assertRaises(RuntimeError) as sctx:
            self._run_cli(
                self.alpha_sock,
                [
                    "pair-ssh",
                    "--peer", "yubios-cloud-gcp-c4a-01",
                    "--code", c_single["pairing_code"],
                    "--peer-sock", str(self.cloud_sock),
                ],
            )
        self.assertIn("2-of-2 Local StrongBox Pair quorum", str(sctx.exception))

        # 2. Cloud Node issues a single-use pairing code for the 2-node Local StrongBox Pair (alpha + beta)
        c_init = self._run_cli(self.cloud_sock, ["pair-init", "--peer", "yubios-host-alpha+yubios-host-beta"])
        code = c_init["pairing_code"]

        pair_res = self._run_cli(
            self.alpha_sock,
            [
                "pair-cloud-quorum",
                "--code", code,
                "--cloud-peer", "yubios-cloud-gcp-c4a-01",
                "--partner-sock", str(self.beta_sock),
                "--cloud-sock", str(self.cloud_sock),
            ],
        )
        self.assertEqual(pair_res["cloud_quorum_pairing"], "ESTABLISHED")
        self.assertEqual(pair_res["cloud_node_role"], "cloud-vtpm")
        self.assertTrue(pair_res["cloud_verified_node_a"]["piv_verified"])
        self.assertTrue(pair_res["cloud_verified_node_b"]["piv_verified"])
        self.assertEqual(pair_res["node_a_verified_cloud_vtpm"]["status"], "PAIRED_AND_PINNED")
        self.assertEqual(pair_res["node_b_verified_cloud_vtpm"]["status"], "PAIRED_AND_PINNED")

        # 3. Run continuous triadic verification (verify-cloud-quorum): Local StrongBox Pair <-> Cloud vTPM
        ver_res = self._run_cli(
            self.alpha_sock,
            [
                "verify-cloud-quorum",
                "--cloud-peer", "yubios-cloud-gcp-c4a-01",
                "--partner-sock", str(self.beta_sock),
                "--cloud-sock", str(self.cloud_sock),
            ],
        )
        self.assertEqual(ver_res["cloud_quorum_attestation"], "VERIFIED")
        self.assertTrue(len(ver_res["challenge_id"]) == 32)
        self.assertEqual(ver_res["quorum_audit_count"], 2)
        self.assertEqual(ver_res["node_a_verified_cloud_vtpm"]["status"], "VERIFIED_AGAINST_PIN")
        self.assertEqual(ver_res["node_b_verified_cloud_vtpm"]["status"], "VERIFIED_AGAINST_PIN")

        # 4. Verify single-use quorum challenge enforcement:
        #    (a) Forged/unissued challenge_id must fail closed
        forged_resp = self._rpc_raw(
            self.cloud_sock,
            "org.yubios.Attest1.RespondCloudQuorumChallenge",
            {
                "challenge_id": "00" * 16,
                "node_a_id": "yubios-host-alpha",
                "node_b_id": "yubios-host-beta",
                "nonce_a": "aa" * 32,
                "nonce_b": "bb" * 32,
                "cloud_nonce": "cc" * 32,
                "bundle_a": {},
                "bundle_b": {},
            },
        )
        self.assertIn("error", forged_resp)
        self.assertIn("Unknown, expired, or already-consumed", forged_resp["error"]["message"])

        #    (b) Issued challenge_id is burned on first use; a second attempt or wrong pair fails closed
        issued = self._rpc_raw(
            self.cloud_sock,
            "org.yubios.Attest1.IssueCloudQuorumChallenge",
            {"node_a_id": "yubios-host-alpha", "node_b_id": "yubios-host-beta"},
        )["result"]
        wrong_pair_resp = self._rpc_raw(
            self.cloud_sock,
            "org.yubios.Attest1.RespondCloudQuorumChallenge",
            {
                "challenge_id": issued["challenge_id"],
                "node_a_id": "yubios-host-beta",
                "node_b_id": "yubios-host-alpha",
                "nonce_a": "aa" * 32,
                "nonce_b": "bb" * 32,
                "cloud_nonce": issued["cloud_nonce"],
                "bundle_a": {},
                "bundle_b": {},
            },
        )
        self.assertIn("error", wrong_pair_resp)
        self.assertIn("was issued for", wrong_pair_resp["error"]["message"])

        #    (c) Replaying the same challenge_id after that failed attempt also fails closed (single-use burn)
        replay_resp = self._rpc_raw(
            self.cloud_sock,
            "org.yubios.Attest1.RespondCloudQuorumChallenge",
            {
                "challenge_id": issued["challenge_id"],
                "node_a_id": "yubios-host-alpha",
                "node_b_id": "yubios-host-beta",
                "nonce_a": "aa" * 32,
                "nonce_b": "bb" * 32,
                "cloud_nonce": issued["cloud_nonce"],
                "bundle_a": {},
                "bundle_b": {},
            },
        )
        self.assertIn("error", replay_resp)
        self.assertIn("Unknown, expired, or already-consumed", replay_resp["error"]["message"])

        # 5. Negative test: Tampering with the Cloud Node's vTPM PCR 11 (UKI digest) MUST fail closed on the Local Pair
        cloud_pcr_file = self.cloud_state / "tpm_pcr_state.json"
        cloud_pcrs = json.loads(cloud_pcr_file.read_text())
        orig_pcr11 = cloud_pcrs["11"]
        cloud_pcrs["11"] = "cafebabe" * 8
        cloud_pcr_file.write_text(json.dumps(cloud_pcrs, indent=2))
        try:
            with self.assertRaises(RuntimeError) as ctx:
                self._run_cli(
                    self.alpha_sock,
                    [
                        "verify-cloud-quorum",
                        "--cloud-peer", "yubios-cloud-gcp-c4a-01",
                        "--partner-sock", str(self.beta_sock),
                        "--cloud-sock", str(self.cloud_sock),
                    ],
                )
            self.assertIn("Measured-boot PCR 11 drift detected", str(ctx.exception))
        finally:
            cloud_pcrs["11"] = orig_pcr11
            cloud_pcr_file.write_text(json.dumps(cloud_pcrs, indent=2))



class TestRuntimeIntegrityEvidence(unittest.TestCase):
    """ADR-035 / OMN-205: evidence_version 2 runtime-integrity fields (IMA log digest +
    TPM-bypass, /usr upper manifest digest + count, /usr read-only) are signed into the
    bundle, verified fail-closed, and stay backward compatible with v1 bundles."""

    ZERO_AGG = "10 " + "a1" * 20 + " ima-ng sha256:" + "0" * 64 + " boot_aggregate\n"
    REAL_AGG = "10 " + "b2" * 20 + " ima-ng sha256:" + "3f" * 32 + " boot_aggregate\n"
    EXEC_LINE = "10 " + "c3" * 20 + " ima-ng sha256:" + "4e" * 32 + " /usr/bin/true\n"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="yubios-attest-ri-"))
        self.sysroot = self.tmp / "sysroot"
        (self.sysroot / "sys/kernel/security/ima").mkdir(parents=True)
        (self.sysroot / "run/yubiOS").mkdir(parents=True)
        (self.sysroot / "proc").mkdir(parents=True)
        self.ima_log = self.sysroot / "sys/kernel/security/ima/ascii_runtime_measurements"
        self.ima_log.write_text(self.ZERO_AGG + self.EXEC_LINE)
        self.manifest = "bin/yubios-day2\tf\t" + "5a" * 32 + "\t755\t0\t0\n" + "lib/old.so\tc\twhiteout\t0\t0\t0\n"
        (self.sysroot / "run/yubiOS/usr-upper.manifest").write_text(self.manifest)
        self.upper_sha = ya.hashlib.sha256(self.manifest.encode()).hexdigest()
        (self.sysroot / "run/yubiOS/usr-upper.sha256").write_text(self.upper_sha + "\n")
        (self.sysroot / "proc/mounts").write_text(
            "composefs / composefs ro,relatime,verity 0 0\n"
            "overlay /usr overlay ro,relatime,lowerdir=/run/yubiOS/ab/usr-b/lower:/run/yubiOS/ab/usr-base 0 0\n"
        )
        self.core = self._core("ri-node", "ri_state", "ri_run")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _core(self, host, state, run):
        return ya.AttestDaemonCore(
            state_dir=self.tmp / state,
            run_dir=self.tmp / run,
            host_id=host,
            tpm_mode="sim",
            piv_mode="sim",
            sysroot=self.sysroot,
        )

    def _bundle(self, core=None):
        core = core or self.core
        return core.create_attestation_bundle(
            challenge_hex="11" * 32, challenge_index_hex="22" * 32, include_piv=True
        )

    def _verify(self, bundle, verifier=None, **kw):
        verifier = verifier or self._core("ri-verifier", "v_state", "v_run")
        return verifier.verify_and_pin_bundle(
            bundle,
            expected_challenge_hex="11" * 32,
            expected_challenge_index_hex="22" * 32,
            peer_id="ri-node",
            allow_tofu=True,
            require_piv=True,
            **kw,
        )

    def test_evidence_fields_tpm_bypass_and_ro_usr(self):
        ev = self.core.get_runtime_integrity_evidence()
        self.assertEqual(tuple(ev), ya.RUNTIME_INTEGRITY_KEYS)
        self.assertEqual(ev["ima_ascii_sha256"], ya.hashlib.sha256(self.ima_log.read_bytes()).hexdigest())
        self.assertIs(ev["ima_tpm_bypass"], True)
        self.assertEqual(ev["usr_upper_sha256"], self.upper_sha)
        self.assertEqual(ev["usr_upper_count"], 2)
        self.assertIs(ev["usr_ro_enforced"], True)
        st = self.core.get_status(auth_sock="")
        self.assertEqual(st["evidence_version"], 2)
        self.assertEqual(st["runtime_integrity"], ev)
        self.assertEqual(st["protocol_version"], ya.PROTOCOL_VERSION)

    def test_evidence_tpm_bound_rw_usr_and_missing_files(self):
        self.ima_log.write_text(self.REAL_AGG + self.EXEC_LINE)
        (self.sysroot / "proc/mounts").write_text(
            "composefs / composefs ro,relatime,verity 0 0\noverlay /usr overlay rw,relatime 0 0\n"
        )
        ev = self.core.get_runtime_integrity_evidence()
        self.assertIs(ev["ima_tpm_bypass"], False)
        self.assertIs(ev["usr_ro_enforced"], False)
        self.ima_log.unlink()
        (self.sysroot / "run/yubiOS/usr-upper.manifest").unlink()
        (self.sysroot / "run/yubiOS/usr-upper.sha256").unlink()
        (self.sysroot / "proc/mounts").write_text("composefs / composefs ro,relatime,verity 0 0\n")
        ev = self.core.get_runtime_integrity_evidence()
        self.assertEqual(ev["ima_ascii_sha256"], "")
        self.assertIsNone(ev["ima_tpm_bypass"])
        self.assertEqual(ev["usr_upper_sha256"], "")
        self.assertEqual(ev["usr_upper_count"], 0)
        self.assertIs(ev["usr_ro_enforced"], True)  # no /usr mount: composefs / is ro

    def test_v2_bundle_signs_and_verifies_runtime_integrity(self):
        b = self._bundle()
        self.assertEqual(b["evidence_version"], 2)
        for key in ya.RUNTIME_INTEGRITY_KEYS:
            self.assertIn(key, b)
        core_json = json.loads(ya.AttestDaemonCore._bundle_signing_bytes(b))
        self.assertEqual(core_json["usr_upper_sha256"], self.upper_sha)
        res = self._verify(b)
        self.assertEqual(res["status"], "PAIRED_AND_PINNED")
        self.assertEqual(res["runtime_integrity"]["usr_upper_count"], 2)

    def test_tampered_runtime_integrity_breaks_piv_signature(self):
        for key, val in (("usr_upper_sha256", "00" * 32), ("usr_ro_enforced", False),
                         ("ima_tpm_bypass", False), ("usr_upper_count", 0)):
            b = self._bundle()
            b[key] = val
            with self.assertRaises(Exception, msg=key):
                self._verify(b)

    def test_stripped_runtime_integrity_fails_closed(self):
        b = self._bundle()
        del b["usr_upper_sha256"]
        with self.assertRaises(ValueError) as ctx:
            self._verify(b)
        self.assertIn("missing 'usr_upper_sha256'", str(ctx.exception))
        b = self._bundle()
        for key in ("evidence_version",) + ya.RUNTIME_INTEGRITY_KEYS:
            del b[key]
        with self.assertRaises(Exception):
            self._verify(b)  # downgrade to v1 changes the signed bytes

    def test_v1_bundle_still_verifies(self):
        b = self._bundle()
        for key in ("evidence_version",) + ya.RUNTIME_INTEGRITY_KEYS:
            del b[key]
        b["piv_attestation"] = self.core.yk.sign_piv(ya.AttestDaemonCore._bundle_signing_bytes(b))
        core_json = json.loads(ya.AttestDaemonCore._bundle_signing_bytes(b))
        self.assertNotIn("evidence_version", core_json)
        self.assertNotIn("usr_upper_sha256", core_json)
        res = self._verify(b)
        self.assertEqual(res["status"], "PAIRED_AND_PINNED")
        self.assertIsNone(res["runtime_integrity"])
        with self.assertRaises(ValueError):
            self._verify(self._bundle_v1_copy(b), require_usr_ro=True)

    def _bundle_v1_copy(self, b):
        return json.loads(json.dumps(b))

    def test_optional_policy_flags(self):
        verifier = self._core("ri-verifier", "p_state", "p_run")
        res = self._verify(self._bundle(), verifier=verifier, require_usr_ro=True,
                           allowed_usr_upper_sha256=[self.upper_sha])
        self.assertTrue(res["ok"])
        with self.assertRaises(ValueError) as ctx:
            self._verify(self._bundle(), verifier=verifier, allowed_usr_upper_sha256=["ab" * 32])
        self.assertIn("not in the allowed set", str(ctx.exception))
        (self.sysroot / "proc/mounts").write_text("overlay /usr overlay rw,relatime 0 0\n")
        with self.assertRaises(ValueError) as ctx:
            self._verify(self._bundle(), verifier=verifier, require_usr_ro=True)
        self.assertIn("not mounted read-only", str(ctx.exception))

    def test_malformed_runtime_integrity_types_rejected(self):
        b = self._bundle()
        b["usr_upper_count"] = -1
        with self.assertRaises(ValueError):
            ya.AttestDaemonCore.validate_runtime_integrity(b)
        b = self._bundle()
        b["usr_upper_sha256"] = "not-hex"
        with self.assertRaises(ValueError):
            ya.AttestDaemonCore.validate_runtime_integrity(b)
        b = self._bundle()
        b["evidence_version"] = "2"
        with self.assertRaises(ValueError):
            ya.AttestDaemonCore._bundle_signing_bytes(b)


if __name__ == "__main__":
    unittest.main(verbosity=2)
