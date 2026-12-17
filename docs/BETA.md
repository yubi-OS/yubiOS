# yubiOS Beta (v0.9.0-beta.1) Promotion Contract

Last reviewed: 2026-12-17
Status: active release-gate contract
Promotes from: Technical Preview `v0.8.96` at `yubi-OS/yubiOS@main` `e4579e9f4c03`
Promotes to: `v0.9.0-beta.1`
Umbrella issue: [OMN-36](https://linear.app/omni-agent/issue/OMN-36) (Beta root-of-trust umbrella)
Evidence record: [refs/arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md](../refs/arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md)
Production `:latest` record (2026-12-16): [refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md](../refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md)
Tracking: [Linear project yubiOS Beta (v0.9.0-beta.1)](https://linear.app/omni-agent/project/yubios-beta-v090-beta1-00e54c3263a3) and [GitHub ProjectV2 board](https://github.com/orgs/yubi-OS/projects/11)

This file defines what yubiOS must prove before a build is tagged Beta. A gate is closed only when its evidence is in the repo: a merged PR, a green CI run on current `main`, or a dated UART or journal log under `refs/`. Linear state alone doesn't close a gate.

## Contents

1. [Baseline (Technical Preview Verified 2026-12-13)](#baseline-technical-preview-verified-2026-12-13)
2. [Exit Boundary: Technical Preview vs Beta](#exit-boundary-technical-preview-vs-beta)
3. [Supported Hardware Tiers for Beta.1](#supported-hardware-tiers-for-beta1)
4. [Ranked Roadmap (P0 to P3)](#ranked-roadmap-p0-to-p3)
5. [Execution Waves](#execution-waves)
6. [Cut Rule for v0.9.0-beta.1](#cut-rule-for-v090-beta1)
7. [Known Limitations for Beta.1](#known-limitations-for-beta1)
8. [Gate Status](#gate-status)

## Baseline (Technical Preview Verified 2026-12-13)

| Area | Verified state | Evidence |
|---|---|---|
| Source | `main` at `e4579e9f4c03` (2026-12-12 23:24 UTC); latest release `v0.8.96` (2026-12-07) | `yubiOS-ci.yml` run `49039916730` green at `e4579e9f4c03` |
| ARM64 board 1 | Radxa ROCK 5B (`rk3588`, 16 GiB): full 5/5 attended enrollment, owner UEFI Secure Boot second boot, FIDO2 LUKS2, `systemd-homed` GNOME Wayland login | UART log `fvf48`, flash run `49057945778` (`rock5b-rk3588`, `SIGNKEY=test`) |
| ARM64 board 2 | Pine64 RockPro64 v2.1 (`rk3399`, 4 GiB): full 5/5 attended enrollment including Step 5/5 PAM U2F, boot-disk-scoped LUKS2 on `mmcblk1p3`, owner UEFI Secure Boot second boot | UART log `fvf49`, flash run `49044455341` (`rockpro64-rk3399`, `SIGNKEY=test`) |
| x86_64 | UEFI Setup-Mode flash, enroll and re-sign path shipped in PR #335; 5-step enrollment reported by the maintainer | `tests/vm/test-x86_64-setup-mode-e2e-ci.sh`, [refs/x86-64-uefi-setup-mode-flash-enroll-2026-11-22.md](../refs/x86-64-uefi-setup-mode-flash-enroll-2026-11-22.md); a kept bare-metal log is still open (OMN-216) |
| GNOME System Trust panel | `gnome-control-center` fork release `v51.2.1-yubios.2` (`28f9899455cc`) shows green on both boards; [OMN-193](https://linear.app/omni-agent/issue/OMN-193) Done | `ci_fork_gnome-control-center.yml` run `49034745174`; `Containerfile@e4579e9f` pins the release by sha256 and sha512 |
| Unit tests | 267 Bats tests in `tests/unit/*.bats` and 26 Python checks (`tests/unit/test_system_trust_status.py`, `tests/unit/test_yubios_attest.py`) | `ci_test_bootc-filesystem.yml` runs the Bats suite inside the image |
| Firmware | TF-A BL31 `v2.15.0`, OP-TEE `4.11` fTPM + StandaloneMM, U-Boot `2027.01-rc2` on both boards; kernel `7.3.8-300.fc45.aarch64` | `fvf48` L637, `fvf49` L569 (OP-TEE init); `YUBIOS_TPM_OK` on both boots |

Both boards ran the `:dev` channel at this baseline. On 2026-12-15 and 2026-12-16 the production `:latest` image built at `c3bb081e6fb5` (`yubiOS-ci.yml` run `49484795056`) was flashed and enrolled on both ARM64 boards (`fvf50`, `fvf51`); the Gate Status table below cites those logs. The x86_64 `:latest` leg is still open (OMN-209).

## Exit Boundary: Technical Preview vs Beta

| Dimension | Technical Preview (today, verified) | Beta exit bar | Gate |
|---|---|---|---|
| Image channel | `:dev` from `Containerfile.dev`: serial and tty root autologin, `swu2f`, `earlycon loglevel=7`, `plymouth.enable=0` | Production `:latest` (or `:beta`) validated on hardware with no autologin and no `swu2f`; GDM, `systemd-homed` and `pam_u2f` are the only way in | OMN-209 |
| UEFI variable storage | Volatile StandaloneMM (`CFG_STMM_VOLATILE_STORAGE`) with keys reloaded from ESP files; U-Boot logs `rpmb_get_dev_info: MMC device 0 init failed` on both boards | StMM on eMMC RPMB (ADR-020) with a write-counter and write-lock proof across power loss on an OTP-HUK board (ROCK 5B once its fitted eMMC module enumerates on `fe2e0000.mmc`, or PineTab2), or the threat-modelled ESP-file model recorded in the ADR-019 and ADR-020 amendments; the RockPro64 (`rk3399`, zero HUK) stays on the ESP-file model | [OMN-46](https://linear.app/omni-agent/issue/OMN-46) |
| `PK_null.auth` lifecycle | First boot applies `PK_null.auth` (`SetupMode=0 -> 1`), then the owner enrolls `db -> KEK -> PK` from PIV slot `9a` | `PK_null.auth` and `null.esl` are deleted after enrollment, a replay is rejected by the timestamp check, and `SetupMode=0` plus `SecureBoot=1` survive a power cut | OMN-208 |
| Firmware ROTPK scope | Path B (measured and attested), unfused ROTPK, TBB only in the QEMU lane | Either a sacrificial ROTPK rehearsal is done, or Beta is scoped to Path B in writing with the fuse burn moved to GA | [OMN-45](https://linear.app/omni-agent/issue/OMN-45) |
| Runtime integrity | Production `kargs.d/50-yubiOS.toml` ships `selinux=0`, `audit=0`, `rw`, `ima_policy=tcb` (measure only); writable 3-way `/usr` OverlayFS over composefs | IMA appraisal enforced, or an ADR that proves composefs `verity=require` plus the overlay scope covers it; `audit=1`; SELinux decided either way | OMN-211 |
| Day-2 upgrades and rollback | ADR-034 re-sign hooks proven once on ROCK 5B (`fvf13`); `ci_test-bootc-lifecycle.yml` green in a VM (2026-12-07); ADR-039 boot counting, health gate, unsigned-staged guard, `panic=10` and `dw_wdt` watchdog shipped with unit tests (`test-bootcount-ab-fallback.bats`), hardware proof pending | `bootc upgrade` across a kernel change with attended slot `9a` re-sign, reboot, `bootc rollback`, and A/B fallback after a tampered UKI, on both ARM64 boards | OMN-212 |
| Backup YubiKey recovery | `usr/lib/yubiOS/enroll-backup.sh` exists; the wizard prints the backup prompt; never run on hardware | Backup key enrolled across LUKS2, `systemd-homed`, SSH, PAM and the Secure Boot `db`, plus a primary-loss drill on hardware with logs kept | OMN-210 |
| Self-service installer | `ci_flash-device-e2e.yml` on the `rock1` runner, or `scripts/flash-device-e2e.sh` from a root shell | Signed per-board SD images and an x86_64 USB/ISO from `ci_mkosi-installer.yml`, installable by a non-author from the docs alone | OMN-213 |
| CI digest resilience | All workflows are `workflow_dispatch`-only; `fetch-fedora-bootc-manifest.yml` runs by hand | Scheduled digest refresh (Monday and Thursday 09:00 UTC) that pushes a verified pin commit straight to `main` through the ADR-037 fetch, rebase and push loop, after a digest-preserved, anonymously read-back copy in `docker.io/0mniteck/build-cache`; builds pin the mirror ref, so a quay.io HTTP 404 on a collected `quay.io/fedora/fedora-bootc@sha256:…` no longer breaks them | OMN-214 |

## Supported Hardware Tiers for Beta.1

| Tier | Target | Firmware tag | Beta.1 requirement |
|---|---|---|---|
| Primary | Radxa ROCK 5B (`rk3588`) | `firmware-rock5b-rk3588` | All P0 and P1 gates proven on this board; OP-TEE at the pinned ref auto-provisions an OTP HUK on first boot (ADR-019 amendment; ADR-038 gates future auto-fuse behind a ceremony flag); an eMMC module is fitted but `mmc@fe2e0000` fails voltage select (`-110`), likely an unseated board-to-board connection, so the RPMB proof waits on a reseat; the ROCK 5B anti-rollback counter targets RK3588 OTP (`rockchip,rk3588-otp`, ADR-038); release media only with `publish_rk3588_tpl=true` (ADR-036) |
| Primary | Pine64 RockPro64 v2.1 (`rk3399`) | `firmware-rockpro64-rk3399` | All P0 and P1 gates proven on this board; zero HUK in OP-TEE, so RPMB key programming is prohibited and the board stays on the ESP-file model; the U-Boot `mmc 0` divider fix ([OMN-46](https://linear.app/omni-agent/issue/OMN-46)) initializes the `DA4032` eMMC on `:latest` (`fvf51`, 2026-12-16), and its RPMB counter reads `key-not-programmed` by design |
| Primary | x86_64 UEFI in Setup Mode | none (vendor firmware) | P0 and P1 gates proven, plus a kept bare-metal log (OMN-216) |
| Experimental | Pine64 PineTab2 (`rk3566`) | `firmware-pinetab2-rk3566` | Ships as experimental; blob-free TPL bring-up continues under [OMN-167](https://linear.app/omni-agent/issue/OMN-167) and doesn't block the cut; onboard eMMC plus an OTP HUK make it the first candidate for the RPMB key ceremony |

## Ranked Roadmap (P0 to P3)

All P0 items sit under the umbrella [OMN-36](https://linear.app/omni-agent/issue/OMN-36).

### Tier P0: root-of-trust and security closures

| Rank | Issue | Gate | Dependencies |
|---|---|---|---|
| P0-1 | [OMN-46](https://linear.app/omni-agent/issue/OMN-46) | Fix U-Boot RPMB discovery, move StMM to RPMB-backed storage, prove owner `PK`/`KEK`/`db` and fTPM NV persist across a power cut with an advancing write counter | Attended boots; one-time RPMB key programming decision per eMMC part |
| P0-2 | [OMN-208](https://linear.app/omni-agent/issue/OMN-208) | `PK_null.auth` deletion, replay rejection, and owner-PK persistence across power loss | OMN-46 |
| P0-3 | [OMN-209](https://linear.app/omni-agent/issue/OMN-209) | Flash and enroll production `:latest` on ROCK 5B, RockPro64 and x86_64 with no root autologin and no `swu2f`; confirm the `splash quiet` boot splash | Attended hardware |
| P0-4 | [OMN-210](https://linear.app/omni-agent/issue/OMN-210) | Run `enroll-backup.sh` on hardware and drill primary-key loss across LUKS2, `systemd-homed`, SSH, PAM and UKI re-sign; record the second `db` entry design in ADR-002 / ADR-034 | OMN-209 |
| P0-5 | [OMN-211](https://linear.app/omni-agent/issue/OMN-211) | ADR and implementation for IMA appraisal vs composefs-only, `audit=1`, the SELinux decision, and the writable `/usr` overlay scope | IMA policy CA already loads on both boards |
| P0-6 | [OMN-45](https://linear.app/omni-agent/issue/OMN-45) | Record the ROTPK decision: Path B for Beta with the fuse burn at GA, or a sacrificial-board rehearsal first | Maintainer decision; sacrificial board for option (b) |

### Tier P1: core OS lifecycle

| Rank | Issue | Gate | Dependencies |
|---|---|---|---|
| P1-1 | [OMN-212](https://linear.app/omni-agent/issue/OMN-212) | Hardware `bootc upgrade` -> `yubiOS-uki-resign` (slot `9a` touch) -> reboot -> `bootc rollback` -> tampered-UKI A/B fallback on both ARM64 boards | OMN-209; `ci_test-uki-local-oci-vm.yml` green on current `main` |
| P1-2 | [OMN-213](https://linear.app/omni-agent/issue/OMN-213) | Signed per-board SD images and an x86_64 USB/ISO installer from `ci_mkosi-installer.yml`, with a non-author install walk-through | OMN-209 |
| P1-3 | [OMN-214](https://linear.app/omni-agent/issue/OMN-214) | Scheduled fedora-bootc and DHI digest refresh commits pushed to `main` (ADR-037) plus the digest-preserved `build-cache` registry mirror | `renovate.json`, `playbooks/digest-bump-recovery.md` |
| P1-4 | [OMN-215](https://linear.app/omni-agent/issue/OMN-215) | This contract, the release-gate workflow, and the `v0.9.0-beta.1` tag | All P0 gates |

### Tier P2: hardware matrix and platform polish

| Rank | Issue | Gate | Dependencies |
|---|---|---|---|
| P2-1 | [OMN-216](https://linear.app/omni-agent/issue/OMN-216) | x86_64 bare-metal 5-step log committed under `refs/logs/`, CHIPSEC run on real firmware, `bootc upgrade` + re-sign there | Bare-metal x86_64 host |
| P2-2 | [OMN-217](https://linear.app/omni-agent/issue/OMN-217) | Unsigned or modified UKI and `systemd-boot` refused by U-Boot on ROCK 5B and RockPro64, with logs kept | Attended hardware |
| P2-3 | [OMN-194](https://linear.app/omni-agent/issue/OMN-194) + [OMN-218](https://linear.app/omni-agent/issue/OMN-218) | Close OMN-194 after the OMN-209 splash check; Rockchip polish: RK3588 `serial-getty@ttyS0` timeout, RTC/NTP secure-time sanity, RockPro64 HDMI audio, RK3399 suspend policy, per-board `rd.driver.pre` | OMN-209 |
| P2-4 | [OMN-167](https://linear.app/omni-agent/issue/OMN-167) | PineTab2 battery revival, UART at `1500000 8N1`, USB-boot installer, 5-step enrollment on the tablet | Physical tablet |

### Tier P3: attestation, assured profile, and ecosystem

| Rank | Issue | Gate | Dependencies |
|---|---|---|---|
| P3-1 | [OMN-205](https://linear.app/omni-agent/issue/OMN-205) + [OMN-219](https://linear.app/omni-agent/issue/OMN-219) | Green `ci_assured_image.yml` (red since 2026-11-28), real fTPM quotes, PCR 7/11 sealing decision, Keylime and Rekor v2 verification end to end | OMN-46 (non-volatile fTPM NV) |
| P3-2 | [OMN-220](https://linear.app/omni-agent/issue/OMN-220) | Antimony RPM in `:latest` current enough for a Beta security claim; `yubi-OS/chromium-provenance` idle since 2026-10-23 | none |
| P3-3 | [OMN-221](https://linear.app/omni-agent/issue/OMN-221) | Rewrite `TECHNICAL_PREVIEW.md` as a Beta quick start on the OMN-213 installer, with the hardware matrix, known limitations and `docs/THREAT_MODEL.md` deltas | OMN-213 |

Campaign and post-Beta items stay off the critical path: [OMN-204](https://linear.app/omni-agent/issue/OMN-204) (hardware kits, after the cut), [OMN-206](https://linear.app/omni-agent/issue/OMN-206) (GlobalPlatform TEE lab, after OMN-45 and OMN-46), OMN-135 (ADR-027) and OMN-144 (ADR-033).

## Execution Waves

| Wave | Work | Hardware needed | Exit evidence |
|---|---|---|---|
| 1 | OMN-215 docs (this file and the `refs/` record); CI hygiene: fix `ci_assured_image.yml`, re-run `diag_sign-matrix.yml` and `ci_test-uki-local-oci-vm.yml` on `main`; OMN-209 flash `:latest` on both ARM64 boards | ROCK 5B, RockPro64 (already on the bench) | Green runs on `main`; `:latest` UART logs under `refs/logs/` |
| 2 | [OMN-46](https://linear.app/omni-agent/issue/OMN-46): RockPro64 U-Boot `mmc 0` init fix (read-only `mmc rpmb read-counter` on `DA4032`, never a key write, because `rk3399` has a zero HUK), then the CID-pinned RPMB key ceremony on an OTP-HUK board; then OMN-208 replay and power-loss proof; then OMN-210 backup drill | RockPro64 for the `mmc 0` log; PineTab2, or the ROCK 5B's fitted eMMC module on `fe2e0000.mmc` once reseated, for the RPMB proof; ROCK 5B OTP rollback counter (ADR-038) for anti-rollback | RockPro64 `mmc info` on dev 0; RPMB counter read-back before and after a power cut on the OTP-HUK board; replay rejection log |
| 3 | OMN-211 integrity ADR and IMA appraisal; then OMN-212 hardware upgrade and rollback | Both ARM64 boards | ADR merged; upgrade and rollback UART logs |
| 4 | OMN-213 installer and OMN-214 pin resilience in parallel; record the [OMN-45](https://linear.app/omni-agent/issue/OMN-45) decision; tag `v0.9.0-beta.1` | x86_64 host for the USB image | Keyless-signed per-board media on the release; first scheduled refresh with a verified `build-cache` copy; Beta tag |
| 5 | After the cut: OMN-216, OMN-217, OMN-218 with OMN-194, OMN-167, then P3 (OMN-219 with OMN-205, OMN-220, OMN-221) | x86_64 bare metal, PineTab2 | Per-issue evidence as listed above |

## Cut Rule for v0.9.0-beta.1

1. Every P0 and P1 gate is closed with in-repo evidence on current `main`.
2. `yubiOS-ci.yml`, `ci_dev_image.yml`, `ci_firmware-rk.yml`, `ci_mkosi-installer.yml` and `ci_test_bootc-filesystem.yml` are green on the tagged commit.
3. The full `tests/unit/` suite passes (267 Bats tests and 26 Python checks at the Technical Preview baseline; the count may only grow).
4. `docs/TODO.md` and `docs/BLOCKERS.md` carry no open P0 or P1 row.
5. P2 and P3 items may stay open at the cut and are listed as known limitations in the release notes.

## Known Limitations for Beta.1

These items ship as written limits of `v0.9.0-beta.1`. Each one names the gate that closes it.

- **ESP-file Secure Boot persistence (OMN-46).** StandaloneMM storage is volatile on every board, so U-Boot reseeds `PK`, `KEK` and `db` from the ESP at each cold boot. A writer of the ESP can take Setup Mode ownership at the next boot (ADR-019 and ADR-020 amendments).
- **RockPro64 zero HUK (OMN-46, OMN-45).** OP-TEE on `rk3399` has no hardware unique key, so RPMB keys, secure-storage keys and TA storage keys derived from it are predictable. RPMB key programming is prohibited on this board.
- **OTP HUK auto-provisioning (OMN-45).** On `rk3588` and `rk3566`, OP-TEE burns a random HUK into OTP the first time secure storage starts. The write is irreversible and happens whatever `burn_otp_fuses` says.
- **Runtime integrity scope (OMN-211, ADR-035).** composefs `verity=require` enforces the image layer, the `/usr` upper is read-only by default and attested, IMA measures without appraising executables, `audit=1`, and SELinux stays off.
- **Antimony lag (OMN-220).** The image ships Antimony 156.0.8078.47 while Chrome stable is 159.0.8154.58 (checked 2026-12-14).
- **CHIPSEC is x86-64 only (ADR-024).** `yubiOS-chipsec-firstboot.service` skips ARM64 boards (`ConditionArchitecture=x86-64`). Boards enrolled before that change keep the stored `chipsec-firstboot.status=WARN` from their first boot.
- **Installer form (OMN-213, ADR-036).** x86_64 ships as a raw USB disk image with no hybrid ISO, and ROCK 5B media need `publish_rk3588_tpl=true`.

## Gate Status

`scripts/verify-beta-gates.py` parses this table (gate G8) on every `yubiOS-ci.yml` run. Status is one of `Open`, `Code Shipped (Hardware Proof Pending)` or `Closed`. A non-Open row must cite evidence that resolves: an existing repository path in backticks, `run <id>` or `PR #n`. In release mode (`--release-tag`) any P0 or P1 row that is not `Closed` fails the release (gate R2), and cited runs and PRs are checked online (gate O4). "Hardware Proof Pending" covers the attended board log or the first live run that the remaining-proof column names.

| Issue | Tier | Status | Code and CI evidence | Remaining proof |
|---|---|---|---|---|
| OMN-46 | P0 | Code Shipped (Hardware Proof Pending) | `firmware/u-boot/0003-*.patch` pinned in `.github/workflows/ci_firmware-rk.yml`; ADR-019 and ADR-020 amendments in `docs/ADR.md`; RockPro64 U-Boot `mmc 0` (`DA4032`) initializes without the `rpmb_get_dev_info` error and Linux reads `rpmb_counter=key-not-programmed` without a write in `refs/logs/fvf51-rk3399-latest-production-2026-12-16.log` (flash run `49491990588`); `rk3399` key programming refused at four gates including `usr/lib/yubiOS/enroll-rpmb.sh` (`refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md`) | RPMB counter read-back across a power cut after the CID-pinned key ceremony on an OTP-HUK board (PineTab2, or the ROCK 5B's fitted eMMC module on fe2e0000.mmc once reseated); the ROCK 5B module is fitted but fails voltage select (-110), likely an unseated connection, and its anti-rollback counter moves to RK3588 OTP (ADR-038) |
| OMN-208 | P0 | Closed | `usr/lib/yubiOS/verify-sb-lockdown.sh`; `usr/lib/yubiOS/enroll-sb.sh`; `PK_NULL_PURGED removed=4 dirs=3`, `SB_LOCKDOWN_OK context=enroll` and `SB_LOCKDOWN_OK context=boot` with `replay=rejected:ci_pk_null,owner_pk_stale,unauth_delete` on rk3588 and rk3399 `:latest` in `refs/logs/fvf50-rk3588-latest-production-2026-12-16.log` (run `49525329171`) and `refs/logs/fvf51-rk3399-latest-production-2026-12-16.log` (run `49491990588`; boot 2 after a power-on reset); analysis in `refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md` | None for Beta; RPMB-backed variable persistence stays under OMN-46 |
| OMN-209 | P0 | Code Shipped (Hardware Proof Pending) | `scripts/flash-device-e2e.sh` (`[yubiOS] FLASH_IMAGE_CHANNEL` banner, `FLASH_EXPECT_CHANNEL`); `Containerfile`; rk3588 and rk3399 `:latest` flashed with `FLASH_IMAGE_CHANNEL=production`, enrolled with `channel=production`, Plymouth splash and a plain getty login prompt (no autologin) in `refs/logs/fvf50-rk3588-latest-production-2026-12-16.log` (run `49525329171`) and `refs/logs/fvf51-rk3399-latest-production-2026-12-16.log` (run `49491990588`), image from run `49484795056`; Wave 1 fixes for the F4 preset warning (`Containerfile`, `Containerfile.dev`) and the F5 ARM64 CHIPSEC WARN (`usr/lib/systemd/system/yubiOS-chipsec-firstboot.service`) | x86_64 `:latest` VM leg: first green `x86_64-uefi` boot check in `ci_mkosi-installer.yml` (`tests/vm/test-x86_64-selfservice-boot-ci.sh`: SetupMode=1, no `.dev-image`, no `swu2f`, no autologin, composefs root); the attended 5/5 enrollment and Plymouth check still need an x86_64 bare-metal log (shared with OMN-216) |
| OMN-210 | P0 | Code Shipped (Hardware Proof Pending) | `usr/lib/yubiOS/enroll-backup.sh`; ADR-002 amendment in `docs/ADR.md`; two-key bench drill in `refs/logs/fvf52-two-key-bench-2026-12-16.log` (backup enrolled for PAM, SSH and LUKS2; `homectl update` looped on the presence prompt with a firmware 5.2.6 backup key, upstream `systemd#27909`); the fixes add a FIDO2 PIN preflight, run the Secure Boot `db` step before `systemd-homed`, skip `homectl update` on backup keys below firmware 5.4.3 unless `--force-homed` is passed, verify the shared PIN on both keys before `homectl` runs, and stop the presence loop after 6 repeats | Two-YubiKey physical drill: backup enrolled across LUKS2, homed, SSH, PAM and `db`, then a primary-loss boot and UKI re-sign with the backup key |
| OMN-211 | P0 | Code Shipped (Hardware Proof Pending) | `usr/lib/yubiOS/usr-txn.sh`; `usr/lib/bootc/kargs.d/50-yubiOS.toml` (`audit=1`); ADR-035 in `docs/ADR.md`; both boards report `usr_mount=ro`, an empty `/usr` upper manifest and `audit=1` on boot 2 in `refs/logs/fvf50-rk3588-latest-production-2026-12-16.log` and `refs/logs/fvf51-rk3399-latest-production-2026-12-16.log`; Wave 1 fixes for F1 (`ldconfig` on boot 2, upper mtime pin in `usr/lib/yubiOS/ab-etc-merge.sh`) and F2 (usr-base unmount at shutdown, `usr/lib/systemd/system/yubiOS-lvm-usr-overlay.service`) | VM and one-board tamper legs: `EROFS` on `/usr`, `EIO` on a modified composefs object, attested upper manifest change |
| OMN-45 | P0 | Closed | ADR-019 Beta Path B amendment and its 2026-12-16 sign-off in `docs/ADR.md`; `refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md` | None for Beta; the sacrificial-board ROTPK rehearsal and any fuse burn stay GA gates under OMN-36 |
| OMN-212 | P1 | Code Shipped (Hardware Proof Pending) | `usr/lib/yubiOS/yubios-upgrade.sh`; ADR-034 amendment in `docs/ADR.md`; `refs/logs/fvf52-two-key-bench-2026-12-16.log` shows `bootc upgrade` answering `No changes in: ...@sha256:11815701...` because the flashed spec tracked a digest; `scripts/flash-device-e2e.sh` now passes `--target-imgref` (the floating channel tag) and `yubiOS-upgrade upgrade` runs `bootc switch` off a pinned spec | Physical `bootc upgrade` across a kernel change, slot `9a` re-sign, reboot, `bootc rollback` and tampered-UKI A/B fallback logs on both ARM64 boards |
| OMN-213 | P1 | Code Shipped (Hardware Proof Pending) | `scripts/build-board-sd-image.sh`; `.github/workflows/ci_mkosi-installer.yml`; `docs/INSTALL.md`; `README.md` and `TECHNICAL_PREVIEW.md` link the install guide; `tests/vm/test-x86_64-selfservice-boot-ci.sh` boots the shipped `x86_64-uefi` media in `board-images` (OVMF Setup Mode with a blank variable store, swtpm) to the first-boot enrollment wizard | First green `x86_64-uefi` boot check; first `release_tag` run with keyless-signed media; a non-author install from `docs/INSTALL.md` alone |
| OMN-214 | P1 | Code Shipped (Hardware Proof Pending) | `.github/workflows/fetch-fedora-bootc-manifest.yml`; `.github/workflows/ci_docker-purge.yml`; ADR-037 in `docs/ADR.md`; `playbooks/digest-bump-recovery.md` (mirror-first); live fallback: the pinned digest returns HTTP 404 on quay.io and HTTP 200 with a byte-identical index on the build-cache mirror (2026-12-16), and run `49484795056`, run `49479476330` and run `49479482110` built from the mirror (`refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md`) | First scheduled run (Thursday 2026-12-17 09:00 UTC) green with an anonymous read-back of the build-cache copy |
| OMN-215 | P1 | Code Shipped (Hardware Proof Pending) | `scripts/verify-beta-gates.py`; `tests/unit/test-verify-beta-gates.bats` | `yubiOS-ci.yml` dispatched with `release_tag=v0.9.0-beta.1` green at the tagged commit |
| OMN-216 | P2 | Open | `refs/x86-64-uefi-setup-mode-flash-enroll-2026-11-22.md` | Bare-metal x86_64 5-step log under `refs/logs/`, CHIPSEC on real firmware |
| OMN-217 | P2 | Open | none yet | Unsigned or modified UKI refused by U-Boot on both ARM64 boards, logs kept |
| OMN-194 | P2 | Closed | `Containerfile.dev` (serial getty generator `type` check); `tests/unit/test-flash-and-image-hardening.bats`; Plymouth boot splash on `:latest` on both boards, and no `dev-ttyS0.device` wait or HDMI `ASoC error (-19)` bursts on ROCK 5B, in `refs/logs/fvf50-rk3588-latest-production-2026-12-16.log` and `refs/logs/fvf51-rk3399-latest-production-2026-12-16.log` | None |
| OMN-218 | P2 | Code Shipped (Hardware Proof Pending) | `Containerfile.dev` (serial getty generator `type` check); `tests/unit/test-flash-and-image-hardening.bats`; ROCK 5B `serial-getty@ttyS0` wait gone in `refs/logs/fvf50-rk3588-latest-production-2026-12-16.log` | RTC/NTP secure-time sanity, RockPro64 HDMI audio, RK3399 suspend policy, per-board `rd.driver.pre`, and the RockPro64 Bluetooth `BCM4345C5` and empty-PCIe probe timeouts seen in `fvf51` |
| OMN-167 | P2 | Open | none yet | PineTab2 battery revival, UART, USB-boot installer and 5-step enrollment on the tablet |
| OMN-205 + OMN-219 | P3 | Code Shipped (Hardware Proof Pending) | `yubiOS.rego` (digest-pinned `buildkit-syft-scanner`); `PINNED.md` | Green `ci_assured_image.yml`, a real fTPM quote, Keylime and Rekor v2 verification end to end |
| OMN-220 | P3 | Open | `PINNED.md` (Antimony 156.0.8078.47 rows) | Rebuilt `antimony-v159` release with both PINNED.md rows and both Containerfile checksum pairs updated |
| OMN-221 | P3 | Code Shipped (Hardware Proof Pending) | `docs/INSTALL.md`; `docs/THREAT_MODEL.md` Beta deltas; `TECHNICAL_PREVIEW.md` and `docs/TECHNICAL_PREVIEW.md` rewritten as the Beta (`v0.9.0-beta.1`) Operator Quick-Start Guide | A non-author walk-through of the quick start and `docs/INSTALL.md` |
