# ARM64 `fvf50` (ROCK 5B) and `fvf51` (RockPro64) Production `:latest` Proof and RPMB Forensics (2026-12-16)

Status: evidence record
Date: 2026-12-16 (hardware runs captured 2026-12-15 and 2026-12-16 UTC)
Boards: Radxa ROCK 5B (`rock5b-rk3588`, 16 GiB) and Pine64 RockPro64 v2.1 (`rockpro64-rk3399`, 4 GiB)
Commit: `yubi-OS/yubiOS@main` `c3bb081e6fb51d24b3a0d786b10e94a164a02018` (2026-12-15 07:02 UTC, Merge PR #345)
Flash runs: `49525329171` (ROCK 5B, `fvf50`) and `49491990588` (RockPro64, `fvf51`), both `ci_flash-device-e2e.yml` at `c3bb081e`, conclusion `success`
Image: `docker.io/0mniteck/yubios:latest` resolved to `sha256:11815701f7fadbc37317fe7053e8bb5d8f6161c87c11ecfb584a16ee4ce51127`; both flash runs print `[yubiOS] FLASH_IMAGE_CHANNEL=production tag=:latest`
Image build: `yubiOS-ci.yml` run `49484795056` at `c3bb081e` (success)
Logs: [`refs/logs/fvf50-rk3588-latest-production-2026-12-16.log`](logs/fvf50-rk3588-latest-production-2026-12-16.log) (4,443 lines) and [`refs/logs/fvf51-rk3399-latest-production-2026-12-16.log`](logs/fvf51-rk3399-latest-production-2026-12-16.log) (5,284 lines)
Contract: [docs/BETA.md](../docs/BETA.md)
Previous record: [refs/arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md](arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md) (`:dev` channel)

Line numbers below (`L<n>`) refer to the committed logs. Both logs keep the line count of the raw UART capture, so a line number here also matches the attended capture.

## Contents

1. [Summary](#summary)
2. [Log sanitization and secret scan](#log-sanitization-and-secret-scan)
3. [Firmware and image identity](#firmware-and-image-identity)
4. [Boot 1: production enrollment](#boot-1-production-enrollment)
5. [Boot 2: owner Secure Boot and desktop session](#boot-2-owner-secure-boot-and-desktop-session)
6. [RPMB forensics: `key-not-programmed` and the unreachable ROCK 5B eMMC](#rpmb-forensics-key-not-programmed-and-the-unreachable-rock-5b-emmc)
7. [Base-image mirror fallback is live (OMN-214)](#base-image-mirror-fallback-is-live-omn-214)
8. [Findings F1, F2, F4, F5 and the Wave 1 fixes](#findings-f1-f2-f4-f5-and-the-wave-1-fixes)
9. [Other observations](#other-observations)
10. [Gate impact](#gate-impact)
11. [Source files](#source-files)

## Summary

| Area | ROCK 5B (`fvf50`) | RockPro64 v2.1 (`fvf51`) |
|---|---|---|
| Channel | `ENROLL_WIZARD_START channel=production` (L1410) | `ENROLL_WIZARD_START channel=production` (L1859) |
| 5-step enrollment | PASS, `ENROLL_COMPLETE user=yubios` (L2163) | PASS, `ENROLL_COMPLETE user=yubios` (L2641) |
| `PK_null.auth` purge | `PK_NULL_PURGED removed=4 dirs=3` (L1534) | `PK_NULL_PURGED removed=4 dirs=3` (L1983) |
| Lockdown at enroll | `SB_LOCKDOWN_OK context=enroll` with `pk_null_leftovers=0 private_keys=0 replay=rejected:ci_pk_null,owner_pk_stale,unauth_delete` (L1538) | same fields (L1987) |
| Re-sign | `SB_RESIGN_OK images=4 signer=db` (L1576) | `SB_RESIGN_OK images=4 signer=db` (L2025) |
| LUKS2 target | `/dev/mmcblk1p3`, 229.8 GiB; the fitted eMMC module does not enumerate (`-110` on `fe2e0000`) | `/dev/mmcblk1p3`, 110.6 GiB; `Ignoring foreign LUKS /dev/mmcblk2p3 (not on boot disk /dev/mmcblk1)` (L2045) |
| Recovery key on serial | `[recovery key hidden on serial]` (L1766, L1879) | `[recovery key hidden on serial]` (L2217, L2351) |
| Lockdown at boot 2 | `SB_LOCKDOWN_OK context=boot setupmode=0 secureboot=1` (L4014) | same (L4846) |
| Boot 2 preflight | `usr_mount=ro usr_upper=sha256:e3b0c44298fc1c14 audit=1` (L4015) | same (L4847) |
| Session | `user@60345.service`, `session-2.scope` (L4026 to L4032) | `user@60345.service`, `session-2.scope` (L4858 to L4864) |
| Shutdown | `reboot: Power down` (L4443) | `reboot: Power down` (L5284) |
| RPMB | `rpmb_devs=none rpmb_counter=no-emmc` (as printed by `c3bb081e`; module fitted but unreachable, now `emmc_status=unreachable-or-unseated`) | `rpmb_devs=mmcblk2rpmb rpmb_counter=key-not-programmed` |

Both boards pass the full production flow on `:latest`: attended 5/5 enrollment, owner Secure Boot lockdown at enrollment and again at boot, FIDO2 LUKS2 unlock, a read-only `/usr` overlay with an empty upper layer, `audit=1`, `systemd-homed` plus GNOME Wayland login as UID `60345`, and a clean power-down. No unit failed to start in any of the four boots, and no job timed out.

## Log sanitization and secret scan

The committed logs come from the attended captures `fvf50-ea39696b` and `fvf51-399d5107`. Changes from the capture:

- ANSI CSI and OSC escape sequences, NUL bytes and carriage returns were removed.
- The 15 OSC `3008` systemd context fragments per log (they carry `machineid=` and `bootid=` values) were removed inline. Line count is unchanged.
- Leftover SGR fragments that lost their `ESC` byte (`[0;38:5:245m`, `[0;1;38:5:185m`, 36 in `fvf50`, 42 in `fvf51`) were removed inline.
- Leftover `78` prefixes from `ESC 7` and `ESC 8` cursor save and restore were removed (3 lines in `fvf50`, 2 lines in `fvf51`).
- Four `fvf50` lines of undecodable boot-ROM output at the baud switch (L1, L2, L2632, L2633) were replaced with a `[serial line noise removed: N bytes ...]` marker.

Scan of the committed files (2026-12-16):

| Check | `fvf50` | `fvf51` |
|---|---|---|
| NUL bytes | 0 | 0 |
| Other C0 control bytes, including `ESC` | 0 | 0 |
| SGR remnants (`[0;...m`) | 0 | 0 |
| U+FFFD replacement characters | 0 | 0 |
| `[recovery key hidden on serial]` markers | 2 | 2 |
| systemd recovery-key pattern (8 groups of 8 modhex characters) | 0 | 0 |
| PIN, password or passphrase values | 0 | 0 |
| PEM blocks, tokens | 0 | 0 |
| `machineid=` / OSC `3008` | 0 / 0 | 0 / 0 |
| sha256 | `1f1ae38697b86a9b177f366070b4a41670237e1a7d57a3c91b0dd1ff712b1eaf` | `99113f300a4881938830e8c9f2a845cb913b92c78987870de93c353ddbf70290` |

The only PIN text is the wizard hint `Requires PIV PIN (default: 123456)` (L1434, L1883), which names the factory default and no user value. The `ed25519-sk` public key and its SHA256 fingerprint (`fvf50` L2063 and L2101, `fvf51` L2541 and L2579) are public key material. Em dashes inside the logs are verbatim systemd unit descriptions.

## Firmware and image identity

| Item | ROCK 5B (`fvf50`) | RockPro64 (`fvf51`) |
|---|---|---|
| U-Boot | `2027.01-rc2-ge8f34f244cfa` (L3, L17) | `2027.01-rc2-g607afde682ed` (L13, L29), carries the `0003` RK3399 SDHCI divider patch |
| TF-A | `BL31: v2.15.0(release):yubiOS-c3bb081e6fb5...` (L13) | same (L25) |
| fTPM | `YUBIOS_TPM_OK` (L36), `tpm=tpm0+tpmrm0` | `YUBIOS_TPM_OK` (L51), `tpm=tpm0+tpmrm0` |
| Kernel | `7.3.8-300.fc45.aarch64` | `7.3.8-300.fc45.aarch64` |
| composefs digest | `27da7709c05a...69bbaa56` | identical |
| Local OCI commit | manifest `sha256:a7adce4b277e...` (L1572) | manifest `sha256:2209359e121b...` (L2021) |

The composefs digest is identical on both boards, so both ran the same `:latest` image. The local OCI manifests differ because each board signs its own UKI with its own owner key.

## Boot 1: production enrollment

Common sequence on both boards, cited for `fvf50` with the `fvf51` line in brackets:

1. **Secure Boot.** The wizard starts with `channel=production` (L1410 [L1859]). Firmware comes up with `SetupMode=0`, the wizard applies `PK_null.auth` to reach `SetupMode=1` (L1438 [L1887]), mints `db`, `KEK` and `PK` from PIV slot `9a`, then logs `PK_NULL_PURGED removed=4 dirs=3` (L1534 [L1983]), `SB_OWNER_ENROLLED setupmode=0` (L1536 [L1985]) and `SB_LOCKDOWN_OK context=enroll` (L1538 [L1987]). The lockdown line reports `pk/kek/db=owner`, `pk_null_leftovers=0`, `private_keys=0` and `replay=rejected:ci_pk_null,owner_pk_stale,unauth_delete`. `SB_RESIGN_OK images=4 signer=db` covers `systemd-bootaa64`, `BOOTAA64`, the bootc UKI and the IMA MOK variable driver (L1544 to L1576 [L2025]).
2. **LUKS2.** Step 2 picks the partition on the boot disk only. On RockPro64 the fitted eMMC already holds an older LUKS volume, and the wizard logs `Ignoring foreign LUKS /dev/mmcblk2p3 (not on boot disk /dev/mmcblk1)` (L2045) before it creates `mmcblk1p3`. The recovery key is shown on HDMI only; serial prints `[recovery key hidden on serial]` (L1766 [L2217]). FIDO2 enrollment uses `/dev/hidraw1` [`/dev/hidraw8`].
3. **systemd-homed.** UID `60345` (L1907 [L2379]), `Login OK: yes`, recovery key redacted on serial (L1879 [L2351]).
4. **SSH.** `id_ed25519_sk` staged under `/var/lib/yubiOS/ssh/yubios/`. On RockPro64 the operator retyped a mismatched passphrase once (L2525 to L2531).
5. **PAM.** `ENROLL_STEP_OK step=5 name=pam` and `ENROLL_COMPLETE user=yubios` (L2163 [L2641]).

The boot-1 preflight follows enrollment: `BETA_HW_PREFLIGHT soc=rk3588 huk=otp-huk sb=1 setupmode=0 ... rpmb_devs=none rpmb_counter=no-emmc usr_mount=ro usr_upper=sha256:e3b0c44298fc1c14 audit=1` (L2185) and `soc=rk3399 huk=zero-stub-no-rpmb-write ... rpmb_devs=mmcblk2rpmb rpmb_counter=key-not-programmed ...` (L2663). RockPro64 shows a plain `yubios-4513b921 login:` getty prompt (L2671), so no root autologin exists on the production image.

`yubiOS-enroll-backup` and `yubiOS-verify-backup` appear only as printed advice (L2175, L2179 [L2653, L2657]). `yubiOS-upgrade` never runs. OMN-210 and OMN-212 stay open.

## Boot 2: owner Secure Boot and desktop session

1. U-Boot boots `\EFI\BOOT\BOOTAA64.EFI` (L2673 [L3169]). RockPro64 boot 2 follows a power-on reset (L3147), so the owner keys survived a full power cycle in the ESP-file model (ADR-020 amendment).
2. Plymouth starts (L2784 [L3283]). The LUKS2 token asks for the FIDO2 PIN and presence, then `systemd-cryptsetup@crypt` finishes (L3426 to L3470 [L3904 to L3962]). On RockPro64, Bluetooth timeout messages interleave with the PIN prompt (OMN-218).
3. `yubiOS-lvm-usr-overlay` finishes (L3482 [L3974]) and mounts the 3-way `/usr` overlay (`lowerdir=usr-b/lower:usr-base`, `upperdir=usr-a/upper`).
4. `verify-sb-lockdown.sh` logs `SB_LOCKDOWN_OK context=boot setupmode=0 secureboot=1 pk=owner kek=owner db=owner pk_null_leftovers=0 private_keys=0` (L4014 [L4846]).
5. The boot-2 preflight repeats the boot-1 fields: `usr_mount=ro usr_upper=sha256:e3b0c44298fc1c14 audit=1` (L4015 [L4847]). `e3b0c442...` is SHA-256 of an empty manifest, so the `/usr` upper layer held no writes.
6. `systemd-homed` starts (L3891 [L4741]), `gdm.service` starts (L3993 [L4822]), and the `yubios` user session runs as `session-2.scope` with `user@60345.service` (L4026 to L4032 [L4858 to L4864]). `var-home-yubios.mount` unmounts cleanly (L4035 [L4867]) and both boards power down (L4443 [L5284]).

## RPMB forensics: `key-not-programmed` and the unreachable ROCK 5B eMMC

### RockPro64 (`rk3399`): eMMC present, key never programmed

- **The eMMC is enumerated in both phases.** U-Boot lists `mmc@fe330000: 0` (L37). With the `0003` SDHCI divider patch, the `-70` error and the `rpmb_get_dev_info: MMC device 0 init failed` line seen in `fvf45` and `fvf49` are gone; the one remaining `Card did not respond to voltage select! : -110` (L53) comes from the boot manager scanning an empty host. In Linux the preflight reports `rpmb_devs=mmcblk2rpmb` (L2663, L4847) and the wizard sees `/dev/mmcblk2p3` (L2045). The device is the SanDisk `DA4032` 29.1 GiB eMMC (CID `45010044413430333201a60e5043c700`); its kernel enumeration lines are below the serial console log level here and appear in the `fvf45`, `fvf47` and `fvf49` captures.
- **Linux routes RPMB in the kernel.** The image loads `rpmb-core`, `tee`, `optee`, `tpm_ftpm_tee` and `tee_stmm_efi`, ships no `tee-supplicant`, and OP-TEE takes the non-legacy probe path in Linux. No supplicant is needed for RPMB.
- **Why the counter says `key-not-programmed`.** `rotpk-preflight.sh` runs a read-only `mmc rpmb read-counter`. The eMMC answers JEDEC result `0x0007` (authentication key not programmed), which the script maps to `key-not-programmed`. No firmware has ever been allowed to program the key.
- **Why the key must never be programmed on `rk3399`.** OP-TEE derives the RPMB authentication key as `huk_subkey_derive(HUK_SUBKEY_RPMB, CID)`. On `rk3399` the HUK is 16 zero bytes: `platform_rk3399.c` has no `tee_otp_get_hw_unique_key`, so the weak stub in `core/kernel/otp_stubs.c` returns zeros (the board builds with `CFG_INSECURE=y`). The only eFuse block Linux describes (`efuse@ff690000`, with `cpu-id`) is readable from the normal world, and TF-A `secure_sgrf_init()` sets `SGRF_SLV_S_ALL_NS`, so no secret hardware key exists to replace the stub. The CID is world-readable in sysfs and already sits in the `fvf45` capture. A key derived from zero and the CID is therefore a public function of the chip, and RPMB key programming is one-time and irreversible. Setting `CFG_RPMB_WRITE_KEY=y` on this board would lock `DA4032` to a key anyone can compute for its whole life.
- **Four gates refuse it.** (1) The `ci_firmware-rk.yml` policy step fails with `RPMB key programming refused`; (2) the build-step `case` accepts only `rk3588` and `rk3568`; (3) an OP-TEE `conf.h` assertion fails when `CFG_RPMB_WRITE_KEY` is 1 on `rk3399`; (4) `usr/lib/yubiOS/enroll-rpmb.sh` exits `3` on `rk3399`. Wave 1 adds a read-only `rpmb_policy=` field to the `BETA_HW_PREFLIGHT` summary that names this outcome `refused-zero-huk`. The `c3bb081e` logs predate that field.
- **Consequence.** OP-TEE `tee_rpmb_init()` reads the counter with the derived key, gets `AUTH_KEY_NOT_PROGRAMMED`, skips the device because the write-key option is off, and StandaloneMM falls back to its RAM mirror. That matches the ADR-020 amendment: every Beta board runs volatile StandaloneMM with the ESP as the persistence anchor.

### ROCK 5B (`rk3588`): eMMC module fitted, host gets no answer

> **Correction 2026-12-17 (Jenny):** an eMMC module has been installed on this ROCK 5B the whole time. The earlier "no eMMC fitted" reading below was wrong. The `-110` voltage-select failure is most likely a bad or unseated board-to-board connection on the board. `OMN-46` stays open, and the ROCK 5B anti-rollback counter moves to RK3588 OTP (ADR-038).

- In all 18 ROCK 5B captures the only enumerated block device is the SD card (`mmcblk1`). The eMMC host `sdhci fe2e0000` (U-Boot `mmc 0`, Linux `mmc0`) gets no answer from the fitted module: U-Boot prints `Card did not respond to voltage select! : -110` three times and `rpmb_get_dev_info: MMC device 0 init failed` (L38 to L41, again at L2669 to L2672). The `mmc2` command timeouts (L418) belong to the empty `dw_mmc fe2d0000` SDIO host and have nothing to do with RPMB.
- The `c3bb081e` preflight printed `rpmb_devs=none rpmb_counter=no-emmc` (L2185, L4015) because it only looked for an RPMB device. The ADR-038 preflight reports this state as `rpmb_counter=no-rpmb-device rpmb_policy=emmc-unreachable emmc_status=unreachable-or-unseated`.
- `rk3588` has a real HUK: `platform_rk3588.c` reads the OTP HUK and, when it is all-zero, generates one from the TRNG and burns it once (`huk=otp-huk`). Generic CI firmware still builds with `CFG_RPMB_WRITE_KEY=n`. Once the module enumerates it will report `rpmb_policy=ceremony-pending` until an attended, CID-pinned `enroll-rpmb.sh` ceremony build programs it with owner sign-off. That HUK auto-fuse is itself an automatic OTP write; ADR-038 gates it behind an attended ceremony flag in future firmware.

### Next physical step

Reseat the ROCK 5B eMMC module on its board-to-board connector and confirm `mmc@fe2e0000` enumerates a card (or use the PineTab2 onboard eMMC), run the read-only `yubiOS-enroll-rpmb` check, then the CID-pinned ceremony build, then read the write counter before and after a power cut (OMN-46). In parallel, the ROCK 5B anti-rollback counter uses RK3588 OTP words `0x54..0x55` (ADR-038, [refs/omn46-rk3399-rpmb-rk3588-otp-counter-2026-12-16.md](omn46-rk3399-rpmb-rk3588-otp-counter-2026-12-16.md)).

## Base-image mirror fallback is live (OMN-214)

quay.io has already garbage-collected the pinned `fedora-bootc` index, so every build now depends on the `docker.io/0mniteck/build-cache` copy written by `fetch-fedora-bootc-manifest.yml` (ADR-037).

| Check (2026-12-16 22:02 UTC, anonymous) | Result |
|---|---|
| `HEAD quay.io/v2/fedora/fedora-bootc/manifests/sha256:ff2d28f313020e85ccededc1f601a5350a18ab319c9f535d59af06490584c633` | HTTP 404 |
| `HEAD registry-1.docker.io/v2/0mniteck/build-cache/manifests/sha256:ef0ad199...46b2` | HTTP 200 |
| sha256 of the raw index served by the mirror | `ff2d28f313020e85ccededc1f601a5350a18ab319c9f535d59af06490584c633` (byte-identical) |
| Mirror tag | `fedora-bootc-45-ef0ad1997328` |

Builds that pulled the base from the mirror (job logs fetched 2026-12-16; every reference to the digest names `docker.io/0mniteck/build-cache`, none names quay.io):

| Run | Workflow | Commit | Conclusion | Mirror references |
|---|---|---|---|---|
| `49484795056` | `yubiOS-ci.yml` | `c3bb081e6fb5` | success | 179 |
| `49479476330` | `ci_dev_image.yml` | `7c6a2222f9b4` | success | 111 |
| `49479482110` | `ci_assured_image.yml` | `7c6a2222f9b4` | success | 113 |

The fallback is in live use, since quay.io no longer serves the digest. Release gate O1 in `scripts/verify-beta-gates.py` passes through the mirror. The last `fetch-fedora-bootc-manifest.yml` run (`49478775921`, 2026-12-15) was a manual dispatch; the first scheduled run is due Thursday 2026-12-17 09:00 UTC, and OMN-214 closes on that run's anonymous read-back.

## Findings F1, F2, F4, F5 and the Wave 1 fixes

| ID | Finding | Evidence | Root cause | Wave 1 fix |
|---|---|---|---|---|
| F1 | `ldconfig.service` runs on boot 2 as well as boot 1 (23 s to 81 s on SD) | `fvf50` boot 2 L3536 to L3765; `fvf51` boot 2 L4028 to L4597 | `ldconfig.service` has `ConditionNeedsUpdate=/etc`. On boot 2 `/usr` is the 3-way overlay from `usr/lib/yubiOS/ab-etc-merge.sh`, and an overlay root directory reports the upper directory mtime (`/run/yubiOS/ab/usr-a/upper`, created at enrollment). That is newer than the base mtime that `systemd-update-done` stamped into `/etc/.updated` on boot 1. | `ab-etc-merge.sh` pins the upper directory mtime to the base (`touch -c -m -r /run/yubiOS/ab/usr-base /run/yubiOS/ab/usr-a/upper`) before the overlay mount, outside the `ADR-035` block. Boot 1 still runs `ldconfig` once, as every first boot does. |
| F2 | `[FAILED] Failed unmounting run-yubiOS-ab-usr\x2dbase.mount` on every shutdown, both boards (regression from first-shutdown-only in `fvf48`/`fvf49`) | `fvf50` L2520, L4332; `fvf51` L3004, L5164 | `/run/yubiOS/ab/usr-base` is a bind of `/usr` used as the bottom lowerdir. systemd generates a mount unit with default dependencies and stops it in parallel with `yubiOS-lvm-usr-overlay.service`, whose `ExecStop` also runs `umount -l` on the same path, while the live `/usr` overlay still pins it (`EBUSY`). | Remove the racing `umount -l /usr` and `umount -l /run/yubiOS/ab/usr-base` from `ExecStop` and keep usr-base out of the shutdown unmount ordering, so `systemd-shutdown` detaches it in its final loop. |
| F4 | `Failed to preset all unit: Unit /etc/systemd/system/bootloader-update.service is masked` on first boot | `fvf50` L428; `fvf51` L426 | The unit is masked only in `/etc` (by `Containerfile` and `Containerfile.dev`) while the vendor file stays in `/usr/lib`, and first-boot `preset-all` trips on the `/etc` mask. Units masked in both places (geoclue, authselect) stay quiet. | Mask `bootloader-update.service` in `/usr/lib/systemd/system` too, keeping the existing `10-skip-bcvk-virtiofs-root.conf` drop-in that the unit tests require. |
| F5 | `WARN: CHIPSEC first-boot platform check reported WARN` on ARM64 | `fvf50` L1362; `fvf51` L1811 | CHIPSEC platform modules are x86-only, so `run-firstboot-check.sh` can only return `WARN` on `aarch64`. The WARN is structural and says nothing about the firmware. | Add `ConditionArchitecture=x86-64` to `yubiOS-chipsec-firstboot.service` (ADR-024 amendment). `check-enrollment-gate.sh` already treats an absent status file as a skip and exits 0. Boards enrolled before the fix keep the persisted `chipsec-firstboot.status=WARN` until it is removed, because the unit is `ConditionFirstBoot`. |

## Other observations

| ID | Observation | Owner |
|---|---|---|
| F3 | `Failed unmounting var.mount` at shutdown on both boards (`fvf50` L2553, L4383; `fvf51` L3031, L5212); power-down completes every time | watch only |
| F6 | RockPro64 Bluetooth `BCM4345C5` reset timeouts (`-110`) with no AP6256 module fitted, interleaved into the boot-2 PIN prompt (L3917, L3925) | OMN-218 |
| F7 | RockPro64 PCIe gen1 link training timeout on an empty x4 slot (L204 to L205) | OMN-218 |
| F8 | `Re-reading the partition table failed.: Device or resource busy` from `sfdisk` on the mounted boot disk; `partx -u` then succeeds | cosmetic |
| F12 | RockPro64 U-Boot SPI env bad CRC and a zero-size `atf-5` FIT segment | firmware polish |
| F13 | `rk3399` zero HUK, RPMB key never programmed (see the forensics section) | OMN-46, by design |

The production image also clears two OMN-194 and OMN-218 residuals from `fvf48`: no `serial-getty@ttyS0` wait for `dev-ttyS0.device` and no HDMI `ASoC error (-19)` bursts appear on ROCK 5B, and Plymouth shows the boot splash on both boards.

## Gate impact

| Issue | Effect of this record |
|---|---|
| OMN-208 | `rk3399` and `rk3588` `:latest` logs carry `PK_NULL_PURGED`, `SB_LOCKDOWN_OK context=boot` and `replay=rejected:...`, the proof the Gate Status row named. Closed. RPMB-backed persistence stays with OMN-46. |
| OMN-209 | ROCK 5B and RockPro64 `:latest` flash and boot proven with `FLASH_IMAGE_CHANNEL=production` and no autologin. The x86_64 `:latest` leg remains. |
| OMN-46 | RockPro64 `mmc 0` (`DA4032`) initializes in U-Boot and its counter reads back `key-not-programmed` without a write. The RPMB counter proof across a power cut on an OTP-HUK board remains. |
| OMN-45 | Path B scope for Beta signed off by the maintainer on 2026-12-16 (Lane 2 dispatch). The sacrificial-board ROTPK rehearsal stays a GA gate under OMN-36. |
| OMN-194 | Splash check passes on `:latest` on both boards. Closed. |
| OMN-211 | Hardware shows `audit=1`, `usr_mount=ro` and an empty upper manifest on both boards. The VM and board tamper legs remain. |
| OMN-214 | Quay 404 and mirror 200 for the pinned digest, with three green builds through the mirror. The first scheduled run remains. |

## Source files

- [`refs/logs/fvf50-rk3588-latest-production-2026-12-16.log`](logs/fvf50-rk3588-latest-production-2026-12-16.log)
- [`refs/logs/fvf51-rk3399-latest-production-2026-12-16.log`](logs/fvf51-rk3399-latest-production-2026-12-16.log)
- `usr/lib/yubiOS/rotpk-preflight.sh`, `usr/lib/yubiOS/enroll-rpmb.sh`, `usr/lib/yubiOS/verify-sb-lockdown.sh`, `usr/lib/yubiOS/ab-etc-merge.sh`
- `.github/workflows/ci_firmware-rk.yml`, `.github/workflows/fetch-fedora-bootc-manifest.yml`, `.github/workflows/ci_flash-device-e2e.yml`
- [docs/ADR.md](../docs/ADR.md) ADR-019, ADR-020, ADR-024 and ADR-037 amendments
