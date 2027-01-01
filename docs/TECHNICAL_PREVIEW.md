<div align="center">

<img src="https://raw.githubusercontent.com/yubi-OS/assets/main/ads/yubiOS_Technical_Preview.jpg" alt="yubiOS Technical Preview — Assume Nothing. Prove Everything." width="100%" style="border-radius:12px;"/>

# yubiOS Beta (v0.9.0-beta.1) Operator Quick-Start Guide

This guide replaces the Technical Preview (`v0.8.96`) quick start. It targets the `v0.9.0-beta.1` cut defined in [`docs/BETA.md`](BETA.md); the fork, build and flash paths below still work for developers.

**Assume Nothing. Prove Everything. Your keys. Your machine. Verifiably yours.**

[![License: LGPL-2.1](https://img.shields.io/badge/license-LGPL--2.1-magenta?style=flat-square)](../LICENSE)
[![Release: v0.8.96](https://img.shields.io/badge/release-v0.8.96-blueviolet?style=flat-square)](https://github.com/yubi-OS/yubiOS/releases)
[![Target: v0.9.0-beta.1](https://img.shields.io/badge/target-v0.9.0--beta.1-orange?style=flat-square)](BETA.md)
[![U2F/HSM 5](https://img.shields.io/badge/YubiKey-5%20series-ff1493?style=flat-square)](https://www.yubico.com)
[![Hardware Demo](https://img.shields.io/badge/asciinema-Hardware%20Demo-00d787?style=flat-square)](https://asciinema.org/a/Dkrz2ygBlVlRFF8W)

[**Quick Start (Fork -> Deploy -> Flash)**](#quick-start-fork--builddeploy--flash--enroll) · [**Step 1: Fork**](#step-1-fork--configure-the-repository) · [**Step 2: Build or Pull**](#step-2-build-or-pull-the-yubios-image) · [**Step 3: Flash SD / Disk**](#step-3-flash-to-sd-card-or-disk) · [**Step 4: Enroll U2F/HSM**](#step-4-first-boot--5-step-u2fhsm-enrollment) · [**Step 5: Day-2 Upgrades**](#step-5-boot-desktop--day-2-upgrades) · [**Step 6: Backup, Upgrade, `/usr`**](#step-6-backup-key-upgrades-and-usr-transactions) · [**Install Guide**](INSTALL.md) · [**Operational Playbook**](PLAYBOOK.md)

</div>

---

## Overview

**yubiOS** is an immutable, [bootc](https://github.com/bootc-dev/bootc)-delivered Linux operating system that uses the owner's **U2F/HSM 5** for signing, unlock and login. On x86_64 the PC's UEFI firmware still controls Secure Boot enforcement. The TF-A, OP-TEE and U-Boot details below apply to Rockchip boards.

| Trust Boundary | Mechanism | Hardware Anchor |
|---|---|---|
| **1. UEFI Secure Boot & Type2 UKI** | `systemd-boot` + Type2 UKI (`.linux` + `.initrd` + `.cmdline` + `.splash`) verified against the owner’s `db` | **U2F/HSM PIV Slot `9a`** (`RSA-2048`, `systemd-sbsign` + `PKCS#11`) |
| **2. Root Integrity (`/` & `/usr`)** | Read-only `composefs` (`verity=require`) + 3-way A/B `/usr` OverlayFS on LVM (`usr_a`, `usr_b`) | **Composefs SHA-512 Digest** embedded in signed UKI `.cmdline` |
| **3. Disk Encryption (`crypt`)** | LUKS2 partition (`p3`) + LVM VG `lvm` (`usr_a`, `usr_b`, `yubios-root`) | **U2F/HSM FIDO2 `hmac-secret`** (`systemd-cryptenroll`, PIN + touch) |
| **4. User Home Directory** | Per-user LUKS2 + BTRFS volume (`/var/home/<user>.home`) | **U2F/HSM FIDO2** (`systemd-homed` + `pam_systemd_home.so`) |
| **5. SSH & Local Privilege (`sudo`)** | Discoverable `ed25519-sk` resident SSH key + `pam_u2f.so` | **U2F/HSM FIDO2 / U2F** (`verify-required`, physical touch per action) |
| **6. Measured Boot & Runtime Integrity** | Rockchip TF-A `BL31` + OP-TEE `4.11` `fTPM` (PCRs `0..7`, `11`) + Linux IMA SHA-256 (`ima_policy=tcb`) | **OP-TEE `fTPM` (`/dev/tpmrm0`)** + **U2F/HSM Attestation** |

---

## Beta Operator Quick Start (v0.9.0-beta.1)

Pick the path that matches what you have:

| You have | Path | Guide |
|---|---|---|
| An x86_64 UEFI PC, an owner key and the ARM64 rock1 runner | Flash production `:latest` and verify owner Secure Boot on the PC | [x86_64 from rock1](#x86_64-uefi-from-rock1) |
| A supported board or PC and a U2F/HSM | Once signed release media are available, download, verify, write and enroll | [`docs/INSTALL.md`](INSTALL.md) sections 1 to 7 |
| A Linux host and no wish to trust release media | Build the same media from the digest-pinned `:latest` image with `scripts/build-board-sd-image.sh` | [`docs/INSTALL.md`](INSTALL.md) section 8 |
| A fork and a self-hosted flashing runner | Fork, build or pull, flash with `ci_flash-device-e2e.yml` | Steps 1 to 5 below |

Operator checklist for the self-service path:

1. Verify `SHA256SUMS` and each image with `cosign verify-blob` against the `ci_mkosi-installer.yml` workflow identity ([`docs/INSTALL.md`](INSTALL.md) section 2). Stop on any failure.
2. Write `yubios-<board>.img.zst` to the SD card or USB stick with `zstd -dc ... | dd`.
3. Boot with the primary U2F/HSM inserted. The media carry no Secure Boot keys (`owner-setup-mode`), so the first boot enrolls your key as the platform owner.
4. Complete the 5-step `yubiOS-enroll` wizard (Step 4 below) and wait for `[yubiOS] ENROLL_COMPLETE user=<name>` before you reboot. Store the LUKS2 and homed recovery keys offline; serial output shows `[recovery key hidden on serial]` in their place.
5. Reboot. The second boot enforces Secure Boot with your keys, unlocks LUKS2 with FIDO2, and shows your homed user in GDM.
6. Enroll a backup key with `sudo yubiOS-enroll-backup`, then confirm with `sudo yubiOS-verify-backup` (Step 6).
7. Run image upgrades only through `sudo yubiOS-upgrade` and package changes only through `sudo yubiOS-usr-txn` (Step 6).

## Supported Hardware Tiers (Beta.1)

[`docs/BETA.md`](BETA.md) holds the authoritative tiers. Hardware results through January 1, 2027.

| Tier | Target | Beta.1 status |
|---|---|---|
| Primary | Radxa ROCK 5B (`rk3588`) | [FVF61](../refs/logs/fvf61-fe3a528f.new#L1523-L1526) confirms owner Secure Boot after power-off. U-Boot reads the OTP floor, but Linux reports `state-unreadable` and cannot reach eMMC. Release media require `publish_rk3588_tpl=true` and TPL distribution approval. |
| Primary | Pine64 RockPro64 v2.1 (`rk3399`) | [FVF60](../refs/logs/fvf60-fe3a528f.new#L1653-L1656) confirms owner Secure Boot after power-off. The board reloads variables from the ESP. Its zero hardware unique key (HUK) prevents safe RPMB provisioning. Leave the RPMB key unprogrammed. |
| Primary | x86_64 UEFI in Setup Mode | [FVF59](../refs/logs/fvf59-fe3a528f.new) shows a Microsoft Surface Pro 3 completing all five production enrollment steps and rebooting with owner Secure Boot enabled. [OMN-209](https://linear.app/omni-agent/issue/OMN-209) is closed. |
| Experimental | Pine64 PineTab2 (`rk3566`) | Build the media yourself; blob-free TPL bring-up continues (OMN-167). |

---

## Hardware & Host Prerequisites

1. **U2F/HSM 5 Series** (firmware `>= 5.2.3` for `ed25519-sk` and FIDO2 `hmac-secret`):
   - Set a FIDO2 PIN (minimum 8 characters) before starting:
     ```bash
     ykman fido access change-pin
     ```
   - Use a dedicated owner token. The wizard checks for an RSA-2048 key in PIV slot `9a` and can provision it during enrollment. If prompted to replace a key you still need, decline and stop. For the x86_64 procedure below, connect the owner token to the PC during first boot.
2. **Target Hardware or VM:**
   - **Primary ARM64 boards** include the Radxa ROCK 5B (`rk3588`, 16 GB RAM recommended) and Pine64 RockPro64 (`rk3399`). Use a microSD card of at least 32 GB, preferably 64 GB or larger. The Pine64 PineTab2 (`rk3566`) remains experimental.
   - **x86_64 UEFI PC:** use a test machine with a firmware recovery path and support for owner key enrollment in Setup Mode. Back up the existing keys and recovery material before changing firmware settings.
   - **x86_64 / ARM64 UEFI VM:** QEMU/KVM with `bcvk` (`v0.22.0-yubios.1`), `swtpm`, and either physical U2F/HSM USB passthrough (`--u2f-hsm`) or software FIDO2 (`--swu2f`).
3. **Flashing / Build Host:**
   - Local Bake builds use Docker. The direct flasher uses rootful Podman on Linux. Use a host matching the target architecture or the [rock1 cross-architecture path](#x86_64-uefi-from-rock1).

---

## Quick Start: Fork -> Build/Deploy -> Flash -> Enroll

```text
┌──────────────────────┐     ┌──────────────────────────┐     ┌──────────────────────────┐     ┌──────────────────────────┐
│ 1. Fork Repository   │────►│ 2. Build / Deploy Image  │────►│ 3. Flash SD Card / Disk  │────►│ 4. Boot & Enroll U2F/HSM │
│ github.com/yubi-OS/  │     │ GitHub Actions CI or     │     │ ci_flash-device-e2e.yml  │     │ Dual HDMI + UART Wizard  │
│ yubiOS -> your-fork  │     │ build-local-images.sh    │     │ or flash-device-e2e.sh   │     │ 5-Step Hardware Ceremony │
└──────────────────────┘     └──────────────────────────┘     └──────────────────────────┘     └──────────────────────────┘
```

---

## Step 1: Fork & Configure the Repository

1. **Fork on GitHub:**
   Click **Fork** on [`https://github.com/yubi-OS/yubiOS`](https://github.com/yubi-OS/yubiOS) (or use the GitHub CLI):
   ```bash
   gh repo fork yubi-OS/yubiOS --clone=true
   cd yubiOS
   ```
2. **Configure GitHub Actions (Optional, for CI Image Publishing & Automated SD Flashing):**
   - In your fork on GitHub, open **Settings -> Secrets and variables -> Actions** and add:
     - `DOCKER`: Your Docker Hub Personal Access Token (used by `yubiOS-ci.yml` and `ci_dev_image.yml` when `Docker_push=true`).
   - Register an ARM64 runner with a card reader under **Settings → Actions → Runners** with labels `[self-hosted, Linux, ARM64, KVM]`. Only optional flash-time signing needs a token on the runner. FVF60 and FVF61 used the owner token on the board.

---

## Step 2: Build or Pull the yubiOS Image

Choose one of the three paths below:

### Option 2A: Pull the Official Signed & Attested Image (Fastest)

```bash
# Pull the production image (or :dev for serial root-autologin + swu2f test tooling)
docker pull docker.io/0mniteck/yubios:latest

# Verify the cosign signature, SPDX SBOM, and SLSA v1.0 provenance attestations
IMAGE_REF=docker.io/0mniteck/yubios:latest bash tests/verify-oci-attestations.sh
```

### Option 2B: Build & Publish Firmware + OS Images via GitHub Actions on Your Fork

For x86_64, select the OS workflow for your channel. Skip the Rockchip firmware build. The ARM64 machine used to flash x86_64 media is separate from the image build runners.

```bash
# 1. Refresh upstream Fedora bootc & DHI base digests (if needed)
gh workflow run fetch-fedora-bootc-manifest.yml
gh workflow run fetch-dhi-manifest.yml

# 2. Build & push the ARM64 Secure World + U-Boot UEFI firmware bundles
#    (TF-A BL31 v2.15.0 + OP-TEE 4.11 fTPM/StandaloneMM + EDK2 StMM + U-Boot UEFI BL33)
#    Publishes docker.io/0mniteck/yubios:firmware-{rock5b-rk3588,rockpro64-rk3399,pinetab2-rk3566,qemu-arm64}
#    containing u-boot-rockchip.bin and u-boot-rockchip-spi.bin
gh workflow run ci_firmware-rk.yml -f Docker_push=true
#    Board bring-up only: add -f early_debug_console=true to enable OP-TEE CFG_EARLY_CONSOLE=y
#    (secure-world debug output on UART2 /dev/ttyS2 at 115200). Default false -> CFG_EARLY_CONSOLE=n.
#    gh workflow run ci_firmware-rk.yml -f Docker_push=true -f early_debug_console=true

# 3. Build & push the production OS image (:latest and :<sha>)
gh workflow run yubiOS-ci.yml -f Docker_push=true

# 4. Build & push the dev/test OS image (:dev and :dev-<sha>)
gh workflow run ci_dev_image.yml -f Docker_push=true
```

#### Initial Secure Boot Keys & Firmware Binaries on `/boot`

- **Build signing.** Both OS workflows run `usr/lib/yubiOS/uki/stage-ci-sb-keys.sh`. The [AMD64 development build](https://github.com/yubi-OS/yubiOS/actions/runs/52871707503/job/163678521833) used the swu2f and SoftHSM fallback. The PC owner supplies the physical key at enrollment.
- **Included in the Image & Workflow Artifact Export:**
  - Baked into the OCI image at `/usr/lib/yubiOS/secureboot/`, `/boot/EFI/yubiOS/secureboot/`, and `/boot/EFI/yubiOS/keys/`.
  - Saved in the workflow artifact (`reproducibility-production-arm64-<sha>` and `reproducibility-dev-arm64-<sha>`) under `secureboot/` and `EFI/yubiOS/{secureboot,keys}/`.
- **Deployed to `/boot` After `bootc install`:**
  - `scripts/flash-device-e2e.sh` and `yubiOS-ostree-composefs-sync.service` deploy the Secure Boot keys to both `/boot/EFI/yubiOS/secureboot/` and `/boot/EFI/yubiOS/keys/` (matching `enroll-sb.sh`, so Secure Boot can be enrolled before first boot or via `yubiOS-enroll-sb prebuilt`).
  - On Rockchip boards only, `scripts/flash-device-e2e.sh` also saves `/boot/u-boot-rockchip.bin` and `/boot/u-boot-rockchip-spi.bin` (plus `/boot/EFI/yubiOS/firmware/`) directly onto `/boot`.

Every CI build enforces:
- **OPA/Rego Build Policy (`yubiOS.rego`):** Rejects any unpinned or floating base image before a single layer executes.
- **ADR-014 Rootless Docker-in-Docker:** Runs BuildKit inside a rootless daemon on the digest-pinned `dhi.io/debian-base` container.
- **ARM64 reproducibility check.** The ARM64 jobs build the image twice in isolated containers and compare the OCI outputs. This check covers ARM64 only.

### Option 2C: Build Locally from Source with Docker Bake

On an Ubuntu 26.04 host with `docker` installed:

```bash
# Build production + dev OCI images locally
./scripts/build-local-images.sh images

# Or build a single target:
./scripts/build-local-images.sh production
./scripts/build-local-images.sh dev
./scripts/build-local-images.sh firmware-rock5b-rk3588
```

---

## Step 3: Flash to SD Card or Disk

**The flash erases the selected device on the runner.** Check its identity, capacity and mount points before starting. Keep recovery material off the target.

### x86_64 UEFI from rock1

[Flash #113](https://github.com/yubi-OS/yubiOS/actions/runs/52936738834/job/163892673454) used ARM64 rock1 to write the production AMD64 image from [build #428](https://github.com/yubi-OS/yubiOS/actions/runs/52929843413/job/163870107833) to removable media. The [README](../README.md#x86_64-uefi-from-rock1) explains the native ARM64 installer and the equivalent Docker step on x86_64.

1. Check [rock1 provisioning](CI_MAP.md#hardware-flash-lane-flash-group). The runner needs its external Podman store, the cached ARM64 installer and x86_64 binfmt support. The probe checks that both images report the same `bootc` version.
2. In [Direct-to-SD Flash & Boot Verification](../.github/workflows/ci_flash-device-e2e.yml), use the settings below. For a check without writing media, set `preflight_only=true`. A full flash repeats the checks before writing. The `:latest` tag moves. To pin the recorded AMD64 image, use the full reference shown below in both runs.
3. Confirm `channel production`, `key staging ci` and the x86_64 Setup Mode provisioning pass. The flasher verifies the x64 EFI binaries and UKI against the image certificate. It does not install a Rockchip loader at sector 64.
4. Move the media to the PC, insert the owner's U2F/HSM and select `EFI/BOOT/BOOTX64.EFI` in UEFI Setup Mode. Continue at [Step 4](#step-4-first-boot--5-step-u2fhsm-enrollment). The Rockchip commands below are for other targets.

| Workflow input | Flash #113 |
|---|---|
| `board` | `x86_64-uefi` |
| `amd64_on_rock1` | `true` |
| `preflight_only` | `false` |
| `sd_device` | `/dev/mmcblk1` on that runner only. Verify your removable target. |
| `image` | `docker.io/0mniteck/yubios:latest` |
| `SIGNKEY` | `production` |
| `sign_with_u2f_hsm` | `false` |
| `piv_touch_policy` | `auto` (resolved to `cached`) |
| `run_post_install_vm_boot` | `false` |

For a pinned replay, set the workflow's `image` field to the following value.
The `containers-storage:` prefix belongs only to the inner `bootc` command.

```text
docker.io/0mniteck/yubios@sha256:a81bf33279bc7f2346c356bb53458a84e523f95312a60902d25bf1b0cf5195ed
```

`SIGNKEY` controls signing policy. The image determines the OS channel.
Flash #113 staged CI-signed files with flash-time HSM signing disabled.
The owner re-signed the EFI images on the PC. The installed system tracks
`:latest` for upgrades. [Self-service release media](INSTALL.md)
use `owner-setup-mode` staging.

### ARM64 production from rock1

Use `board=rockpro64-rk3399` for [flash #114](https://github.com/yubi-OS/yubiOS/actions/runs/52949331503/job/163934752388) or `board=rock5b-rk3588` for [flash #115](https://github.com/yubi-OS/yubiOS/actions/runs/52964731119/job/164264109972). Both used `SIGNKEY=production`, `image=docker.io/0mniteck/yubios:latest` and `sign_with_u2f_hsm=false`. The runner staged CI-signed files. Have the owner token ready **on the board** for first boot. Self-service media use a different staging mode (`owner-setup-mode`).

The tag moves. To select the recorded OS build, use the [pinned production index](BETA.md#arm64-production-from-rock1) with the corresponding board firmware. Verify the removable device before writing. The examples below use the ROCK 5B and the device path on the test runner.

### Option 3A: One-Click Flash via GitHub Actions (`ci_flash-device-e2e.yml`)

The workflow defaults to `:dev`. Set `image` explicitly for production. This dispatch overwrites the selected card.

```bash
gh workflow run ci_flash-device-e2e.yml \
  -f SIGNKEY=production \
  -f board=rock5b-rk3588 \
  -f sd_device=/dev/mmcblk1 \
  -f image=docker.io/0mniteck/yubios:latest \
  -f sign_with_u2f_hsm=false
```

For optional flash-time signing, attach the token to the runner and set `sign_with_u2f_hsm=true`. With `SIGNKEY=production`, the runner requests touches during stages 2 and 4. Use `:dev` only on isolated test hardware because it enables automatic root login.

### Option 3B: Direct CLI flash on an ARM64 host (`scripts/flash-device-e2e.sh`)

Run `scripts/flash-device-e2e.sh` directly against your removable SD card block device (replace `/dev/mmcblk1` with your SD card device and `rock5b-rk3588` with `rock5b-rk3588`, `rockpro64-rk3399`, or `pinetab2-rk3566`):

```bash
sudo env \
  FLASH_SIGNKEY=production \
  FLASH_BOARD=rock5b-rk3588 \
  FLASH_SD_DEVICE=/dev/mmcblk1 \
  FLASH_OS_IMAGE=docker.io/0mniteck/yubios:latest \
  FLASH_SIGN_WITH_U2F_HSM=false \
  bash scripts/flash-device-e2e.sh
```

#### Rockchip SD card layout

```text
Sector 64      : u-boot-rockchip.bin (TPL/SPL + TF-A BL31 v2.15.0 + OP-TEE 4.11 fTPM/StMM + U-Boot UEFI BL33)
Sector 32768   : Start of the ESP on the GPT disk
  ├─ p1 (512M) : EFI System Partition (vfat, label EFI)
  │              ├─ /EFI/BOOT/BOOTAA64.EFI & /EFI/systemd/systemd-bootaa64.efi (signed by U2F/HSM 9a)
  │              ├─ /EFI/Linux/bootc/bootc_composefs-<digest>.efi (Type2 UKI with .splash + .cmdline, signed)
  │              ├─ /EFI/yubiOS/keys/{PK,KEK,db}.{auth,crt,cer,esl}
  │              └─ /loader/entries/bootc_fedora-45-1.conf
  ├─ p2 (16G)  : yubiOS-root (ext4 -O verity -J size=64 -m 1, mounted at /sysroot)
  │              ├─ /sysroot/composefs/images/<digest> (composefs EROFS + fs-verity objects)
  │              ├─ /sysroot/boot/loader -> loader.1 (libostree BLS symlink + ostree-1.conf)
  │              └─ /sysroot/ostree/repo & /sysroot/ostree/deploy/default/deploy/<csum>.0
  └─ p3 (rest) : Unallocated free space (claimed on first boot by Step 2/5 of yubiOS-enroll for LUKS2 + LVM)
```

---

## Step 4: First Boot & 5-Step U2F/HSM Enrollment

1. Boot with the owner's U2F/HSM inserted. On x86_64 use the PC console. The initramfs sets the root disk's read-ahead to zero before mounting `yubiOS-root`. This addresses the earlier fs-verity read failure without the diagnostic shell.
2. On Rockchip, connect HDMI or the serial console at `115200 8N1`. The enrollment wizard runs before GDM and supports both consoles.
3. **Complete the 5 Hardware Ceremonies:**
   - **Step 1/5 — Secure Boot Signing (`yubiOS-enroll-sb`):**
     The wizard writes `db`, `KEK` and finally `PK` to firmware, then re-signs the EFI loaders and UKIs with PIV slot `9a`. On a PC that still reads `SetupMode=1`, `SB_LOCKDOWN_PENDING` allows signing to continue only after owner key readback succeeds. If signing fails, retry on the same boot. Do not reboot with incomplete signing.
   - **Step 2/5 — Disk Encryption & 3-Way `/usr` OverlayFS (`yubiOS-enroll-luks`):**
     Creates partition `p3` across all remaining disk space, formats it as LUKS2 (`crypt`), initializes LVM VG `lvm` (`usr_a` `1%`, `usr_b` `1%`, `yubios-var` `12%` for the local OCI store and containers, `yubios-root` on the rest, `2%` free), prints your offline recovery key, enrolls your U2F/HSM FIDO2 `hmac-secret` token (enter FIDO2 PIN + touch U2F/HSM), and mounts `/var/home` and the three-layer `/usr` overlay. After enrollment, `/usr` defaults to read-only. Use `yubiOS-usr-txn` for managed changes.
   - **Step 3/5 — Encrypted User Home (`yubiOS-enroll-homed`):**
     Creates your LUKS2 + ext4 home directory (`/var/home/yubios.home`), opened with your U2F/HSM FIDO2 credential.
   - **Step 4/5 — OpenSSH Resident Key (`yubiOS-enroll-ssh`):**
     Generates a hardware-resident `ed25519-sk` SSH key on the U2F/HSM (touch U2F/HSM twice).
   - **Step 5/5 — PAM U2F (`yubiOS-enroll-pam`):**
     Enrolls your U2F/HSM for `sudo` and local login authentication (`/etc/yubico/u2f_keys`).
4. **Reboot:**
   Finish all five steps and wait for both `SB_RESIGN_OK` and `ENROLL_COMPLETE` before rebooting.
   ```bash
   systemctl reboot
   ```

---

## Step 5: Boot Desktop & Day-2 Upgrades

**On the PC**, unlock the disk and check the current boot before enrolling a backup key.

```sh
journalctl -b -u yubiOS-verify-sb-lockdown.service
```

Look for `SB_LOCKDOWN_OK context=boot setupmode=0 secureboot=1 pk=owner kek=owner db=owner`.
A pending result on the enrollment boot cannot establish enforcement. If the
current check fails or is missing, keep the PC out of service and [check the
firmware and owner keys](INSTALL.md#5-first-boot-and-enrollment).

**On Rockchip**, the firmware loads the owner variables from the ESP. On both platforms, continue with disk unlock and login as applicable.

1. **Enforcing UEFI Secure Boot & Boot Splash:**
   - On Rockchip, U-Boot UEFI checks `systemd-boot` and the Type2 UKI against the enrolled `db`. Check the Plymouth splash separately on production images. The `:dev` image disables Plymouth.
2. **FIDO2 LUKS2 Unlock:**
   - Enter your FIDO2 PIN and touch your U2F/HSM at the boot prompt to unlock `/dev/mapper/crypt`, activate `lvm-{usr_a,usr_b,yubios--root}`, and mount the 3-way `/usr` OverlayFS.
3. **GNOME Wayland Desktop & Antimony Browser:**
   - Log in as `yubios` at the GDM screen (unlocked via `pam_systemd_home.so` + U2F/HSM FIDO2) into the **GNOME Wayland desktop** featuring the **Aurora Ridge 4K** default wallpaper and the provenance-gated **Antimony Browser** (`/usr/bin/antimony`). On the Radxa ROCK 5B (`rk3588`) the `systemd-homed` / GDM login is instant after the FIDO2 touch (former login timeout `OMN-207` resolved; `fvf37` L1349–L1363 and L2017–L2032, asciicast: [https://asciinema.org/a/Dkrz2ygBlVlRFF8W](https://asciinema.org/a/Dkrz2ygBlVlRFF8W)).
4. **Check the deployment.** Run `bootc status` to inspect the booted image and update channel. Use the attended upgrade procedure in Step 6 to re-sign the staged UKI with the owner's key.

---

## Step 6: Backup Key, Upgrades and `/usr` Transactions

Enroll a second U2F/HSM while the primary still works:

```bash
sudo yubiOS-enroll-backup     # backup key across LUKS2, systemd-homed, SSH, pam_u2f and the Secure Boot db/KEK
sudo yubiOS-verify-backup     # inspect each field, including skipped or unavailable checks
```

Check backup-only login and UKI signing separately. `BACKUP_READY` reports recorded state.

Follow the [day-2 bootc upgrade procedure](USAGE.md#day-2-bootc-upgrades) for target selection, signing and verification. Start by checking the current deployment and update channel.

```sh
sudo yubiOS-upgrade status
sudo yubiOS-upgrade check
```

Use `sudo yubiOS-upgrade --apply` with the enrolled key ready for a slot `9a` PIN and touch ([ADR-034](ADR.md)). Before rebooting, confirm both UKIs are owner-signed, the staged entry has a boot counter and `ima_driver_sync=verified`. After reboot, run `sudo yubiOS-upgrade --verify` and check for `UPGRADE_BOOT_OK` with the expected digest. Use `sudo yubiOS-upgrade --rollback` only to [return to the previous image](USAGE.md#return-to-the-previous-image-if-needed).

`--apply` arms the staged boot entry with three tries ([ADR-039](ADR.md)). After failed trials the expected result is a return to the previous owner-signed deployment with `auto_fallback=yes`. Hardware proof on both boards is pending (OMN-212).

For [app installation](USAGE.md#install-apps), prefer user packages when possible. The [`/usr` overlay](USAGE.md#customize-usr) is read-only by default ([ADR-035](ADR.md)). A direct write to `/usr` normally fails with `EROFS`. To add a small package such as `tree`, check space first, then run `sudo yubiOS-usr-txn dnf install tree`. Local changes persist across image upgrades and rollbacks. Each boot records a manifest of the `/usr` upper layer. An untouched system reports `usr_upper=sha256:e3b0c44298fc1c14` (the hash of an empty manifest) in its `BETA_HW_PREFLIGHT` line.

**What CI verified.** In [lifecycle run #60](https://github.com/yubi-OS/yubiOS/actions/runs/52966294170), the [amd64](https://github.com/yubi-OS/yubiOS/actions/runs/52966294170/job/163991105304) and [arm64](https://github.com/yubi-OS/yubiOS/actions/runs/52966294170/job/163991104888) guests returned `EROFS` on direct writes, reinstalled a signed test RPM through `yubiOS-usr-txn dnf` and recovered the same changed manifest digest on a second boot. Executing `/usr/bin/true` after its composefs backing object was replaced returned `EIO`. [OMN-211](BETA.md#runtime-integrity-verification) still requires these checks on one physical board. FVF60 and FVF61 show the initial empty upper on both boots.

---

## Hardware Verification Status (2027-01-01)

**[OMN-209](https://linear.app/omni-agent/issue/OMN-209) is closed.** FVF59–61 cover all three primary targets on production [build #428](https://github.com/yubi-OS/yubiOS/actions/runs/52929843413) (`fe3a528f`). The operator confirmed tokenless console refusal, absence of `swu2f` and a green System Trust panel on all three, plus the visible Plymouth splash on ROCK 5B.

Both ARM64 boards completed all five steps and signed four EFI images. After power-off, each verified the owner PK, KEK and db with Secure Boot enabled and Setup Mode off, rejected all three replay attempts and passed boot health with its installed composefs digest.

| Board | Enrollment | Owner verification and health | Shutdown |
|---|---|---|---|
| RockPro64 | [FVF60](../refs/logs/fvf60-fe3a528f.new#L1019-L1021) | [Second boot](../refs/logs/fvf60-fe3a528f.new#L1653-L1656) | `/var` failed to unmount on [boot 1](../refs/logs/fvf60-fe3a528f.new#L1172) and [boot 2](../refs/logs/fvf60-fe3a528f.new#L1777). |
| ROCK 5B | [FVF61](../refs/logs/fvf61-fe3a528f.new#L910-L912) | [Second boot](../refs/logs/fvf61-fe3a528f.new#L1523-L1526) | `/var` failed to unmount on [boot 1](../refs/logs/fvf61-fe3a528f.new#L1045) and [boot 2](../refs/logs/fvf61-fe3a528f.new#L1647). |

- **x86_64 UEFI on production `:latest`.** [FVF59](../refs/logs/fvf59-fe3a528f.new) records a Surface Pro 3 running BIOS 3.11.2350. First boot completed all five steps and re-signed four EFI images. [The next boot](../refs/logs/fvf59-fe3a528f.new#L5477-L5478) verified owner PK, KEK and db, rejected all three replay attempts and reached GNOME after FIDO2 authentication. Both boots matched the composefs digest from [flash #113](https://github.com/yubi-OS/yubiOS/actions/runs/52936738834/job/163892673454). A conclusive CHIPSEC report and an attended x86_64 upgrade remain [P2 work under OMN-216](BETA.md#gate-status).
- **Earlier x86_64 development run.** [FVF58](../refs/logs/fvf58-04195c08.new) records the `:dev` enrollment and owner-key reboot after [flash #110](https://github.com/yubi-OS/yubiOS/actions/runs/52879138959/job/163703288968).

- **Earlier production `:latest` on both ARM64 boards (2026-12-16).** Radxa ROCK 5B (`rk3588`, `fvf50`, flash run `49525329171`) and Pine64 RockPro64 v2.1 (`rk3399`, `fvf51`, flash run `49491990588`) flashed `docker.io/0mniteck/yubios:latest` (`sha256:11815701f7fa...`, `FLASH_IMAGE_CHANNEL=production`) at `c3bb081e6fb5` and completed the 5/5 `channel=production` enrollment with `PK_NULL_PURGED`, `SB_LOCKDOWN_OK` and `SB_RESIGN_OK`. The second boot logged `SB_LOCKDOWN_OK context=boot`, unlocked LUKS2 with FIDO2, mounted `/usr` read-only with an empty upper layer and `audit=1`, and logged in the homed user (UID `60345`) to GNOME Wayland.
- Logs: [`refs/logs/fvf50-rk3588-latest-production-2026-12-16.log`](../refs/logs/fvf50-rk3588-latest-production-2026-12-16.log) and [`refs/logs/fvf51-rk3399-latest-production-2026-12-16.log`](../refs/logs/fvf51-rk3399-latest-production-2026-12-16.log). Evidence record and RPMB forensics: [`refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md`](../refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md).

### Earlier `:dev` proof (2026-12-13)

- Radxa ROCK 5B (`rk3588`, `fvf48`, flash run `49057945778`) and Pine64 RockPro64 v2.1 (`rk3399`, `fvf49`, flash run `49044455341`) both completed the full 5/5 attended `yubiOS-enroll` ceremony at `e4579e9f4c03` on the `:dev` image, including Step 5/5 PAM U2F on RockPro64 and boot-disk-scoped LUKS2 on `mmcblk1p3`.
- The GNOME **System Trust** panel shows green on both boards with `gnome-control-center` `v51.2.1-yubios.2` (`OMN-193` Done).
- Evidence record: [`refs/arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md`](../refs/arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md).
- The gates between this Technical Preview and `v0.9.0-beta.1` are defined in [`docs/BETA.md`](BETA.md).

---

## Deeper Documentation

- [**Operational Playbook (`PLAYBOOK.md`)**](PLAYBOOK.md) — Full stage-by-stage architecture, UART log breakdown (`fvf37`, `fvf23`, `fvf13`, & `fvf14`), and [live asciinema hardware demo](https://asciinema.org/a/Dkrz2ygBlVlRFF8W) (final RK3588 / Radxa ROCK 5B Technical Preview recording, `fvf37`; earlier Path 1 `PK_null.auth` capture: [https://asciinema.org/a/aOcdiuog37NJ9vyv](https://asciinema.org/a/aOcdiuog37NJ9vyv)).
- [**Install Guide (`docs/INSTALL.md`)**](INSTALL.md): self-service download, verification, flashing, enrollment, backup key and day-2 commands for `v0.9.0-beta.1`.
- [**Beta Promotion Contract (`docs/BETA.md`)**](BETA.md): exit criteria, hardware tiers, and the P0 to P3 roadmap for `v0.9.0-beta.1`.
- [**Architecture Decision Records (`docs/ADR.md`)**](ADR.md) — ADR-001 through ADR-034.
- [**Pinned Supply-Chain Digests (`PINNED.md`)**](../PINNED.md) — Every pinned base image, fork commit, action SHA, and release binary hash.
