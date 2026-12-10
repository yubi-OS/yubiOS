# RockPro64 (`rk3399`) Bring-Up, Enrollment, and `rpmdb.sqlite` WAL-on-composefs Fix (2026-12-09)

Status: evidence record
Date: 2026-12-09
Boards: Pine64 RockPro64 v2.1 (`rockpro64-rk3399`)
Commits: `fvf44` at `8455f1e3d4e5` (boot hang) vs `fvf45` at `c96a669e537c` (boot, enrollment, second boot)
Logs: UART captures `fvf44-4eedd419.new` and `fvf45-479505b5.new` (line numbers below refer to the ANSI-stripped `fvf45` log unless marked `f44`)
Flashed image: `docker.io/0mniteck/yubios@sha256:1c3331c06b58…` (`c96a669` dev arm64)

## Contents

1. [Summary](#summary)
2. [Boot timeline: `fvf44` vs `fvf45`](#boot-timeline-fvf44-vs-fvf45)
3. [Why the `dracut-initqueue` stall cleared](#why-the-dracut-initqueue-stall-cleared)
4. [Enrollment and second-boot evidence](#enrollment-and-second-boot-evidence)
5. [Step 5/5 PAM U2F: `rpmdb.sqlite` WAL on read-only composefs](#step-55-pam-u2f-rpmdbsqlite-wal-on-read-only-composefs)
6. [Firmware switch: `early_debug_console` (`CFG_EARLY_CONSOLE`)](#firmware-switch-early_debug_console-cfg_early_console)
7. [Remaining RK3399 work](#remaining-rk3399-work)
8. [Source files](#source-files)

## Summary

| Area | Result |
|---|---|
| Boot to GNOME on RockPro64 | Fixed at `c96a669e537c`: `dracut-initqueue` finds `LABEL=yubiOS-root`, switch-root into Fedora 45, `gdm.service` / `graphical.target` (L5038-5039) |
| Root cause of `fvf44` hang | `rd.driver.pre` preloaded Rockchip DRM drivers in early initramfs, racing U-Boot's active `vidconsole`; `dracut-initqueue` waited forever on `dev-disk-by\x2dlabel-yubiOS\x2droot.device` |
| Kernel DT peripherals + OP-TEE | Secure-Boot-signed `.dtbauto` UKI sections (OP-TEE-patched) + `CONFIG_OPTEE_LIB=y` |
| Enrollment Steps 1-4 | PASS (Secure Boot owner keys, LUKS2 FIDO2, `systemd-homed`, `ed25519-sk`) |
| Second boot | Owner UEFI Secure Boot enforced, FIDO2 LUKS2 unlock, 3-way `/usr` overlay, GDM, FIDO2 `systemd-homed` login |
| Enrollment Step 5 (PAM U2F) | FAIL on `fvf45`; root cause is the WAL-mode `rpmdb.sqlite` on read-only composefs `/usr`; two-layer fix landed, hardware re-verify pending |
| OP-TEE early UART console | Now a dispatch switch, `early_debug_console` (default `false` -> `CFG_EARLY_CONSOLE=n`) |

## Boot timeline: `fvf44` vs `fvf45`

| Milestone | `fvf44` (`8455f1e3d4e5`) | `fvf45` (`c96a669e537c`) |
|---|---|---|
| BL31 | `yubiOS-0dbc2874…` | L25 `BL31: v2.15.0(release):yubiOS-c96a669e537c…` |
| OP-TEE early console | no OP-TEE output | L27-102 full `I/TC` boot, L74 `OP-TEE version: 462e8e6`, L95 fTPM Early TA, L102 switch to normal world |
| U-Boot fTPM probe | `YUBIOS_TPM_OK` | L145 `YUBIOS_TPM_OK` |
| systemd-boot -> UKI | `Booting: Label: mmc 1 …/SD(1)` | L1090 same |
| Kernel | n/a (`quiet`) | L1938 `Linux 7.3.8-300.fc45.aarch64`, L1940 `Machine model: Pine64 RockPro64 v2.1` |
| Reserved memory | n/a | L1948 `0x30000000..0x323fffff (36864 KiB) nomap non-reusable optee@30000000` |
| OP-TEE driver | n/a | L2470 `optee: revision 4.11 (462e8e6793b988c5)`, L2481 `Using TEE-based EFI runtime variable services`, L2495 `optee: initialized driver` |
| fTPM | n/a | L2510-2512 `dev-tpm0.device`, `dev-tpmrm0.device`, `tpm2.target` |
| Display | n/a | `simpledrm` first; L2692-2702 `rockchip-drm` binds `ff900000.vop` + `ff940000.hdmi`, `[drm] Initialized rockchip 1.0.0` |
| Root device | stuck at `Job dev-disk-by\x2dlabel-yubiOS\x2droot.device/start running (6s / no limit)` (f44 L102, L217), then board reset | L2825 `mmcblk1: mmc1:aaaa SN128 119 GiB`, L2836 `Found device dev-disk-by\x2dlabel-yubiOS\x2droot.device` (`mmcblk1p2`), L2838 `Finished dracut-initqueue.service` |
| Switch-root | never | L2849 `Mounted sysroot.mount`, L2922-2923 switch-root, L2932 `Welcome to Fedora Linux 45 (Forty Five)!` |
| composefs | n/a | L3567 `Finished yubiOS-ostree-composefs-sync.service` |
| Desktop | n/a | L5038 `Started gdm.service`, L5039 `Reached target graphical.target` |

`fvf45` kernel cmdline (L1992) carries `root=LABEL=yubiOS-root`, `rd.driver.pre=tee,optee,tpm_ftpm_tee`, `rd.luks.options=fido2-device=auto,fido2-with-client-pin=yes,fido2-with-user-presence=yes`, and the `composefs.digest=` / `composefs=` pair.

Non-blocking noise in `fvf45`: L2381 `ima: No TPM chip found, activating TPM-bypass!` (IMA initializes before modular `tpm_ftpm_tee`), L2782 PCIe gen1 link-training timeout (no NVMe fitted), L3582/3584 stale `ttyAMA0` / `ttyS0` getty waits (`ttyS2` works), and repeated RPMB probe errors (`rpmb_get_dev_info:MMC device 0 init failed` L306, `rpmb_probe_next error 0xffff0008` e.g. L3379) while the StMM variable store still serves Secure Boot enrollment.

## Why the `dracut-initqueue` stall cleared

### 1. Rockchip DRM preloads removed from `rd.driver.pre`

Files: `usr/lib/bootc/kargs.d/50-yubiOS.toml`, `usr/lib/yubiOS/uki/uki-sync-and-sign.sh`.

| Commit | `rd.driver.pre` |
|---|---|
| `fvf44` / `8455f1e3d4e5` | `tee,optee,tpm_ftpm_tee,rockchipdrm,dw_hdmi_qp,phy_rockchip_samsung_hdptx,analogix_dp` |
| `fvf45` / `c96a669e537c` | `tee,optee,tpm_ftpm_tee` |

- The `fvf44` preload forced Rockchip DRM / VOP takeover in early initramfs while RK3399 U-Boot still drove its `vidconsole`. `dracut-initqueue` then waited with no limit on `dev-disk-by\x2dlabel-yubiOS\x2droot.device` before SD `mmcblk1` enumerated, and the board reset.
- With the trimmed list, `simpledrm` keeps the early console, `udev` loads `rockchip-drm` in its normal order (L2692-2702), and `mmcblk1` enumerates right after (L2825 -> L2836 -> L2838).
- `fvf44` booted with `quiet`, so its log shows the stall point without kernel DRM lines; the DRM preload is the only change on that path between the two commits.

### 2. Signed `.dtbauto` UKI sections with OP-TEE DT patching

File: `usr/lib/yubiOS/uki/patch-rockchip-dtb-optee.py`.

- The UKI ships Secure-Boot-signed `.dtbauto` PE sections for `rk3399-rockpro64.dtb` and `rk3588-rock-5b.dtb`.
- Each DTB is patched deterministically with `/reserved-memory/optee@30000000` (`0x30000000..0x323fffff`, `no-map`; `OPTEE_TZDRAM_REG = (0x30000000, 0x02400000)`) and `/firmware/optee` (`compatible = "linaro,optee-tz"`, `method = "smc"`).
- Kernel output matches the patched DTB: L1940 machine model, L1948 `optee@30000000` carve-out, L2465/L2470 OP-TEE conduit probe and revision.
- Caveat: systemd-boot and the stub do not log `.dtbauto` matches on UART, and `CONFIG_OPTEE_LIB=y` also lets U-Boot copy its own OP-TEE nodes into the OS DT. The log proves the final kernel DT carries the nodes; it does not attribute them to one source.

### 3. `CONFIG_OPTEE_LIB=y` in `yubios_ftpm.config`

- Added in `ci_firmware-rk.yml` (L583) and `scripts/lib/local-build-firmware.sh` (L153), with a `grep -qx CONFIG_OPTEE_LIB=y` guard in both (ci L965, local L329).
- Result on hardware: OP-TEE 4.11 (`462e8e6793b988c5`, L2470), StMM-backed EFI runtime variables (L2481), and `/dev/tpm0` + `/dev/tpmrm0` -> `tpm2.target` (L2510-2512).

## Enrollment and second-boot evidence

`yubiOS-enroll.service` starts at L3806 (CHIPSEC gate WARN at L3808, enrollment proceeds).

| Step | Script | Lines | Result |
|---|---|---|---|
| 1/5 UEFI Secure Boot | `enroll-sb.sh` | L3850-4786 | PASS: `PK_null.auth` cleared `SetupMode=0 -> 1` (L3850); PIV slot `9a` minted owner `PK` / `KEK` / `db` (L3928-3944); variables written through OP-TEE StandaloneMM with `PK` last to lock User Mode (L3952); verified (L4716); 4 EFI binaries re-signed (`systemd-bootaa64.efi`, `BOOTAA64.EFI`, `bootc_composefs-0a4a957a….efi`, `yubios-ima-mokvar-aa64.efi`, L4772-4786) |
| 2/5 LUKS2 FIDO2 | `enroll-luks.sh` | L4793-4837 | PASS: `/dev/mmcblk2p3` (on the fitted 29.1 GiB `DA4032` eMMC `mmcblk2`, while `/boot/EFI` and `yubiOS-root` ran off the 119.1 GiB SD card `mmcblk1p1`/`mmcblk1p2`), recovery key slot 1 (L4808), FIDO2 token slot 2 (L4817), `crypt > lvm > usr_a 1%, usr_b 1% -> /usr 3-way overlay, yubios-root 96%` (L4837) |
| 3/5 `systemd-homed` | `enroll-homed.sh` | L4863-4960 | PASS: LUKS2 FIDO2 home `/home/yubios.home` created and activated, `UID 60578` |
| 4/5 SSH | `enroll-ssh.sh` | L4973-4981 | PASS: FIDO2 resident `ed25519-sk` key (written to `/root/.ssh/id_ed25519_sk`; the script runs as root) |
| 5/5 PAM U2F | `enroll-pam.sh` | L5009-5027 | FAIL x3: `pam-u2f version package pam-u2f is not installed` / `0 is < 1.3.1` (L5012-5013); `yubiOS-enroll.service` failed (L5027) |

Second boot (L5459-9109+): new BL31 at L5459, `secureboot: Secure boot enabled` on the owner chain (L7378), `Please enter LUKS2 token PIN:` -> `Finished systemd-cryptsetup@crypt.service` (L8701-8754), `Finished yubiOS-lvm-usr-overlay.service` (L8787), `Started gdm.service` (L9109), and instant FIDO2 `systemd-homed` login for `yubios` (UID 60578).

Enrollment stays one-shot: `yubiOS-enroll.service` has `ConditionFirstBoot=yes`, and `ExecStartPost` skipped writing `/var/lib/yubiOS/.enrolled` after the Step 5 failure. On the `fvf45` board, finish Step 5 by hand (`yubiOS-enroll-pam`, or `pamu2fcfg -u yubios -o pam://yubiOS -i pam://yubiOS -N >> /etc/yubico/u2f_keys`) and touch the stamp; a re-image from the fixed build is the clean path.

## Step 5/5 PAM U2F: `rpmdb.sqlite` WAL on read-only composefs

### Packages present

- `pam-u2f-1.4.0-8.fc45` owns `/usr/lib64/security/pam_u2f.so`; `pamu2fcfg-1.4.0-8.fc45` (same SRPM) owns `/usr/bin/pamu2fcfg`. Both are listed at `Containerfile:39-40` and `mkosi.conf:50-51`.
- Both files exist in the flashed image layer, and a writable copy of its rpmdb answers `rpm -q` with both packages.

### Failure chain

1. During container rootfs assembly, `dnf` / `rpm` open `/usr/share/rpm/rpmdb.sqlite` read-write and switch it to WAL journal mode (header bytes `18..19 = 0x02 0x02`). The rpm-ostree macro `%_dbpath /usr/share/rpm` points rpm at that file.
2. Rootfs cleanup deletes `rpmdb.sqlite-shm` and `rpmdb.sqlite-wal`.
3. On the booted system `/usr` is read-only composefs (EROFS). SQLite needs the `-shm` / `-wal` sidecars to read a WAL database, cannot create them (`attempt to write a readonly database`), and rpm's sqlite backend has no immutable-open fallback.
4. `rpm -q pam-u2f --queryformat '%{VERSION}' 2>/dev/null` exits `1` and writes `package pam-u2f is not installed` to stdout.
5. `check_pam_u2f_version()` in `usr/lib/yubiOS/lib.sh` kept that stdout and appended the `echo 0` fallback, producing `"package pam-u2f is not installed\n0"`, which fails the `>= 1.3.1` gate with the exact text at L5012-5013.

Sandbox reproduction against the real image rpmdb (read-only directory, no sidecars) printed the same stdout; after `PRAGMA journal_mode=DELETE` on the same file, the read-only query returned `pam-u2f 1.4.0` / `pamu2fcfg 1.4.0` with exit `0`.

### Two-layer fix

| Layer | Files | Change |
|---|---|---|
| 1. Image | `Containerfile`, `Containerfile.dev`, `Containerfile.assured` | Before deleting the sidecars, run `PRAGMA journal_mode=DELETE` on every real path of `/usr/share/rpm/rpmdb.sqlite` and `/var/lib/rpm/rpmdb.sqlite`, then assert SQLite header bytes `18..19 == 0x01 0x01` (rollback mode). The switch checkpoints and rewrites the header with no wall-clock input, so reproducible-build comparisons hold. |
| 1. Gate | `yubiOS-bake.hcl` targets `yubios-smoke` and `yubios-dev-smoke` | Assert header bytes `= 11` via `od -An -tu1 -j18 -N2` and assert `rpmdb.sqlite-wal` / `rpmdb.sqlite-shm` are absent. |
| 2. Script | `usr/lib/yubiOS/lib.sh` `check_pam_u2f_version()` | Discard stdout on non-zero `rpm -q` and `dpkg-query` exits; fall back to `pamu2fcfg --version`; strip any release suffix; require a numeric version (`^[0-9]+(\.[0-9]+)+$`) or die with `Cannot determine installed pam-u2f version`; enforce `>= 1.3.1` (CVE-2025-23013). |
| 2. Script | `usr/lib/yubiOS/lib.sh` `enroll_pam_user()` | Pass `-o pam://yubiOS -i pam://yubiOS` to `pamu2fcfg`, matching `enroll-pam.sh` (fvf35 / OMN-36 origin fix). |

Unit coverage lives in `tests/unit/test-enroll-pam.bats` and `tests/unit/test-pam-u2f-stack.bats`. The mkosi-built read-only `/usr` (dm-verity) carries the same WAL risk and needs the same rollback-mode conversion before it ships.

## Firmware switch: `early_debug_console` (`CFG_EARLY_CONSOLE`)

`c96a669e537c` hard-coded `CFG_EARLY_CONSOLE=y` for rk3399 OP-TEE builds. That proved OP-TEE boots on the shared UART2 (L27-102), and it also left debug-level `D/TC` secure-world logging interleaved with kernel output at runtime (StMM session re-opens around L1040-1090, byte-level interleave at L2695 and L5086). The switch makes the early console opt-in.

| Surface | Behavior |
|---|---|
| `.github/workflows/ci_firmware-rk.yml` input | `early_debug_console`, boolean, `default: false`; inputs go 13 -> 14 of GitHub's 25 limit (4 external: `reason`, `Docker_push`, `burn_otp_fuses`, `early_debug_console`; 10 internal `ci_*`) |
| Mapping | `true` -> `OPTEE_EARLY_CONSOLE=y`, `false` -> `OPTEE_EARLY_CONSOLE=n` |
| OP-TEE make | `CFG_EARLY_CONSOLE="${OPTEE_EARLY_CONSOLE:-n}"` in both Rockchip OP-TEE builds (`ta_dev_kit` and the `BL32` rebuild), replacing the rk3399-only hard-coded `y` |
| Manifest | `optee_early_console=` recorded in `firmware-manifest.txt`; primary and repro legs share the input, so byte equality still holds |
| Scope | Every Rockchip lane (`rk3588`, `rk3399`, `rk3568`). Passing `n` explicitly also overrides OP-TEE's `CFG_EARLY_CONSOLE ?= y` default for `rk3568` (PineTab2). |
| `ci.yml` orchestrator | Sends only `Docker_push`, so orchestrated runs take `false` |
| Local builds | `scripts/lib/local-build-firmware.sh` and `scripts/build-local-images.sh` honor `YUBIOS_OPTEE_EARLY_CONSOLE=y` (default `n`, validated as `y|n`) and write `optee_early_console=` to the local manifest |
| Tests | `tests/unit/test-reproducible-build.bats` fails if `CFG_EARLY_CONSOLE=y` is hard-coded, if `CFG_EARLY_CONSOLE="${OPTEE_EARLY_CONSOLE:-n}"` appears other than twice, or if the local script loses its `n` default |

Bring-up dispatch with UART2 secure-world diagnostics:

```bash
gh workflow run ci_firmware-rk.yml -f Docker_push=true -f early_debug_console=true
```

Local equivalent: `YUBIOS_OPTEE_EARLY_CONSOLE=y scripts/build-local-images.sh firmware-rockpro64-rk3399`.

## Remaining RK3399 work

- Re-run Step 5/5 PAM U2F on RockPro64 with an image rebuilt from the rollback-mode rpmdb and the fixed `check_pam_u2f_version()`.
- Sacrificial OTP fuse / ROTPK rehearsal (`OMN-45`) and eMMC RPMB non-volatile variable write-lock proof (`OMN-46`); `fvf45` enumerates `mmcblk2rpmb` (`DA4032`, 16.0 MiB, L2704) in Linux while OP-TEE `legacy_rpmb_init` / `rpmb_probe_next` still returns `0xffff0008` during volatile-StMM boot.
- Optional for production builds: lower `CFG_TEE_CORE_LOG_LEVEL` or move OP-TEE off the shared UART when `early_debug_console=true` is used for longer sessions.

## Source files

- `usr/lib/bootc/kargs.d/50-yubiOS.toml`, `usr/lib/yubiOS/uki/uki-sync-and-sign.sh`, `usr/lib/yubiOS/uki/patch-rockchip-dtb-optee.py`
- `.github/workflows/ci_firmware-rk.yml`, `scripts/lib/local-build-firmware.sh`, `scripts/build-local-images.sh`
- `Containerfile`, `Containerfile.dev`, `Containerfile.assured`, `yubiOS-bake.hcl`
- `usr/lib/yubiOS/lib.sh`, `usr/lib/yubiOS/enroll-pam.sh`, `usr/lib/yubiOS/enroll.sh`
- `tests/unit/test-enroll-pam.bats`, `tests/unit/test-pam-u2f-stack.bats`, `tests/unit/test-reproducible-build.bats`
- Related: [refs/arm64-path-a-config-evidence-2026-11-12.md](arm64-path-a-config-evidence-2026-11-12.md), [refs/rock5b-hardware-milestone-and-uki-local-oci-2026-11-17.md](rock5b-hardware-milestone-and-uki-local-oci-2026-11-17.md), ADR-029 in [docs/ADR.md](../docs/ADR.md)
