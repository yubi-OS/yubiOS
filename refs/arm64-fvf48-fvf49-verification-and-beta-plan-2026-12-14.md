# ARM64 `fvf48` (ROCK 5B) and `fvf49` (RockPro64) Hardware Verification and Beta Plan (2026-12-14)

Status: evidence record
Date: 2026-12-14 (hardware runs captured 2026-12-13)
Boards: Radxa ROCK 5B (`rock5b-rk3588`, 16 GiB) and Pine64 RockPro64 v2.1 (`rockpro64-rk3399`, 4 GiB)
Commit: `yubi-OS/yubiOS@main` `e4579e9f4c03` (2026-12-12 23:24 UTC, "test(unit): assert generator getty links with -L, not -e")
Flash runs: `49057945778` (`rock5b-rk3588`, `SIGNKEY=test`, success) and `49044455341` (`rockpro64-rk3399`, `SIGNKEY=test`, success), both at `e4579e9f4c03`
Images: `docker.io/0mniteck/yubios:dev` `sha256:4872ab286185…` (flashed on both boards); `docker.io/0mniteck/yubios:latest` `sha256:1b06d0ae…` (built, not yet flashed)
Logs: UART captures `fvf48-ca97be01.new` (4,367 lines) and `fvf49-d451e0d5.new` (4,153 lines); line numbers refer to the ANSI- and NUL-stripped logs
Contract: [docs/BETA.md](../docs/BETA.md)
Tracking: [Linear project yubiOS Beta (v0.9.0-beta.1)](https://linear.app/omni-agent/project/yubios-beta-v090-beta1-00e54c3263a3) and [GitHub ProjectV2 board](https://github.com/orgs/yubi-OS/projects/11)

## Contents

1. [Summary](#summary)
2. [Build and CI chain](#build-and-ci-chain)
3. [Board identity](#board-identity)
4. [Subsystem checks with line citations](#subsystem-checks-with-line-citations)
5. [What serial output can't show](#what-serial-output-cant-show)
6. [Residual hardware quirks](#residual-hardware-quirks)
7. [Linear audit and the new Beta issues](#linear-audit-and-the-new-beta-issues)
8. [Source files](#source-files)

## Summary

| Area | Result |
|---|---|
| 5-step enrollment | PASS on both boards, including Step 5/5 PAM U2F on RockPro64 (open since `fvf45` on 2026-12-09) |
| Boot-disk-scoped LUKS2 | RockPro64 encrypts `mmcblk1p3` on the boot SD and logs `Ignoring foreign LUKS /dev/mmcblk2p3` for the fitted eMMC (`fvf49` L1665) |
| Owner UEFI Secure Boot | Second boot enforces on both boards (`fvf48` L2383, `fvf49` L2313) |
| GNOME System Trust panel | Green on both boards with `gnome-control-center` `v51.2.1-yubios.2`; OMN-193 closed Done on 2026-12-13 |
| `:dev` hygiene fixes from `5fec28b2` + `e4579e9f` | OP-TEE UART quiet, zero `world-writable` warnings, `clock-epoch`, `zram0` swap, `yubios-<id8>` hostname all PASS on both boards |
| Expected-zero failure | ROCK 5B `serial-getty@ttyS0` still waits 45 s for `dev-ttyS0.device` on both boots |
| Remaining Beta P0 | OMN-46 RPMB, OMN-208 `PK_null` replay, OMN-209 `:latest` on hardware, OMN-210 backup key drill, OMN-211 runtime integrity, OMN-45 ROTPK decision |

## Build and CI chain

| Step | Run | Commit | Result |
|---|---|---|---|
| `gnome-control-center` fork release `v51.2.1-yubios.2` | `ci_fork_gnome-control-center.yml` `49034745174` | run head `160bb615`; release `28f9899455cc` | success |
| `:dev` image with the System Trust probe fix | `ci_dev_image.yml` `49035678410` | `5fec28b23c2f` | success |
| Production image and unit suite | `yubiOS-ci.yml` `49039916730` | `e4579e9f4c03` | success |
| ROCK 5B flash and boot check | `ci_flash-device-e2e.yml` `49057945778` | `e4579e9f4c03` | success |
| RockPro64 flash and boot check | `ci_flash-device-e2e.yml` `49044455341` | `e4579e9f4c03` | success |

The `clock-epoch` both boards report, `2026-12-12 22:40:15 UTC`, is the `5fec28b2` commit time, which confirms the `SOURCE_DATE_EPOCH` stamp came from the expected source.

## Board identity

| Log | Board | U-Boot | Kernel | Lines |
|---|---|---|---|---|
| `fvf48` | Radxa ROCK 5B `rk3588`, 16 GiB | `2027.01-rc2-gf7f5109cd84f` | `7.3.8-300.fc45.aarch64` | L17, L19, L42; second boot L2354-L2379 |
| `fvf49` | Pine64 RockPro64 v2.1 `rk3399`, 4 GiB | `2027.01-rc2-gd87bcab4238c` | `7.3.8-300.fc45.aarch64` | L29, L33, L57; second boot L2281-L2309 |

Both boards run BL31 `v2.15.0 yubiOS-37d02519` and OP-TEE `4.11`.

## Subsystem checks with line citations

| # | Check | `fvf48` (ROCK 5B) | `fvf49` (RockPro64) |
|---|---|---|---|
| 1 | OP-TEE UART quiet (`CFG_EARLY_CONSOLE=n`) | 0 `I/TC` or `D/TC` lines; OP-TEE driver L637, init L647 and L2988; `tpm0`/`tpmrm0` L667-L668 and L3005-L3006; `YUBIOS_TPM_OK` L33 and L2370 | 0 lines; OP-TEE L569, init L586 and L2839; `tpm` L601-L602 and L2854; `YUBIOS_TPM_OK` L48 and L2300 |
| 2a | `world-writable` warnings | 0 | 0 |
| 2b | `clock-epoch` `2026-12-12 22:40:15 UTC` | L1085, L3427 | L978, L3239 |
| 2c | `zram0` swap | 4 GiB, L1328-L1329 and L3648-L3649 | 1.8 GiB, L1213-L1215 and L3453-L3454 |
| 2d | Hostname `yubios-<id8>` | `yubios-a849aa3e` L1580; second boot L3436 | `yubios-7f11aca5` L1585; second boot L3245 |
| 2e | 45 s tty timeouts | FAIL: `dev-ttyS0` timed out on both boots (L1574-L1575, L3879-L3880); 0 `ttyAMA0` | PASS: 0 |
| 3 | Step 1/5 Secure Boot | `PK_null` L1589; `PK`/`KEK`/`db` from slot `9a` L1590-L1636 through StMM (L1614); 4 PE binaries re-signed L1638-L1652; second boot `Secure boot enabled` L2383 | L1594-L1657; StMM L1619; second boot L2313 |
| 4 | Step 2/5 LUKS2 + LVM on the boot disk | FIDO2 on `/dev/hidraw1` L1659; `p3` 229.8 GiB L1674; 0 stale `crypto_LUKS` warnings; FIDO2 key slot 2 L1760; `/usr` overlay L1766 | FIDO2 on `/dev/hidraw7` L1664; `Ignoring foreign LUKS /dev/mmcblk2p3` L1665; `p3` 110.6 GiB L1680; key slot 2 L1766; overlay L1772 |
| 4 | Second boot decrypt + overlay | `systemd-cryptsetup@crypt` L3657 -> L3697 (about 9 s with PIN entry); overlay L3704; `lsblk` L4068-L4083 | L3463 -> L3522 (about 1 m 29 s waiting on PIN entry); overlay L3529; `lsblk` L3838-L3859 shows `mmcblk2p3` untouched |
| 5 | Step 3/5 `systemd-homed` | `/home/yubios.home` on `yubios-root` L1786; 164.7 G L4070; `inactive -> active` L3964 -> L4045 | L1792; 79.2 G L3840; L3798 -> L3812 |
| 6 | Step 4/5 `ed25519-sk` | `yubios@a849aa3e` L1892, `SHA256:aFn1DTi8…` L1906; staged at `/var/lib/yubiOS/ssh/yubios/id_ed25519_sk` L1903 and L1920 | `yubios@7f11aca5` L1895, `SHA256:N617EaPh…` L1906; staged L1903 and L1920 |
| 6 | Overwrite prompt, `/root/.ssh` writes | 0 and 0 | 0 and 0 |
| 7 | Step 5/5 PAM U2F | `PAM U2F enrolled for yubios.` L1942 | `PAM U2F enrolled for yubios.` L1942 |
| 7 | GNOME Wayland login on the second boot | `gdm` L3865, `graphical.target` L3883, `session-4 … User yubios` L4099, poweroff from `yubios@` L4093 | `gdm` L3781, `graphical.target` L3783, session L3872, poweroff L3866 |

Each board staged its own `ed25519-sk` stub under `/var/lib/yubiOS/ssh/yubios/`. Both public keys carry the application `ssh:yubiOS` with different key material, and neither board printed an Overwrite prompt, which indicates the two resident credentials coexist on one YubiKey.

The serial logs also print test-only LUKS2 and `systemd-homed` recovery keys during enrollment. This record omits them on purpose; treat any copy of the raw logs as test material and keep production recovery keys off shared consoles.

## What serial output can't show

- `yubiOS-ssh-stub-import.service` writes no journal line to the serial console on the second boot. Only the enrollment notice appears (L1921 on both boards).
- The `.pam-u2f-enrolled` marker (mode 0644) and the System Trust panel are GUI-only. Their green state rests on the maintainer's on-device check on 2026-12-13.
- To confirm both resident SSH credentials directly, run `ssh-keygen -K` or `ykman fido credentials list` against the shared YubiKey.

## Residual hardware quirks

| # | Board | Quirk | Lines | Tracking |
|---|---|---|---|---|
| 1 | ROCK 5B | `serial-getty@ttyS0` waits 45 s on both boots; `/dev/ttyS0` exists (L4063) but `dev-ttyS0.device` never activates. The `yubios-dev-serial-getty-generator` fix works on RK3399 only | L1574-L1575, L3879-L3880 | OMN-218 |
| 2 | Both | U-Boot `rpmb_get_dev_info: MMC device 0 init failed`, while Linux on RockPro64 enumerates `mmcblk2rpmb` (`mmc2:0001 DA4032 16.0 MiB`) | `fvf48` L2374, `fvf49` L2304 | OMN-46 |
| 3 | ROCK 5B | 180 `hdmi-audio-codec … ASoC error (-19)` lines plus `Unknown ELD version 0` | throughout | OMN-194, OMN-218 |
| 4 | RockPro64 | One `fs-verity (mmcblk1p2, inode 284515): Error -4` with `overlayfs … failed to load fs-verity info` on the second boot | L3507-L3508 | OMN-211 |
| 5 | RockPro64 | `ASoC error (-22)`, Bluetooth baudrate and reset failures, PCIe probe `-110` | L1983-L1984, L3792-L3793 | OMN-218 |
| 6 | RockPro64 | `Failed unmounting run-yubiOS-ab-usr-base.mount` on the first shutdown only; clean on the second (L4050) | L2178 | OMN-212 |
| 7 | Both | `Failed unmounting var.mount` and `sd-umount … /etc busy` on every shutdown; poweroff still completes | shutdown tail | watch only |
| 8 | Both | `sfdisk` labels the new `p3` type `unknown`, prints a stray `/dev/mmcblk1p4: Done.`, and reports `Re-reading the partition table failed`; enrollment continues | `fvf48` L1674-L1684, `fvf49` L1680-L1690 | OMN-213 |

## Linear audit and the new Beta issues

The 2026-12-13 audit of team `OMN` counted 31 open issues (5 backlog, 15 todo, 11 in progress, 0 triage), with 142 completed and 7 canceled. Closing OMN-193 left 30 open. Six of them are yubiOS-core engineering: OMN-36, OMN-45, OMN-46, OMN-167, OMN-194, and OMN-193 before it closed. The other open issues belong to parallel tracks (Venus, GrapheneOS, crowdfunding, business, ADR backlog, papers) and stay off the Beta critical path.

Linear updates made on 2026-12-13, each read back:

| Issue | Update | State after |
|---|---|---|
| OMN-193 (System Trust panel and `gnome-control-center` fork pipeline) | Hardware-verified comment on both boards | Done |
| OMN-36 (ARM64 Path A umbrella) | Two-board evidence comment with residuals | In Progress |
| OMN-46 (OP-TEE / RPMB / fTPM / U-Boot evidence) | Partial-progress comment: StMM owner-key enrollment proven; RPMB and fTPM NV not yet proven | In Progress |
| OMN-45, OMN-167, OMN-194 | No change | unchanged |

Fourteen Beta gaps had no Linear issue. They are filed as `OMN-208` to `OMN-221`:

| Token | Tier | Title |
|---|---|---|
| OMN-208 | P0 | Prove `PK_null.auth` deletion and replay rejection plus owner-PK persistence across power loss |
| OMN-209 | P0 | Flash and enroll production `:latest` on ROCK 5B, RockPro64 and x86_64 with no root autologin and no `swu2f` |
| OMN-210 | P0 | Run `enroll-backup.sh` on hardware and drill primary-key loss (LUKS2, `systemd-homed`, SSH, PAM, Secure Boot re-sign) |
| OMN-211 | P0 | ADR and implementation: IMA appraisal vs composefs-only, `audit=1`, SELinux decision, writable `/usr` overlay scope |
| OMN-212 | P1 | Hardware `bootc upgrade` -> `yubiOS-uki-resign` -> reboot -> `bootc rollback` -> tampered-UKI A/B fallback |
| OMN-213 | P1 | Signed per-board SD images and an x86_64 USB/ISO installer from `ci_mkosi-installer.yml` with a non-author walk-through |
| OMN-214 | P1 | Scheduled fedora-bootc and DHI digest refresh PRs plus a registry mirror |
| OMN-215 | P1 | Write `docs/BETA.md` exit criteria and a release-gate workflow; cut `v0.9.0-beta.1` |
| OMN-216 | P2 | x86_64 bare-metal proof with a kept log, CHIPSEC on real firmware, upgrade and re-sign |
| OMN-217 | P2 | ARM64 negative Secure Boot tamper test on hardware |
| OMN-218 | P2 | Rockchip polish: RK3588 `ttyS0` getty, RTC/NTP sanity, RockPro64 HDMI audio, RK3399 suspend policy, per-board `rd.driver.pre` |
| OMN-219 | P3 | fTPM PCR sealing plus Keylime and Rekor v2 verification |
| OMN-220 | P3 | Antimony RPM parity and freshness in `:latest` |
| OMN-221 | P3 | Beta docs and onboarding: quick start, hardware matrix, known limitations, threat-model deltas |

Repo drift found by the same audit and fixed alongside this record: the `TECHNICAL_PREVIEW.md` release badge (`v0.8.94` -> `v0.8.96`), the `docs/TODO.md` claim that `diag_sign-matrix` was never green (run `43714763955` succeeded on 2026-11-15 at `4825c57350`), and the RockPro64 Step 5/5 rows in `docs/TODO.md` and `docs/BLOCKERS.md`.

## Source files

- [docs/BETA.md](../docs/BETA.md): the Beta promotion contract this record feeds
- [docs/TODO.md](../docs/TODO.md) and [docs/BLOCKERS.md](../docs/BLOCKERS.md): updated 2026-12-14
- [refs/rockpro64-rk3399-bringup-and-rpmdb-wal-2026-12-09.md](rockpro64-rk3399-bringup-and-rpmdb-wal-2026-12-09.md): the `fvf45` record whose Step 5/5 item this run closes
- [refs/technical-preview-entry-criteria-2026-11-12.md](technical-preview-entry-criteria-2026-11-12.md): the Technical Preview entry bar
- `usr/lib/yubiOS/enroll-backup.sh`, `usr/lib/bootc/kargs.d/50-yubiOS.toml`, `Containerfile.dev`: the files the P0 gates act on
