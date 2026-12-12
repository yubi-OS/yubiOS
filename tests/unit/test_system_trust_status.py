#!/usr/bin/env python3
import json
import os
import pathlib
import subprocess
import tempfile
import unittest
from typing import Optional

SCRIPT = pathlib.Path(__file__).resolve().parent / "system-trust-status.sh"
if not SCRIPT.exists():
    SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "usr/lib/yubiOS/system-trust-status.sh"


def write_efivar(root: pathlib.Path, name: str, val: int) -> None:
    efidir = root / "sys/firmware/efi/efivars"
    efidir.mkdir(parents=True, exist_ok=True)
    (efidir / name).write_bytes(b"\x07\x00\x00\x00" + bytes([val]))


class SystemTrustStatusTests(unittest.TestCase):
    def run_probe(self, root: pathlib.Path, *args: str) -> str:
        env = os.environ.copy()
        env["YUBIOS_TRUST_SYSROOT"] = str(root)
        res = subprocess.run(
            ["bash", str(SCRIPT), *args],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        return res.stdout

    def test_all_verified_when_evidence_present(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_efivar(root, "SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c", 1)
            write_efivar(root, "SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c", 0)
            write_efivar(root, "StubPcrKernelImage-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f", 1)
            (root / "dev").mkdir(parents=True, exist_ok=True)
            (root / "dev/tpmrm0").write_text("")
            (root / "proc").mkdir(parents=True, exist_ok=True)
            (root / "proc/cmdline").write_text("root=UUID=1234 ro composefs=990ebc2678ff3dbca3f0143c8d5f1a15\n")
            (root / "proc/mounts").write_text("composefs / composefs ro,relatime,verity 0 0\n")
            (root / "run").mkdir(parents=True, exist_ok=True)
            (root / "run/ostree-booted").write_text("")
            (root / "var/lib/yubiOS/secureboot").mkdir(parents=True, exist_ok=True)
            (root / "var/lib/yubiOS/.enrolled").write_text("")
            # enroll-sb.sh KEYDIR (fvf46/fvf47): /var/lib/yubiOS/secureboot, not the legacy sb/
            (root / "var/lib/yubiOS/secureboot/db.crt").write_text("CERT")
            (root / "etc/yubico").mkdir(parents=True, exist_ok=True)
            (root / "etc/yubico/u2f_keys").write_text("yubios:KH1,PK1,es256,+presence\n")

            out = self.run_probe(root)
            self.assertIn("FIRMWARE_STATUS=Verified", out)
            self.assertIn("FIRMWARE_CLASS=verified", out)
            self.assertIn("BOOT_IMAGE_STATUS=Verified", out)
            self.assertIn("BOOT_IMAGE_CLASS=verified", out)
            self.assertIn("root-mount=composefs", out)
            self.assertIn("OWNER_KEY_STATUS=Verified", out)
            self.assertIn("OWNER_KEY_CLASS=verified", out)

            j = json.loads(self.run_probe(root, "--json"))
            self.assertEqual(j["firmware"]["status"], "Verified")
            self.assertEqual(j["boot_image"]["status"], "Verified")
            self.assertEqual(j["owner_key"]["status"], "Verified")

    def test_unreadable_setupmode_and_unmounted_composefs_not_verified(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            # SecureBoot=1 present, but SetupMode efivar is unreadable/absent -> MUST NOT be Verified or display SetupMode=0
            write_efivar(root, "SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c", 1)
            # composefs= present in /proc/cmdline, but / is mounted as ext4 (not composefs) -> MUST NOT be Verified
            (root / "proc").mkdir(parents=True, exist_ok=True)
            (root / "proc/cmdline").write_text("root=UUID=1234 ro composefs=990ebc2678ff3dbca3f0143c8d5f1a15\n")
            (root / "proc/mounts").write_text("/dev/sda2 / ext4 rw,relatime 0 0\n")

            out = self.run_probe(root)
            self.assertIn("FIRMWARE_STATUS=Unverified", out)
            self.assertIn("FIRMWARE_CLASS=warning", out)
            self.assertIn("SetupMode=unknown", out)
            self.assertNotIn("SetupMode=0", out)

            self.assertIn("BOOT_IMAGE_STATUS=Unverified", out)
            self.assertIn("BOOT_IMAGE_CLASS=warning", out)
            self.assertIn("root-mount=ext4", out)

    def test_unverified_and_chipsec_failed_states(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "run/yubiOS").mkdir(parents=True, exist_ok=True)
            (root / "run/yubiOS/chipsec-firstboot.status").write_text("RESULT=FAILED\n")
            out = self.run_probe(root)
            self.assertIn("FIRMWARE_STATUS=Failed", out)
            self.assertIn("FIRMWARE_CLASS=failed", out)
            self.assertIn("SecureBoot=unknown", out)
            self.assertIn("SetupMode=unknown", out)
            self.assertIn("BOOT_IMAGE_STATUS=Unmeasured", out)
            self.assertIn("OWNER_KEY_STATUS=Not Enrolled", out)


def owner_fixture(root: pathlib.Path, *, enrolled: bool = True, cert: str = "",
                  u2f_keys: "Optional[str]" = None, u2f_mode: int = 0o600,
                  marker: "Optional[str]" = None, luks: bool = False, homed: bool = False) -> None:
    state = root / "var/lib/yubiOS"
    state.mkdir(parents=True, exist_ok=True)
    if enrolled:
        (state / ".enrolled").write_text("")
    if cert:
        p = state / cert
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("CERT")
    if u2f_keys is not None:
        (root / "etc/yubico").mkdir(parents=True, exist_ok=True)
        f = root / "etc/yubico/u2f_keys"
        f.write_text(u2f_keys)
        f.chmod(u2f_mode)
    if marker is not None:
        m = state / ".pam-u2f-enrolled"
        m.write_text(marker)
        m.chmod(0o644)
    if luks:
        (state / ".luks-enrolled").write_text("")
    if homed:
        (state / ".homed-enrolled").write_text("")


def owner_lines(out: str) -> dict:
    return dict(l.split("=", 1) for l in out.splitlines() if l.startswith("OWNER_KEY_"))


class OwnerKeyPartialRegressionTests(unittest.TestCase):
    """fvf46/fvf47: GNOME System Trust showed a yellow "Partial" owner key on fully
    enrolled boards (helper probed sb/db.crt, and u2f_keys is 0600 root)."""

    def probe(self, root: pathlib.Path) -> dict:
        env = os.environ.copy()
        env["YUBIOS_TRUST_SYSROOT"] = str(root)
        res = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, check=True)
        return owner_lines(res.stdout)

    def _restore(self, root: pathlib.Path) -> None:
        f = root / "etc/yubico/u2f_keys"
        if f.exists():
            f.chmod(0o600)

    def test_fvf46_state_secureboot_cert_and_unreadable_authfile_is_verified(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            owner_fixture(root, cert="secureboot/db.crt", u2f_keys="yubios:KH,PK,es256,+presence+pin\n",
                          u2f_mode=0o000, marker="yubios\n", luks=True, homed=True)
            try:
                o = self.probe(root)
            finally:
                self._restore(root)
            self.assertEqual(o["OWNER_KEY_STATUS"], "Verified")
            self.assertEqual(o["OWNER_KEY_CLASS"], "verified")
            for tok in ("enrolled=yes", "PIV-9a=enrolled", "PAM-U2F=enrolled", "LUKS-FIDO2=enrolled", "homed-FIDO2=enrolled"):
                self.assertIn(tok, o["OWNER_KEY_DETAIL"].split())

    def test_der_cert_alone_counts_as_piv_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            owner_fixture(root, cert="secureboot/yubiOS-db.cer")
            o = self.probe(root)
            self.assertEqual(o["OWNER_KEY_STATUS"], "Verified")
            self.assertIn("PIV-9a=enrolled", o["OWNER_KEY_DETAIL"])

    def test_legacy_sb_path_is_not_required(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            owner_fixture(root, cert="secureboot/db.crt")
            self.assertFalse((root / "var/lib/yubiOS/sb").exists())
            o = self.probe(root)
            self.assertEqual(o["OWNER_KEY_STATUS"], "Verified")

    def test_legacy_sb_path_still_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            owner_fixture(root, cert="sb/db.crt")
            self.assertEqual(self.probe(root)["OWNER_KEY_STATUS"], "Verified")

    def test_world_readable_marker_alone_is_pam_u2f_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            owner_fixture(root, u2f_keys="yubios:KH,PK\n", u2f_mode=0o600, marker="yubios\n")
            o = self.probe(root)
            self.assertEqual(o["OWNER_KEY_STATUS"], "Verified")
            self.assertIn("PAM-U2F=enrolled", o["OWNER_KEY_DETAIL"])
            self.assertNotIn("PIV-9a", o["OWNER_KEY_DETAIL"])

    @unittest.skipIf(os.geteuid() == 0, "root can read a 0000 file; needs an unprivileged runner")
    def test_unreadable_authfile_without_marker_or_cert_is_partial(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            owner_fixture(root, u2f_keys="yubios:KH,PK\n", u2f_mode=0o000)
            try:
                o = self.probe(root)
            finally:
                self._restore(root)
            self.assertEqual(o["OWNER_KEY_STATUS"], "Partial")
            self.assertEqual(o["OWNER_KEY_CLASS"], "warning")
            self.assertEqual(o["OWNER_KEY_DETAIL"], "enrolled=yes")

    def test_enrolled_only_is_partial(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            owner_fixture(root, u2f_keys="# no users yet\n", marker="# none\n")
            o = self.probe(root)
            self.assertEqual(o["OWNER_KEY_STATUS"], "Partial")
            self.assertEqual(o["OWNER_KEY_DETAIL"], "enrolled=yes")

    def test_evidence_without_enrolled_marker_is_partial(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            owner_fixture(root, enrolled=False, cert="secureboot/db.crt", marker="yubios\n")
            o = self.probe(root)
            self.assertEqual(o["OWNER_KEY_STATUS"], "Partial")
            self.assertTrue(o["OWNER_KEY_DETAIL"].startswith("enrolled=no"))

    def test_nothing_is_not_enrolled(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            o = self.probe(root)
            self.assertEqual(o["OWNER_KEY_STATUS"], "Not Enrolled")
            self.assertEqual(o["OWNER_KEY_DETAIL"], "enrolled=no")


REPO = pathlib.Path(__file__).resolve().parents[2]
GCC_RELEASE = "https://github.com/yubi-OS/gnome-control-center/releases/download/v51.2.1-yubios.2"
GCC_PINS = {
    "gnome-control-center-51.2.1-3.yubios.fc45.x86_64.rpm": (
        "e4c8a61586155cc106c1643e94e32b2bc0a26885f3d4f1be3bb856f6bd0b77d5",
        "d0a3ca87c93b8dd862e7e73bf36c10172f160ccc382bed2d178078c9becd5fb97b36085164a779f14313a1efe41caf6ee838bee8c4b879c143c952730f45140f",
    ),
    "gnome-control-center-51.2.1-3.yubios.fc45.aarch64.rpm": (
        "73fb91b5e3b06069a465a5b53e9d1d7dcb8f3b61e56e8269ac452dde3ca47125",
        "9ee85d083b0b2f9edf3a0ce59af1acb7e1eb377a68940137efd0c9de7a2891785c0b1231d6a048278f82d712faf1b55c84111c93d8cbbb219419ba09ebfed449",
    ),
    "gnome-control-center-filesystem-51.2.1-3.yubios.fc45.noarch.rpm": (
        "acc53a61a67ceafd7ff1103ae785700e33aa62c040723f83ac4715f0c05b484e",
        "efa578a30e1c5bf940163ec12349d9bfacec8ecadcee053cafb641e1cf0174b2a46979af4c73101ce19ffc4bfefe9219b828362de5bb4a4b7d44f50e76b9c7d7",
    ),
}
UCM_HIFI = "usr/share/alsa/ucm2/Rockchip/rk3588-es8316/HiFi.conf"
WP_DROPIN = "usr/share/wireplumber/wireplumber.conf.d/50-yubios-rk3588-hdmi-audio.conf"


def wp_block(text: str, match: str) -> str:
    start = text.index(match)
    nxt = text.find("matches = [", start)
    return text[start:] if nxt == -1 else text[start:nxt]


@unittest.skipUnless((REPO / "Containerfile").exists(), "repo checkout not available")
class ImageWiringTests(unittest.TestCase):
    """Static checks: System Trust RPM pin (OMN-193) and RK3588 audio wiring (OMN-194)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.containerfile = (REPO / "Containerfile").read_text()
        cls.pinned = (REPO / "PINNED.md").read_text()

    def test_gnome_control_center_release_rpms_pinned(self) -> None:
        cf = self.containerfile
        self.assertIn(f'gcc_base="{GCC_RELEASE}"', cf)
        self.assertIn('"${gcc_base}/gnome-control-center-51.2.1-3.yubios.fc45.${gcc_arch}.rpm"', cf)
        self.assertIn('"${gcc_base}/gnome-control-center-filesystem-51.2.1-3.yubios.fc45.noarch.rpm"', cf)
        for sha256, sha512 in GCC_PINS.values():
            self.assertIn(sha256, cf)
            self.assertIn(sha512, cf)
        self.assertIn("sha256sum --check --strict /tmp/gcc.sha256", cf)
        self.assertIn("sha512sum --check --strict /tmp/gcc.sha512", cf)
        self.assertIn("rpm -Uvh --nodigest --nosignature --nodeps /tmp/gcc-fs.rpm && \\\n"
                      "    rpm -Uvh --nodigest --nosignature /tmp/gcc.rpm && \\\n", cf)
        self.assertNotIn("rpm -Uvh --nodigest --nosignature /tmp/gcc.rpm /tmp/gcc-fs.rpm", cf)
        # System Trust desktop entry re-categorised in place right after the main RPM install
        desktop = "/usr/share/applications/gnome-system-trust-panel.desktop"
        self.assertIn("rpm -Uvh --nodigest --nosignature /tmp/gcc.rpm && \\\n"
                      f"    sed -i 's/X-GNOME-SystemSettings;/HardwareSettings;X-GNOME-DevicesSettings;/g' {desktop} && \\\n"
                      f"    grep -q 'X-GNOME-DevicesSettings;' {desktop} && \\\n"
                      f"    ! grep -q 'X-GNOME-SystemSettings' {desktop} && \\\n", cf)
        self.assertIn("[ \"$(rpm -q --qf '%{VERSION}-%{RELEASE} ' gnome-control-center gnome-control-center-filesystem)\" = '51.2.1-3.yubios.fc45 51.2.1-3.yubios.fc45 ' ]", cf)
        self.assertIn("test -f /usr/share/applications/gnome-system-trust-panel.desktop", cf)
        self.assertIn("test -f /usr/share/icons/hicolor/scalable/apps/org.gnome.Settings-system-trust-symbolic.svg", cf)
        # installed after the dnf block and after Antimony, before the config overlay
        self.assertLess(cf.index("test -x /usr/lib/opt/antimony/chrome"), cf.index('gcc_base="'))
        self.assertLess(cf.index('gcc_base="'), cf.index("COPY usr/ /usr/"))

    def test_pinned_md_lists_release_assets(self) -> None:
        section = self.pinned.split("## yubi-OS Release Binaries", 1)[1].split("\n## ", 1)[0]
        for name, (sha256, sha512) in GCC_PINS.items():
            row = next((l for l in section.splitlines() if f"{GCC_RELEASE}/{name}" in l), None)
            self.assertIsNotNone(row, name)
            self.assertIn("28f9899455cc3ee9ea736c0dead6abb2843475fe", row)
            self.assertIn(sha256, row)
            self.assertIn(sha512, row)

    def test_pipewire_pulse_installed_and_user_units_enabled(self) -> None:
        cf = self.containerfile
        self.assertRegex(cf, r"\n\s+pipewire-alsa \\\n\s+pipewire-pulseaudio \\\n")
        self.assertIn(
            "RUN systemctl preset-all && \\\n    systemctl --global enable pipewire.socket pipewire-pulse.socket wireplumber.service && \\\n",
            cf,
        )

    def test_es8316_ucm_override_has_no_jack_control(self) -> None:
        hifi = (REPO / UCM_HIFI).read_text()
        self.assertNotIn("JackControl", hifi)
        self.assertIn('SectionDevice."Headphones"', hifi)
        self.assertIn('SectionDevice."Headset"', hifi)
        self.assertIn(f"test -f /{UCM_HIFI} && ! grep -q 'JackControl' /{UCM_HIFI}", self.containerfile.replace(" && \\\n    !", " && !"))
        self.assertLess(self.containerfile.index("COPY usr/ /usr/"), self.containerfile.index(f"test -f /{UCM_HIFI}"))

    def test_wireplumber_dropin_single_canonical_copy(self) -> None:
        self.assertNotIn("/etc/wireplumber", self.containerfile)
        wp = (REPO / WP_DROPIN).read_text()
        self.assertNotIn("api.alsa.auto-profile", wp)
        self.assertNotIn("api.alsa.auto-port", wp)
        self.assertNotIn("node.pause-on-idle", wp)
        hdmi_card = wp_block(wp, '"~alsa_card.platform-hdmi*"')
        self.assertIn("api.acp.auto-profile = false", hdmi_card)
        self.assertIn("api.acp.auto-port = false", hdmi_card)
        analog_card = wp_block(wp, '"~alsa_card.platform-analog-sound*"')
        for prop in ("api.alsa.use-acp = true", "api.alsa.use-ucm = true", "api.acp.auto-profile = false",
                     "api.acp.auto-port = false", 'device.profile = "HiFi"'):
            self.assertIn(prop, analog_card)
        hdmi_node = wp_block(wp, '"~alsa_output.platform-hdmi*"')
        self.assertNotIn("session.suspend-timeout-seconds", hdmi_node)
        for node in ('"~alsa_output.platform-hdmi*"', '"~alsa_output.platform-analog-sound*"'):
            blk = wp_block(wp, node)
            for prop in ('audio.format = "S16LE"', "audio.rate = 48000", "audio.channels = 2", 'audio.position = "FL,FR"'):
                self.assertIn(prop, blk)

    def test_rk3588_usb_root_hubs_kept_active(self) -> None:
        rules = (REPO / "usr/lib/udev/rules.d/90-yubios-rk3588-usb.rules").read_text()
        self.assertIn(
            'ACTION=="add", SUBSYSTEM=="usb", ATTR{idVendor}=="1d6b", KERNELS=="fc400000.usb|fcd00000.usb", ATTR{power/control}="on"',
            rules,
        )


if __name__ == "__main__":
    unittest.main()
