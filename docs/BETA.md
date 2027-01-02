# yubiOS Beta (v0.9.0-beta.1) Promotion Contract

Last reviewed: 2027-01-01
Status: active release-gate contract
Promotes from: Technical Preview `v0.8.96` at `yubi-OS/yubiOS@main` `e4579e9f4c03`
Promotes to: `v0.9.0-beta.1`
Umbrella issue: [OMN-36](https://linear.app/omni-agent/issue/OMN-36) (Beta root-of-trust umbrella)
Evidence record: [refs/arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md](../refs/arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md)
Production `:latest` record (2026-12-16): [refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md](../refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md)
Tracking: [Linear project yubiOS Beta (v0.9.0-beta.1)](https://linear.app/omni-agent/project/yubios-beta-v090-beta1-00e54c3263a3) and [GitHub ProjectV2 board](https://github.com/orgs/yubi-OS/projects/11)

This file defines what yubiOS must prove before promoting a build to Beta. A tag alone does not authorize publication. A gate is closed only when its evidence is in the repo: a merged PR, a green CI run on current `main`, or a dated UART or journal log under `refs/`. Linear state alone doesn't close a gate.

**Production enrollment closed on 2026-12-31.** [OMN-209](https://linear.app/omni-agent/issue/OMN-209) now has results from the same `:latest` build on all three primary targets. The [Surface Pro 3](#x86_64-uefi-from-rock1) and [both ARM64 boards](#arm64-production-from-rock1) completed five-step enrollment and rebooted with owner-held Secure Boot keys on [build #428](https://github.com/yubi-OS/yubiOS/actions/runs/52929843413) (`fe3a528f`). The [runtime integrity tests](#runtime-integrity-verification) passed on both VM architectures. One physical board still needs to run those tests.

**Six P0/P1 gates remain.** The [gate table](#gate-status) tracks hardware persistence and rollback counters (OMN-46), backup-key recovery (OMN-210), runtime integrity (OMN-211), upgrade and rollback (OMN-212), signed self-service media (OMN-213) and [SCP staging enrollment](#scp-staging-enrollment) (OMN-227). The OMN-215 readiness rehearsal passed. [Final verification and publication](#release-order-and-final-evidence-omn-215) still follow those gates.

**ARM64 evidence review, 2026-12-30.** [FVF54–57](../refs/arm64-fvf54-fvf57-2026-12-30.md) match four development flash jobs by root filesystem UUID and composefs digest. Both boards completed 5/5 and owner lockdown after power-off on the second development flash for each board. The earlier ROCK 5B attempt stopped at step 3. The new rollback observations narrow OMN-46. No additional promotion gate closed.

**Evidence review, 2026-12-27.** The [32 restored captures](https://github.com/yubi-OS/yubiOS/commit/091bd32f64338500a02be6529cebb60a5035d5ca) include [FVF52b](https://github.com/yubi-OS/yubiOS/blob/091bd32f64338500a02be6529cebb60a5035d5ca/refs/logs/fvf52-3df6266b.new#L1515-L1517) on ROCK 5B. [FVF53](https://github.com/yubi-OS/yubiOS/blob/7b874b634f3c75ee12dbdfef9d3becc8113c27ae/refs/logs/fvf53-377a57d6.new#L1645-L1647) on RockPro64 was archived separately. Keep the [December 16 two-key bench](../refs/logs/fvf52-two-key-bench-2026-12-16.log) distinct from FVF52b. The [paired analysis](../refs/fvf52b-fvf53-slot9a-otp-rpmb-2026-12-20.md) records the file hashes. Both UARTs show kernel `7.3.9-300.fc45.aarch64` and composefs `c002760c…a794`, matching production flash runs `50190136435` and `50354348826`. They predate the Wave 3 counter and upgrade changes. Keep the source SHA, firmware, production digest and booted deployment together for each new test.

**Interpretation.** The Gate Status rows below control the cut. The ESP model bounds OMN-208 on ARM64. It does not close OMN-46 under the present P0 row. Path B is approved for Beta. The ROTPK rehearsal is a GA gate. Historical milestones below do not certify a later image.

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
| x86_64 | UEFI Setup-Mode flash, enroll and re-sign path shipped in PR #335; 5-step enrollment reported by the maintainer | `tests/vm/test-x86_64-setup-mode-e2e-ci.sh`, [refs/x86-64-uefi-setup-mode-flash-enroll-2026-11-22.md](../refs/x86-64-uefi-setup-mode-flash-enroll-2026-11-22.md). The subsequent [FVF59 journals](../refs/logs/fvf59-fe3a528f.new) record both production boots. |
| GNOME System Trust panel | `gnome-control-center` fork release `v51.2.1-yubios.2` (`28f9899455cc`) shows green on both boards; [OMN-193](https://linear.app/omni-agent/issue/OMN-193) Done | `ci_fork_gnome-control-center.yml` run `49034745174`; `Containerfile@e4579e9f` pins the release by sha256 and sha512 |
| Unit tests | 267 Bats tests in `tests/unit/*.bats` and 26 Python checks (`tests/unit/test_system_trust_status.py`, `tests/unit/test_yubios_attest.py`) | `ci_test_bootc-filesystem.yml` runs the Bats suite inside the image |
| Firmware | TF-A BL31 `v2.15.0`, OP-TEE `4.11` fTPM + StandaloneMM, U-Boot `2027.01-rc2` on both boards; kernel `7.3.8-300.fc45.aarch64` | `fvf48` L637, `fvf49` L569 (OP-TEE init); `YUBIOS_TPM_OK` on both boots |

Both boards ran the `:dev` channel at this baseline. On 2026-12-15 and 2026-12-16 the production `:latest` image built at `c3bb081e6fb5` (`yubiOS-ci.yml` run `49484795056`) was flashed and enrolled on both ARM64 boards (`fvf50`, `fvf51`); the Gate Status table below cites those logs. The [x86_64 production run](#x86_64-uefi-from-rock1) completed OMN-209 on December 31.

## Exit Boundary: Technical Preview vs Beta

| Dimension | Technical Preview baseline (historical) | Beta exit bar | Gate |
|---|---|---|---|
| Image channel | `:dev` from `Containerfile.dev`: serial and tty root autologin, `swu2f`, `earlycon loglevel=7`, `plymouth.enable=0` | Production `:latest` (or `:beta`) validated on hardware with no autologin and no `swu2f`; GDM, `systemd-homed` and `pam_u2f` are the only way in | OMN-209 |
| UEFI variable storage | Volatile StandaloneMM (`CFG_STMM_VOLATILE_STORAGE`) with keys reloaded from ESP files; U-Boot logs `rpmb_get_dev_info: MMC device 0 init failed` on both boards | StMM on eMMC RPMB (ADR-020) with a write-counter and write-lock proof across power loss on an OTP-HUK board (ROCK 5B once its fitted eMMC module enumerates on `fe2e0000.mmc`, or PineTab2), with the ADR-019 and ADR-020 ESP-file model as the disclosed fallback until proof or an explicit scope change. The RockPro64 (`rk3399`, zero HUK) stays on the ESP-file model | [OMN-46](https://linear.app/omni-agent/issue/OMN-46) |
| `PK_null.auth` lifecycle | First boot applies `PK_null.auth` (`SetupMode=0 -> 1`), then the owner enrolls `db -> KEK -> PK` from PIV slot `9a` | `PK_null.auth` and `null.esl` are deleted after enrollment, a replay is rejected by the timestamp check, and `SetupMode=0` plus `SecureBoot=1` survive a power cut | OMN-208 |
| Firmware ROTPK scope | Path B (measured and attested), unfused ROTPK, TBB only in the QEMU lane | Either a sacrificial ROTPK rehearsal is done, or Beta is scoped to Path B in writing with the fuse burn moved to GA | [OMN-45](https://linear.app/omni-agent/issue/OMN-45) |
| Runtime integrity | The December 13 baseline used `audit=0` and a writable `/usr` overlay | [ADR-035](#runtime-integrity-verification) specifies composefs `verity=require`, a read-only default `/usr` with measured upper changes, IMA measurement, `audit=1` and SELinux off for Beta. Verify in VMs and on one board | OMN-211 |
| Day-2 upgrades and rollback | ADR-034 re-sign hooks proven once on ROCK 5B (`fvf13`); `ci_test-bootc-lifecycle.yml` green in a VM (2026-12-07); ADR-039 boot counting, health gate, unsigned-staged guard, `panic=10` and `dw_wdt` watchdog shipped with unit tests (`test-bootcount-ab-fallback.bats`), hardware proof pending | `bootc upgrade` across a kernel change with attended slot `9a` re-sign, reboot, `bootc rollback`, and A/B fallback after a tampered UKI, on both ARM64 boards | OMN-212 |
| Backup YubiKey recovery | `usr/lib/yubiOS/enroll-backup.sh` exists; the wizard prints the backup prompt; hardware attempts are recorded below | Backup key enrolled across LUKS2, `systemd-homed`, SSH, PAM and the Secure Boot `db`, plus a primary-loss drill on hardware with logs kept | OMN-210 |
| Self-service installer | `ci_flash-device-e2e.yml` on the `rock1` runner, or `scripts/flash-device-e2e.sh` from a root shell | Signed per-board SD images and an x86_64 raw USB image from `ci_mkosi-installer.yml`, installable by a non-author from the docs alone | OMN-213 |
| CI digest resilience | All workflows are `workflow_dispatch`-only; `fetch-fedora-bootc-manifest.yml` runs by hand | Scheduled digest refresh (Monday and Thursday 09:00 UTC) that pushes a verified pin commit straight to `main` through the ADR-037 fetch, rebase and push loop, after a digest-preserved, anonymously read-back copy in `docker.io/0mniteck/build-cache`; builds pin the mirror ref, so a quay.io HTTP 404 on a collected `quay.io/fedora/fedora-bootc@sha256:…` no longer breaks them | OMN-214 |

## Supported Hardware Tiers for Beta.1

| Tier | Target | Firmware tag | Beta.1 requirement |
|---|---|---|---|
| Primary | Radxa ROCK 5B (`rk3588`) | `firmware-rock5b-rk3588` | [FVF61](../refs/logs/fvf61-fe3a528f.new#L1523-L1526) confirms owner Secure Boot. Linux cannot read the anti-rollback state or reach eMMC. Check the module seating. Normal firmware preserves the HUK state (ADR-038). Release media require TPL approval and `publish_rk3588_tpl=true` (ADR-036). |
| Primary | Pine64 RockPro64 v2.1 (`rk3399`) | `firmware-rockpro64-rk3399` | [FVF60](../refs/logs/fvf60-fe3a528f.new#L1653-L1656) confirms owner Secure Boot on the ESP-file model. Linux sees `mmcblk2rpmb` and reports `key-not-programmed`. The HUK is zero. Never program the RPMB key on this board. |
| Primary | x86_64 UEFI in Setup Mode | Microsoft Surface Pro 3, American Megatrends UEFI 2.3.1, BIOS 3.11.2350 (2018-01-23) | [FVF59](#x86_64-uefi-from-rock1) completes production enrollment and owner Secure Boot for OMN-209. Signed USB installation remains P1. CHIPSEC and the attended x86_64 upgrade remain P2. |
| Experimental | Pine64 PineTab2 (`rk3566`) | `firmware-pinetab2-rk3566` | Ships as experimental; blob-free TPL bring-up continues under [OMN-167](https://linear.app/omni-agent/issue/OMN-167) and doesn't block the cut; onboard eMMC plus an OTP HUK make it the first candidate for the RPMB key ceremony |

### x86_64 UEFI from rock1

[FVF59](../refs/logs/fvf59-fe3a528f.new) records both production boots on a Surface Pro 3 running kernel `7.3.11-300.fc45.x86_64`. The earlier [FVF58](../refs/logs/fvf58-04195c08.new) journals cover the `:dev` path from [flash #110](https://github.com/yubi-OS/yubiOS/actions/runs/52879138959/job/163703288968).

| Stage | Production evidence, December 31 |
|---|---|
| Build | [Build #428](https://github.com/yubi-OS/yubiOS/actions/runs/52929843413/job/163870107833) at `fe3a528f` produced the AMD64 manifest `sha256:a81bf33279bc7f2346c356bb53458a84e523f95312a60902d25bf1b0cf5195ed`. |
| Flash | [Flash #113](https://github.com/yubi-OS/yubiOS/actions/runs/52936738834/job/163892673454) at the same commit used [native ARM64 bootc](../README.md#x86_64-uefi-from-rock1) on rock1. Both journals match the installed UKI command line and the final root filesystem UUID checked before redaction. |
| First boot | [Production enrollment](../refs/logs/fvf59-fe3a528f.new#L1902-L2490) recorded `SB_LOCKDOWN_PENDING` in Setup Mode, `SB_RESIGN_OK images=4 signer=db` and individual `ENROLL_STEP_OK` results for Secure Boot, LUKS, homed, SSH and PAM. |
| Reboot | [Owner verification](../refs/logs/fvf59-fe3a528f.new#L5477-L5478) recorded `setupmode=0 secureboot=1 pk=owner kek=owner db=owner` and rejected all three replay attempts. Both boots passed the health check for the installed composefs digest. [FIDO2 authentication](../refs/logs/fvf59-fe3a528f.new#L6529-L6591) unlocked the home and opened a GDM session. |

**OMN-209 acceptance.** FVF59–61 cover one production build. The earlier [ROCK 5B flash](https://github.com/yubi-OS/yubiOS/actions/runs/50190136435/job/154785053970) and [RockPro64 flash](https://github.com/yubi-OS/yubiOS/actions/runs/50354348826/job/155339622804) resolved `:latest` to `sha256:645a65836d72d765637890968df9443685e2e798e3ab764d022bbdf9bd0db7a1`. Their installed composefs digests match [FVF52b](../refs/logs/fvf52-3df6266b.new#L1516) and [FVF53](../refs/logs/fvf53-377a57d6.new#L1646). No automatic login was observed in the original acceptance captures.

The [operator confirmed on December 31](https://linear.app/omni-agent/issue/OMN-209) that all three targets refused console login without the token, had no `swu2f` installed and showed a green System Trust panel. The operator also confirmed the visible Plymouth splash with `splash quiet` on ROCK 5B.

[Flash #113](TECHNICAL_PREVIEW.md#x86_64-uefi-from-rock1) staged CI-signed files with `sign_with_u2f_hsm=false`. OMN-213 separately requires signed self-service media with `owner-setup-mode` staging and a non-author install.

For future runs, check each enrollment step and the [current-boot owner result](INSTALL.md#5-first-boot-and-enrollment). The [wizard](../usr/lib/yubiOS/enroll.sh) can emit `ENROLL_COMPLETE` after a subset of steps. If enrollment reports `SB_LOCKDOWN_PENDING`, require `SB_RESIGN_OK` before reboot and `SB_LOCKDOWN_OK context=boot setupmode=0 secureboot=1 pk=owner kek=owner db=owner` after reboot.

### ARM64 production from rock1

[Flash #114](https://github.com/yubi-OS/yubiOS/actions/runs/52949331503/job/163934752388) prepared the RockPro64 card and [flash #115](https://github.com/yubi-OS/yubiOS/actions/runs/52964731119/job/164264109972) prepared the ROCK 5B card. Both used [production staging](TECHNICAL_PREVIEW.md#arm64-production-from-rock1) with CI-signed files and owner signing on the board. Flash #115 ran the workflow at `47a46ce4`. Its OS still came from [build #428](https://github.com/yubi-OS/yubiOS/actions/runs/52929843413) at `fe3a528f`, the same revision as FVF59 and FVF60.

| Identifier | Recorded value |
|---|---|
| Production index for both architectures | `docker.io/0mniteck/yubios@sha256:359d3cccc997e798ae06956d633d37cc1206168db6864e6ef81820fd47cd7d32` |
| ARM64 image manifest | `sha256:414b693987309d16c1df26d26695851b844ec9f58deb004464b74607febb1900` |
| Installed composefs digest on both ARM64 boards (abbreviated) | `698798ed…871d8d11` |

| Board | First boot | After power-off | Storage and counter checks |
|---|---|---|---|
| RockPro64 · FVF60 | [Four EFI signatures](../refs/logs/fvf60-fe3a528f.new#L713) and [5/5 enrollment](../refs/logs/fvf60-fe3a528f.new#L1019-L1021) | [Owner keys and boot health](../refs/logs/fvf60-fe3a528f.new#L1653-L1656) | [Firmware](../refs/logs/fvf60-fe3a528f.new#L49) and Linux skipped the rollback check because the HUK is unprovisioned. RPMB provisioning was refused. |
| ROCK 5B · FVF61 | [Four EFI signatures](../refs/logs/fvf61-fe3a528f.new#L610) and [5/5 enrollment](../refs/logs/fvf61-fe3a528f.new#L910-L912) | [Owner keys and boot health](../refs/logs/fvf61-fe3a528f.new#L1523-L1526) | [U-Boot](../refs/logs/fvf61-fe3a528f.new#L1108) read OTP floor 0 of 64. Linux returned `state-unreadable` and eMMC remained unreachable. |

Both boards verified owner PK, KEK and db with `setupmode=0 secureboot=1` and rejected all three replay attempts. Both matched the installed composefs digest on each boot. These fresh installations reported `blessed=already`. They leave backup-only recovery, RPMB persistence and staged upgrade trials untested. Both boards [failed to unmount `/var`](TECHNICAL_PREVIEW.md#hardware-verification-status-2027-01-01) at each shutdown (OMN-218).

### Runtime integrity verification

[PR #365](https://github.com/yubi-OS/yubiOS/pull/365) merged as `7c0f1001`. In [lifecycle run #60](https://github.com/yubi-OS/yubiOS/actions/runs/52966294170), each architecture passed 11 unit checks and two VM boots using the [pinned image](../PINNED.md) from [build #425](https://github.com/yubi-OS/yubiOS/actions/runs/52871740199) (`04195c08`). The VMs tested ADR-035 independently of the build #428 hardware captures.

1. On boot 1, a direct write under `/usr` returned `EROFS`. The clean `/usr/bin/true` ran. A managed `yubiOS-usr-txn dnf` reinstall of a signed offline RPM changed the upper manifest. Direct writes still returned `EROFS`.
2. On boot 2, the regenerated `/run/yubiOS/usr-upper.sha256` matched the post-reinstall digest. The composefs metadata stayed the same while the test substituted a different backing object. Executing `/usr/bin/true` returned `EIO` on both architectures.

| VM job | Upper SHA-256 after reinstall and reboot (abbreviated) |
|---|---|
| [amd64](https://github.com/yubi-OS/yubiOS/actions/runs/52966294170/job/163991105304) | `35cd837f…4493ac17` |
| [arm64](https://github.com/yubi-OS/yubiOS/actions/runs/52966294170/job/163991104888) | `6bb992a7…6f814257` |

**OMN-211 remains open for one physical board.** Record the same write refusal, modified-object execution failure and managed reinstall with a changed attested upper digest that survives reboot. [FVF60 boot 1](../refs/logs/fvf60-fe3a528f.new#L1033), [boot 2](../refs/logs/fvf60-fe3a528f.new#L1656), [FVF61 boot 1](../refs/logs/fvf61-fe3a528f.new#L924) and [boot 2](../refs/logs/fvf61-fe3a528f.new#L1526) show `audit=1`, `usr_mount=ro` and an empty upper. Neither board exercised the transaction or the tamper test.

### SCP staging enrollment

**OMN-227 is open for the first physical RockPro64 enrollment.** Follow [GitHub #373](https://github.com/yubi-OS/yubiOS/issues/373) and the [agent guide](../tools/steady-control-plane/README.md#pair-one-test-device). This one-board pilot gates the Beta cut. Enrollment remains optional for users and local boot works without SCP.

1. Establish an empty staging fleet and record the board model and running build. Generate the client key and certificate request on the board. Return only the signed client certificate to the device and check the key match.
2. Use the one-time invitation. Compare the entire reporting-key fingerprint independently before approving the pending row. Keep both device private keys local and leave Secure Boot credentials untouched.
3. Send a signed report. Confirm one active device, a fresh server timestamp, ARM64 and a kernel matching the board. Commit a redacted receipt with UTC, build, agent revision and the results of these checks. Exclude codes, credentials, certificates, fingerprints and device identifiers.

[Staging CI](https://github.com/yubi-OS/yubiOS/actions/runs/53220230171/job/164808832988) verified transport and anonymous access controls. It cannot establish physical enrollment. Inventory does not satisfy the independent [OMN-211 checks](#runtime-integrity-verification).

## Ranked Roadmap (P0 to P3)

All P0 items sit under the umbrella [OMN-36](https://linear.app/omni-agent/issue/OMN-36).

### Tier P0: root-of-trust and security closures

| Rank | Issue | Gate | Dependencies |
|---|---|---|---|
| P0-1 | [OMN-46](https://linear.app/omni-agent/issue/OMN-46) | Fix U-Boot RPMB discovery, move StMM to RPMB-backed storage, prove owner `PK`/`KEK`/`db` and fTPM NV persist across a power cut with an advancing write counter | Attended boots; one-time RPMB key programming decision per eMMC part |
| P0-2 | [OMN-208](https://linear.app/omni-agent/issue/OMN-208) | `PK_null.auth` deletion, replay rejection, and owner-PK persistence across power loss | OMN-46 |
| P0-3 | [OMN-209](https://linear.app/omni-agent/issue/OMN-209) | Flash and enroll production `:latest` on ROCK 5B, RockPro64 and x86_64 with no root autologin and no `swu2f`; confirm the `splash quiet` boot splash | Attended hardware |
| P0-4 | [OMN-210](https://linear.app/omni-agent/issue/OMN-210) | Run `enroll-backup.sh` on both primary ARM64 boards and drill primary-key loss across LUKS2, `systemd-homed`, SSH, PAM and UKI re-sign; record the second `db` entry design in ADR-002 / ADR-034 | OMN-209 |
| P0-5 | [OMN-211](https://linear.app/omni-agent/issue/OMN-211) | [Verify ADR-035](#runtime-integrity-verification) on one physical board after the two-architecture VM pass | Production image with `audit=1` and the managed `/usr` transaction tool |
| P0-6 | [OMN-45](https://linear.app/omni-agent/issue/OMN-45) | Record the ROTPK decision: Path B for Beta with the fuse burn at GA, or a sacrificial-board rehearsal first | Maintainer decision; sacrificial board for option (b) |

### Tier P1: core OS lifecycle

| Rank | Issue | Gate | Dependencies |
|---|---|---|---|
| P1-1 | [OMN-212](https://linear.app/omni-agent/issue/OMN-212) | Hardware `bootc upgrade` -> attended UKI re-sign in `yubiOS-upgrade` (slot `9a` touch) -> reboot -> `bootc rollback` -> tampered-UKI A/B fallback on both ARM64 boards | OMN-209; `ci_test-uki-local-oci-vm.yml` green on current `main` |
| P1-2 | [OMN-213](https://linear.app/omni-agent/issue/OMN-213) | Signed per-board SD images and an x86_64 raw USB installer from `ci_mkosi-installer.yml`, with a non-author install walk-through | OMN-209 |
| P1-3 | [OMN-214](https://linear.app/omni-agent/issue/OMN-214) | Scheduled fedora-bootc and DHI digest refresh commits pushed to `main` (ADR-037) plus the digest-preserved `build-cache` registry mirror | `renovate.json`, `playbooks/digest-bump-recovery.md` |
| P1-4 | [OMN-215](https://linear.app/omni-agent/issue/OMN-215) | Release readiness rehearsal and independent final verification of `v0.9.0-beta.1` | Prior main rehearsal for readiness. All P0/P1 gates for the cut |
| P1-5 | [OMN-227](https://linear.app/omni-agent/issue/OMN-227) | [Enroll the first RockPro64 on SCP staging](#scp-staging-enrollment) and verify signed inventory | Owner-approved pairing and a physical RockPro64 |

### Tier P2: hardware matrix and platform polish

| Rank | Issue | Gate | Dependencies |
|---|---|---|---|
| P2-1 | [OMN-216](https://linear.app/omni-agent/issue/OMN-216) | x86_64 bare-metal 5-step log committed under `refs/logs/`, CHIPSEC run on real firmware, `bootc upgrade` + re-sign there | Bare-metal x86_64 host |
| P2-2 | [OMN-217](https://linear.app/omni-agent/issue/OMN-217) | Unsigned or modified UKI and `systemd-boot` refused by U-Boot on ROCK 5B and RockPro64, with logs kept | Attended hardware |
| P2-3 | [OMN-194](https://linear.app/omni-agent/issue/OMN-194) + [OMN-218](https://linear.app/omni-agent/issue/OMN-218) | OMN-194 closed on FVF50/51. Track OMN-218 for RK3588 `serial-getty@ttyS0` timeout, RTC/NTP secure-time sanity, RockPro64 HDMI audio, RK3399 suspend policy, per-board `rd.driver.pre` | OMN-209 |
| P2-4 | [OMN-167](https://linear.app/omni-agent/issue/OMN-167) | PineTab2 battery revival, UART at `1500000 8N1`, USB-boot installer, 5-step enrollment on the tablet | Physical tablet |

### Tier P3: attestation, assured profile, and ecosystem

| Rank | Issue | Gate | Dependencies |
|---|---|---|---|
| P3-1 | [OMN-205](https://linear.app/omni-agent/issue/OMN-205) + [OMN-219](https://linear.app/omni-agent/issue/OMN-219) | Keep `ci_assured_image.yml` green (run `51677447428`), real fTPM quotes, PCR 7/11 sealing decision, Keylime and Rekor v2 verification end to end | OMN-46 (non-volatile fTPM NV) |
| P3-2 | [OMN-220](https://linear.app/omni-agent/issue/OMN-220) | Antimony RPM in `:latest` current enough for a Beta security claim; `yubi-OS/chromium-provenance` idle since 2026-10-23 | none |
| P3-3 | [OMN-221](https://linear.app/omni-agent/issue/OMN-221) | Validate the rewrite of `TECHNICAL_PREVIEW.md` as a Beta quick start on the OMN-213 installer, with the hardware matrix, known limitations and `docs/THREAT_MODEL.md` deltas | OMN-213 |

Campaign and post-Beta items stay off the critical path: [OMN-204](https://linear.app/omni-agent/issue/OMN-204) (hardware kits, after the cut), [OMN-206](https://linear.app/omni-agent/issue/OMN-206) (GlobalPlatform TEE lab, after OMN-45 and OMN-46), OMN-135 (ADR-027) and OMN-144 (ADR-033).

## Execution Waves

These waves describe the original sequence. For completed steps and remaining checks, use [Gate Status](#gate-status).

| Wave | Work | Hardware needed | Exit evidence |
|---|---|---|---|
| 1 | OMN-215 docs (this file and the `refs/` record); CI hygiene: fix `ci_assured_image.yml`, re-run `diag_sign-matrix.yml` and `ci_test-uki-local-oci-vm.yml` on `main`; OMN-209 flash `:latest` on both ARM64 boards | ROCK 5B, RockPro64 (already on the bench) | Green runs on `main`; `:latest` UART logs under `refs/logs/` |
| 2 | [OMN-46](https://linear.app/omni-agent/issue/OMN-46): RockPro64 U-Boot `mmc 0` init fix (read-only `mmc rpmb read-counter` on `DA4032`, never a key write, because `rk3399` has a zero HUK), then the CID-pinned RPMB key ceremony on an OTP-HUK board; then OMN-208 replay and power-loss proof; then OMN-210 backup drill | RockPro64 for the `mmc 0` log; PineTab2, or the ROCK 5B's fitted eMMC module on `fe2e0000.mmc` once reseated, for the RPMB proof; ROCK 5B OTP rollback counter (ADR-038) for anti-rollback | RockPro64 `mmc info` on dev 0; RPMB counter read-back before and after a power cut on the OTP-HUK board; replay rejection log |
| 3 | OMN-211 ADR-035 composefs enforcement, signed IMA policy and tamper tests; then OMN-212 hardware upgrade and rollback | Both ARM64 boards | VM and one-board integrity results, then two-board upgrade, rollback and fallback UART logs |
| 4 | OMN-213 installer, OMN-214 pin resilience and OMN-215 readiness, then follow the release order below | x86_64 host for the USB image | Keyless-signed per-board media on the release; first scheduled refresh with a verified `build-cache` copy; Beta tag |
| 5 | After the cut: extended OMN-216 and OMN-217 checks beyond the mandatory OMN-209 enrollment and OMN-212 fallback, OMN-218 and OMN-167, then P3 (OMN-219 with OMN-205, OMN-220, OMN-221) | x86_64 bare metal, PineTab2 | Per-issue evidence as listed above |

## Cut Rule for v0.9.0-beta.1

1. Every P0 and P1 gate is closed with in-repo evidence on current `main`. The OMN-215 row records the prior readiness rehearsal. Final verification below is also mandatory.
2. `yubiOS-ci.yml`, `ci_dev_image.yml`, `ci_firmware-rk.yml`, `ci_mkosi-installer.yml` and `ci_test_bootc-filesystem.yml` are green on the tagged commit.
3. The full `tests/unit/` suite passes (267 Bats tests and 26 Python checks at the Technical Preview baseline; the count may only grow).
4. `docs/TODO.md` and `docs/BLOCKERS.md` carry no open P0 or P1 row.
5. P2 and P3 items may stay open at the cut and are listed as known limitations in the release notes.

### Release order and final evidence (OMN-215)

**Readiness in Git.** OMN-215 remains a mandatory P1 row. Close that row and its TODO only after the procedure is merged and an ordinary `yubiOS-ci.yml` dispatch on `main` passes the unit suite, including the release rejection and completion tests, and both offline gate checks. Cite that prior `run <id>` and the test paths in the row. This rehearsal uses no release input. O4 compares the workflow, verifier and regression test files against that run. Repeat the rehearsal if any of those files change. The Linear issue remains open until the final release is verified and published.

1. Complete every other P0/P1 requirement. For OMN-213 use a controlled draft release to rehearse signed media, verify all three targets, and keep the independent installation record. Require explicit ROCK 5B TPL distribution approval. Move resolved blockers out of the active table and reconcile the TODO list. Freeze the resulting `main` SHA.
2. On that SHA, run the four other cut workflows, including `ci_mkosi-installer.yml` with the intended `release_tag` and authorized ROCK 5B inclusion. Its upload job needs an existing draft release. Verify the final media, manifests, checksums and keyless signatures using [INSTALL.md](INSTALL.md). Repeat applicable physical tests if the tested bits changed. Keep the release unpublished.
3. Dispatch `yubiOS-ci.yml` on the frozen SHA with the same `release_tag`. R2 requires every P0/P1 row closed, including OMN-215. R3 checks the active registers. Only the executing workflow can defer its own O4 result during this preflight. Wait for the whole run to finish successfully, including both architectures. Ordinary CI, a skipped job and a green preflight alone cannot authorize publication.
4. Confirm all five workflows and the actual tag target. If needed, create the release tag at the verified SHA while the release stays in draft. From a clean checkout at that SHA, with GitHub CLI and a read-only `GH_TOKEN` or `GITHUB_TOKEN` for Actions, contents and draft assets, run the final check below. Use the two completed dispatch IDs from steps 2 and 3. Keep the output outside the checkout.

```sh
python3 scripts/verify-beta-gates.py --release-tag v0.9.0-beta.1 \
  --sha "$FROZEN_SHA" --finalize-run "$RELEASE_RUN_ID" \
  --installer-run "$INSTALLER_RUN_ID" --json ../beta-final.json
```

5. Require exit zero and `release_verified=true`. The final invocation reruns all gates without self-deferral. O5 matches the tag, SHA, workflows, successful signing job, media inventory and both release reports for the completed attempt. Asset names alone cannot prove byte integrity. Keep the independent signature and checksum results with the receipt. If any input changes, repeat verification. Publish only after these checks and the release-note review. Record the receipt, run links, tag SHA and signed asset identities on the release and in Linear before closing OMN-215. Do not edit the frozen commit to record its own outcome.

## Known Limitations for Beta.1

These items ship as written limits of `v0.9.0-beta.1`. Each one names the gate that closes it.

- **ESP-file Secure Boot persistence (OMN-46).** StandaloneMM storage is volatile on the tested ARM64 boards, so U-Boot reseeds `PK`, `KEK` and `db` from the ESP at each cold boot. A writer of the ESP can take Setup Mode ownership at the next boot (ADR-019 and ADR-020 amendments).
- **RockPro64 zero HUK (OMN-46, OMN-45).** OP-TEE on `rk3399` has no hardware unique key, so RPMB keys, secure-storage keys and TA storage keys derived from it are predictable. RPMB key programming is prohibited on this board.
- **OTP HUK provisioning (OMN-46, ADR-038).** Normal RK3588 builds leave a blank HUK untouched. Only a dedicated owner ceremony build can provision it. RK3566/RK3568 may still provision a blank HUK irreversibly on first secure-storage use. Verify board state independently of the SoC label.
- **Runtime integrity scope (OMN-211, ADR-035).** composefs `verity=require` enforces the image layer, the `/usr` upper is read-only by default and attested, IMA measures without appraising executables, `audit=1`, and SELinux stays off.
- **Antimony lag (OMN-220).** The image ships Antimony 156.0.8078.47 while Chrome stable is 159.0.8154.58 (checked 2026-12-14).
- **CHIPSEC is x86-64 only (ADR-024).** `yubiOS-chipsec-firstboot.service` skips ARM64 boards (`ConditionArchitecture=x86-64`). Boards enrolled before that change keep the stored `chipsec-firstboot.status=WARN` from their first boot.
- **Installer form (OMN-213, ADR-036).** x86_64 ships as a raw USB disk image with no hybrid ISO, and ROCK 5B media need `publish_rk3588_tpl=true`.

## Gate Status

`scripts/verify-beta-gates.py` parses this table (gate G8) on every `yubiOS-ci.yml` run. Status is one of `Open`, `Code Shipped (Hardware Proof Pending)` or `Closed`. A non-Open row must cite evidence that resolves: an existing repository path in backticks, `run <id>` or `PR #n`. In release mode (`--release-tag`) any P0 or P1 row that is not `Closed` fails the release (gate R2). R3 checks the active registers, O4 checks cited evidence and workflow results, and O5 checks completed release receipts during final verification. "Hardware Proof Pending" covers the attended board log or the first live run that the remaining-proof column names.

| Issue | Tier | Status | Code and CI evidence | Remaining proof |
|---|---|---|---|---|
| OMN-46 | P0 | Code Shipped (Hardware Proof Pending) | ADR-020 and ADR-038 in `docs/ADR.md`, `.github/workflows/ci_firmware-rk.yml`, `usr/lib/yubiOS/enroll-rpmb.sh` and `usr/lib/yubiOS/rollback-counter.sh`. RK3399 mmc 0 discovery is proven in `refs/logs/fvf51-rk3399-latest-production-2026-12-16.log` (run `49491990588`). `refs/logs/fvf53-377a57d6.new` L1031/1647 reports an unprogrammed counter and expected refusal. `refs/logs/fvf52-3df6266b.new` L916/1517 has no reachable eMMC and needs a secure reader. Wave 3 `refs/logs/fvf56-682f2f3d.new` L33/2526 reads OTP floor 0/64 in U-Boot but Linux reports `state-unreadable` L1595/4034. `refs/logs/fvf57-37dce524.new` L49/1643/2522/3948 confirms the expected unprovisioned-HUK skip in both layers. Production `refs/logs/fvf60-fe3a528f.new` L1653–1656 confirms the RK3399 refusal. `refs/logs/fvf61-fe3a528f.new` L1108/1523–1526 repeats the RK3588 firmware read, Linux failure and unreachable eMMC. | Resolve the Linux counter read failure, capture the RK3588 floor from Linux and run the RAM simulation with unchanged hardware words. Record RK3399 public EFUSE1 state. Never program RK3399. Separately prove RPMB-backed StMM owner PK/KEK/db, fTPM NV, write lock and advancing counter through power loss on an authorized CID-bound OTP-HUK board (reseated ROCK 5B or PineTab2). |
| OMN-208 | P0 | Closed | `usr/lib/yubiOS/verify-sb-lockdown.sh`; `usr/lib/yubiOS/enroll-sb.sh`; `PK_NULL_PURGED removed=4 dirs=3`, `SB_LOCKDOWN_OK context=enroll` and `SB_LOCKDOWN_OK context=boot` with `replay=rejected:ci_pk_null,owner_pk_stale,unauth_delete` on rk3588 and rk3399 `:latest` in `refs/logs/fvf50-rk3588-latest-production-2026-12-16.log` (run `49525329171`) and `refs/logs/fvf51-rk3399-latest-production-2026-12-16.log` (run `49491990588`; boot 2 after a power-on reset); corroborated by `refs/logs/fvf52-3df6266b.new` L582–584/1515 and `refs/logs/fvf53-377a57d6.new` L688–690/1218/1645. FVF55–57 repeat owner verification after power-off on `:dev` (L3828, L4055, L3984 respectively). Original analysis in `refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md`. FVF60 L693–695/1653 and FVF61 L590–592/1524 repeat the purge and replay checks on production build #428. | None for Beta; RPMB-backed variable persistence stays under OMN-46 |
| OMN-209 | P0 | Closed | [Production build #428](#arm64-production-from-rock1) at `fe3a528f`. Surface Pro 3 `refs/logs/fvf59-fe3a528f.new` (run `52936738834`), RockPro64 `refs/logs/fvf60-fe3a528f.new` (run `52949331503`) and ROCK 5B `refs/logs/fvf61-fe3a528f.new` (run `52964731119`) show 5/5 enrollment, owner Secure Boot and matching installed digests. The [operator confirmed](#x86_64-uefi-from-rock1) tokenless console refusal, absence of `swu2f`, green System Trust and the ROCK 5B splash. | None. Closed 2026-12-31. |
| OMN-210 | P0 | Code Shipped (Hardware Proof Pending) | `usr/lib/yubiOS/enroll-backup.sh`, `usr/lib/yubiOS/verify-backup.sh` and ADR-002 in `docs/ADR.md`. `refs/logs/fvf52-two-key-bench-2026-12-16.log` reached PAM, SSH and LUKS2 but stalled at homed. `refs/logs/fvf52-3df6266b.new` L1565–1575/1588–1594 shows LUKS2 then two slot 9a certificate failures before the fixes. | Repeat on both boards with a homed-compatible backup. Prove all five boundaries including db, then remove the primary and verify cold unlock, GDM/homed, sudo, SSH, backup UKI signing and acceptance on reboot. Record any skipped or failed steps. |
| OMN-211 | P0 | Code Shipped (Hardware Proof Pending) | ADR-035 in `docs/ADR.md`, `usr/lib/yubiOS/usr-txn.sh` and `usr/lib/bootc/kargs.d/50-yubiOS.toml`. PR #365 and [lifecycle run `52966294170`](https://github.com/yubi-OS/yubiOS/actions/runs/52966294170) passed EROFS, EIO and managed RPM reinstall with a persistent digest change on amd64 and arm64 VMs. FVF60 and FVF61 confirm audit enabled, read-only /usr and empty uppers on both boots. | Repeat on one physical board. Record EROFS on a direct write, EIO executing /usr/bin/true with a modified composefs object and a changed attested upper digest that survives reboot after a managed package reinstall. |
| OMN-45 | P0 | Closed | ADR-019 Beta Path B amendment and its 2026-12-16 sign-off in `docs/ADR.md`; `refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md` | None for Beta; the sacrificial-board ROTPK rehearsal and any fuse burn stay GA gates under OMN-36 |
| OMN-212 | P1 | Code Shipped (Hardware Proof Pending) | `usr/lib/yubiOS/yubios-upgrade.sh`, ADR-034/039 in `docs/ADR.md`, PR #355 and image run `51472705247`. `refs/logs/fvf52-two-key-bench-2026-12-16.log` L298–302 checked a pinned digest. `refs/logs/fvf52-3df6266b.new` L1595–1600 checked the floating tag with nothing staged. The later ERANGE failure and fix are separate. FVF54–57 span two fresh flashes, so the kernel change is outside the upgrade test. FVF60 and FVF61 also booted fresh installations with `blessed=already`. | Green current UKI VM run. On both boards change kernel, sign via PIV 9a, verify both UKIs, target IMA driver and loaded policy, match signed composefs digest on reboot, check health and blessing, roll back and reboot. Log altered-UKI refusal and automatic fallback, exhausted tries under forced health failure, watchdog reset and policy recovery. |
| OMN-213 | P1 | Code Shipped (Hardware Proof Pending) | `scripts/build-board-sd-image.sh`, `.github/workflows/ci_mkosi-installer.yml`, `docs/INSTALL.md` and `tests/vm/test-x86_64-selfservice-boot-ci.sh`. RockPro64 and x86 media built and x86 reached the OVMF wizard in run `50183463508` and run `51677450224`. Release signing was skipped. | Diagnose and rerun the x86 OVMF check. In [installer #151](https://github.com/yubi-OS/yubiOS/actions/runs/53132100909/job/164530787665) the first-boot probe reported `enroll=inactive` while the service was starting. RockPro64 passed, ROCK 5B was omitted and signing was skipped. Obtain ROCK 5B TPL approval. Verify signed, checksummed media for both boards and x86 USB, owner enrollment without runner keys and a non-author install through 5/5 from the docs alone. |
| OMN-214 | P1 | Closed | `.github/workflows/fetch-fedora-bootc-manifest.yml`, ADR-037 in `docs/ADR.md`, `playbooks/digest-bump-recovery.md`. Scheduled Fedora run `50091268913` verified anonymous mirror read-back and pushed c501729a. DHI run `50093151395` pushed 0baf8dbc. Follow-on run `50155961394` and run `50183463508` passed. Repeat scheduled pushes in run `51622196266` and run `51625186556`. | None for this milestone. Exact-commit release checks stay with OMN-215. |
| OMN-215 | P1 | Closed | Production build #428 (FVF59–61) also served as the readiness rehearsal. [CI run 52929843413](https://github.com/yubi-OS/yubiOS/actions/runs/52929843413) on `main` at `fe3a528f8a28` passed the amd64 and arm64 unit jobs and all 13 offline gates on each architecture. Each job reported 646 passes and 11 skips. Both ran the OMN-215 checks in `scripts/verify-beta-gates.py`, `tests/unit/test-verify-beta-gates.bats` and `tests/unit/test_beta_release.py`. | Keep Linear open through independent final verification and publication. Repeat the rehearsal if the workflow, verifier or regression tests change. |
| OMN-227 | P1 | Code Shipped (Hardware Proof Pending) | PR #367, `tools/steady-control-plane/agent/scp_agent.py`, `tools/steady-control-plane/staging.mjs` and [staging CI](https://github.com/yubi-OS/yubiOS/actions/runs/53220230171) run `53220230171`. | [#373](https://github.com/yubi-OS/yubiOS/issues/373) needs a redacted first-device receipt on main covering certificate match, owner approval and a fresh matching ARM64 report. |
| OMN-216 | P2 | Open | `refs/logs/fvf59-fe3a528f.new` records the Surface Pro 3 firmware, production enrollment and owner-key reboot. CHIPSEC returned WARN without a report. TPM initialization failed, IMA reported TPM bypass and systemd-cryptsetup ignored two FIDO2 options. | Obtain a conclusive CHIPSEC report and record an attended x86_64 upgrade, UKI re-sign and reboot. |
| OMN-217 | P2 | Open | none yet | Broader UKI and systemd-boot refusal matrix on both boards. OMN-212 requires automatic fallback from an invalid UKI before the cut |
| OMN-194 | P2 | Closed | `Containerfile.dev` (serial getty generator `type` check); `tests/unit/test-flash-and-image-hardening.bats`; Plymouth boot splash on `:latest` on both boards, and no `dev-ttyS0.device` wait or HDMI `ASoC error (-19)` bursts on ROCK 5B, in `refs/logs/fvf50-rk3588-latest-production-2026-12-16.log` and `refs/logs/fvf51-rk3399-latest-production-2026-12-16.log` | None |
| OMN-218 | P2 | Code Shipped (Hardware Proof Pending) | `Containerfile.dev` (serial getty generator `type` check); `tests/unit/test-flash-and-image-hardening.bats`; ROCK 5B `serial-getty@ttyS0` wait gone in `refs/logs/fvf50-rk3588-latest-production-2026-12-16.log`. FVF56 L3885–3886 and FVF57 L3788–3789 show fs-verity error -4 and OverlayFS warnings on both second boots. The /var unmount failure recurred in FVF60 L1172/1777 and FVF61 L1045/1647. | Verify three clean RockPro64 boots and retest ROCK 5B. Check RTC/NTP secure-time sanity, HDMI audio on both boards, RK3399 suspend policy, per-board `rd.driver.pre`, and the RockPro64 Bluetooth `BCM4345C5` and empty-PCIe probe timeouts seen in FVF51. Resolve the masked preset warning and failed /var unmounts (FVF56 L1132/4494 and FVF57 L1040/4299) |
| OMN-167 | P2 | Open | none yet | PineTab2 battery revival, UART, USB-boot installer and 5-step enrollment on the tablet |
| OMN-205 + OMN-219 | P3 | Code Shipped (Hardware Proof Pending) | `yubiOS.rego` (digest-pinned `buildkit-syft-scanner`); `PINNED.md` and historical assured image run `51677447428` | Persistent fTPM NV, a real quote, PCR 7/11 decision, Keylime and Rekor v2 verification end to end |
| OMN-220 | P3 | Open | `PINNED.md` (Antimony 156.0.8078.47 rows) | Rebuilt `antimony-v159` release with both PINNED.md rows and both Containerfile checksum pairs updated |
| OMN-221 | P3 | Code Shipped (Hardware Proof Pending) | `docs/INSTALL.md`; `docs/THREAT_MODEL.md` Beta deltas; `TECHNICAL_PREVIEW.md` and `docs/TECHNICAL_PREVIEW.md` rewritten as the Beta (`v0.9.0-beta.1`) Operator Quick-Start Guide | Linear marks the writing complete. Retain the OMN-213 non-author walk-through of the quick start and `docs/INSTALL.md` |
