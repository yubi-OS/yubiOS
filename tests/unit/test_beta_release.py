# SPDX-License-Identifier: LGPL-2.1-or-later
"""Offline regression tests for the two distinct OMN-215 decisions."""
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("beta", ROOT / "scripts/verify-beta-gates.py")
beta = importlib.util.module_from_spec(spec)
spec.loader.exec_module(beta)
SHA = "a" * 40
TAG = "v0.9.0-beta.1"


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir()
        self.g8 = beta.Gate("G8", "test")
        self.g8.facts.update(tiers={"OMN-215": "P1", "OMN-46": "P0"}, status={"Closed": ["OMN-46"]})
        self.runs = {
            i: dict(id=i, run_attempt=2, path=".github/workflows/" + name, head_sha=SHA,
                    event="workflow_dispatch", status="completed", conclusion="success")
            for i, name in [(1, "yubiOS-ci.yml"), (2, "ci_mkosi-installer.yml")]
        }
        ids = [f"G{i}" for i in range(1, 14)] + ["R1", "R2", "R3", "O1", "O2", "O3", "O4"]
        self.report = dict(phase="preflight", release_tag=TAG, sha=SHA, run_id="1", run_attempt="2",
                           ok=True, network=True, skipped=[], gates=[dict(id=i, ok=True) for i in ids])
        self.jobs = [dict(name="Keyless-sign and attach media to " + TAG, conclusion="success",
                          started_at="2026-12-27T12:00:00Z", completed_at="2026-12-27T12:30:00Z")]
        self.names = ["SHA256SUMS", "SHA256SUMS.sigstore.json"]
        for board in ("rock5b-rk3588", "rockpro64-rk3399", "x86_64-uefi"):
            self.jobs.append(dict(name=f"Self-service media ({board}, owner-setup-mode)", conclusion="success"))
            self.names.extend(f"yubios-{board}{s}" for s in (".MANIFEST.txt", ".img.zst", ".img.zst.sigstore.json"))
        self.created = "2026-12-27T12:05:00Z"
        self.target = SHA
        self.downloaded = []

    def api(self, path):
        return {
            f"git/ref/tags/{TAG}": {"object": {"type": "tag", "sha": "b" * 40}},
            "git/tags/" + "b" * 40: {"object": {"type": "commit", "sha": self.target}},
            "actions/runs/1": self.runs[1], "actions/runs/2": self.runs[2],
            "actions/runs/2/attempts/2/jobs?per_page=100": {"jobs": self.jobs},
        }[path]

    def output(self, cmd, **kwargs):
        if cmd[:2] == ["git", "rev-parse"]:
            return SHA
        if cmd[:2] == ["git", "status"]:
            return b""
        self.assertEqual(cmd[:4], ["gh", "release", "view", TAG])
        return json.dumps(dict(tagName=TAG, assets=[dict(name=n, size=10, state="uploaded", createdAt=self.created)
                                                    for n in self.names]))

    def download(self, cmd, **kwargs):
        self.assertEqual(cmd[:4], ["gh", "run", "download", "1"])
        name = cmd[cmd.index("--name") + 1]
        self.downloaded.append(name)
        (Path(cmd[-1]) / f"{name}.json").write_text(json.dumps(self.report))

    def verify(self):
        with patch.object(beta, "github_json", self.api), patch.object(subprocess, "check_output", self.output), \
                patch.object(subprocess, "run", self.download):
            return beta.o5_release(self.root, TAG, SHA, 1, 2)

    def test_readiness_cannot_skip_its_own_row(self):
        self.assertFalse(beta.r2_gate_status(self.g8).ok)
        self.g8.facts["status"]["Closed"].append("OMN-215")
        self.assertTrue(beta.r2_gate_status(self.g8).ok)
        self.g8.facts["tiers"].pop("OMN-215")
        self.assertFalse(beta.r2_gate_status(self.g8).ok)

    def test_registers_only_count_live_beta_rows(self):
        todo = self.root / "docs/TODO.md"
        blockers = self.root / "docs/BLOCKERS.md"
        todo.write_text("## Beta (v0.9.0-beta.1) Gate Tracking\n- [x] P1: Done\n- [ ] P2: later\n")
        blockers.write_text("## Active Blockers\n| ID | Area |\n|---|---|\n## History\n| B-BETA-P0 | Past |\n")
        self.assertTrue(beta.r3_registers(self.root).ok)
        blockers.write_text(blockers.read_text().replace("## History", "| B-BETA-P1 | Cut |\n## History"))
        self.assertFalse(beta.r3_registers(self.root).ok)
        todo.write_text(todo.read_text() + "- [ ] P0: hardware\n")
        self.assertEqual(len(beta.r3_registers(self.root).errors), 2)

    def test_rehearsal_must_include_same_implementation(self):
        real = subprocess.check_output

        def contents(url, headers):
            path = url.split("/contents/")[1].split("?")[0]
            blob = real(["git", "hash-object", "--no-filters", path], cwd=ROOT, text=True).strip()
            return 200, json.dumps({"sha": blob})

        g = beta.Gate("O4", "test")
        with patch.object(beta, "http", contents):
            beta.check_rehearsal(ROOT, self.runs[1], g)
        self.assertTrue(g.ok, g.errors)
        with patch.object(beta, "http", return_value=(200, '{"sha":"older"}')):
            beta.check_rehearsal(ROOT, self.runs[1], g)
        self.assertFalse(g.ok)

    def test_self_deferral_ends_with_preflight(self):
        def fake(url, headers):
            self.assertIn("head_sha=" + SHA, url)
            runs = [] if "/yubiOS-ci.yml/" in url else [dict(id=2, conclusion="success", head_sha=SHA)]
            return 200, json.dumps(dict(workflow_runs=runs))

        ref = "yubi-OS/yubiOS/.github/workflows/yubiOS-ci.yml@refs/heads/main"
        with patch.dict(os.environ, GITHUB_WORKFLOW_REF=ref, GITHUB_SHA=SHA), patch.object(beta, "http", fake):
            self.assertTrue(beta.o4_ci(ROOT, self.g8, SHA).ok)
            self.assertFalse(beta.o4_ci(ROOT, self.g8, SHA, final=True).ok)
            with patch.object(beta, "cut_rule_workflows", return_value=["yubiOS-ci.yml"]):
                self.assertFalse(beta.o4_ci(ROOT, self.g8, SHA).ok)

    def test_final_requires_both_architectures(self):
        result = self.verify()
        self.assertTrue(result.ok, result.errors)
        self.assertEqual(self.downloaded, ["beta-gates-amd64", "beta-gates-arm64"])
        self.download = lambda *args, **kwargs: None
        self.assertFalse(self.verify().ok)

    def test_wrong_tag_target_or_dispatch(self):
        self.target = "c" * 40
        self.assertFalse(self.verify().ok)
        self.target = SHA
        for change in (dict(event="push"), dict(status="in_progress"), dict(conclusion="failure"),
                       dict(head_sha="b" * 40), dict(path=".github/workflows/other.yml")):
            with self.subTest(change=change), patch.dict(self.runs[1], change):
                self.assertFalse(self.verify().ok)

    def test_incomplete_or_stale_receipt(self):
        for change in (dict(phase="offline"), dict(network=False), dict(skipped=["O4"]), dict(run_id="9"),
                       dict(run_attempt="1"), dict(release_tag="v9.9.9"), dict(sha="c" * 40),
                       dict(gates=self.report["gates"][:-1]), dict(ok=False)):
            with self.subTest(change=change), patch.dict(self.report, change):
                self.assertFalse(self.verify().ok)
        self.report["gates"][0]["ok"] = False
        self.assertFalse(self.verify().ok)

    def test_skipped_or_missing_media_proofs(self):
        for job in self.jobs:
            with patch.dict(job, conclusion="skipped"):
                self.assertFalse(self.verify().ok)
        self.created = "2026-12-20T12:05:00Z"
        self.assertFalse(self.verify().ok)
        self.created = "2026-12-27T12:05:00Z"
        self.names.remove("SHA256SUMS.sigstore.json")
        self.assertFalse(self.verify().ok)

    def test_split_media(self):
        name = "yubios-rock5b-rk3588.img.zst"
        self.names.remove(name)
        self.names.extend(name + suffix for suffix in (".parts.sha256", ".part00", ".part01", ".part02"))
        self.assertTrue(self.verify().ok)
        self.names.remove(name + ".part01")
        self.assertFalse(self.verify().ok)


if __name__ == "__main__":
    unittest.main()
