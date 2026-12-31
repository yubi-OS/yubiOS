# Installing yubiOS v0.9.0-beta.1

Last reviewed: 2026-12-30 (x86_64 first boot and owner verification)
Covers: OMN-213 (self-service media), OMN-221 (Beta quick start), OMN-210 (backup key), OMN-212 (day-2 upgrades)

This guide takes an operator from a downloaded release to an owner-enrolled yubiOS device. It needs no self-hosted runner, no repository secret and no CI key. The media carry no Secure Boot keys, so the first boot enrolls your own U2F/HSM as the platform owner (`owner-setup-mode`, [ADR-036](ADR.md)).

**Flashing an x86_64 image on ARM64 rock1?** Follow the [Technical Preview procedure](TECHNICAL_PREVIEW.md#x86_64-uefi-from-rock1) instead of sections 2 and 3, then return to [first boot](#5-first-boot-and-enrollment). The operator confirmed first boot and a Secure Boot reboot with owner-held keys after [flash #110](https://github.com/yubi-OS/yubiOS/actions/runs/52879138959/job/163703288968). That development flash used CI staging. The signed USB release path below still needs [independent installation evidence](BETA.md#gate-status).

## 1. What you need

- A supported board or PC from the hardware matrix in section 9.
- An SD card (ARM64) or USB stick (x86_64) large enough for the decompressed image. Check the manifest’s `decompressed_size_bytes` against the device capacity. The default build is 16,928 MiB, so use a 32 GB or larger device for that image.
- A primary U2F/HSM with PIV and FIDO2 (YubiKey 5 class), and a second one if you want a backup key (section 6).
- For ARM64 boards, a 3.3 V USB UART adapter. ROCK 5B and RockPro64 print U-Boot and the enrollment wizard on UART2 (`ttyS2`) at 115200 8N1.
- A Linux, macOS or Windows host with `zstd`, `sha256sum` and `cosign` v3.1.4 (PINNED.md lists its SHA-512).

## 2. Download and verify

For signed release media, download the files for your target. The release layout uses `yubios-<board>.img.zst`, `yubios-<board>.MANIFEST.txt`, a Sigstore bundle `yubios-<board>.img.zst.sigstore.json`, plus `SHA256SUMS` and `SHA256SUMS.sigstore.json`. The commands below use the x86_64 USB image. For ARM64, substitute the board name from [the hardware table](#9-supported-hardware-for-beta1). Run the commands in one shell. Join split files only when the download includes parts.

```sh
board=x86_64-uefi
image="yubios-${board}.img.zst"
if [ -f "$image.part00" ]; then
  cat "$image".part[0-9][0-9] > "$image"
fi
```

Check the checksums, then check that GitHub Actions in `yubi-OS/yubiOS` signed both the checksum file and the image. The signatures are keyless (GitHub OIDC and Fulcio), so you pin the workflow identity instead of a key file:

```sh
(
  set -eu
  sha256sum --check --ignore-missing SHA256SUMS
  for f in SHA256SUMS "${image:?Select the image first}"; do
    cosign verify-blob --bundle "$f.sigstore.json" \
      --certificate-identity-regexp '^https://github\.com/yubi-OS/yubiOS/\.github/workflows/ci_mkosi-installer\.yml@refs/(heads|tags)/.+$' \
      --certificate-oidc-issuer https://token.actions.githubusercontent.com \
      "$f"
  done
)
```

Stop if either command fails. `cosign/yubios-omni157.key` sits in the repository with an empty password, so a signature made with that key proves nothing about who made it ([THREAT_MODEL.md](THREAT_MODEL.md)). Only the keyless identity check above counts.

`yubios-<board>.MANIFEST.txt` names the OS image digest, the firmware digest, the sector-64 loader sha256 for Rockchip boards, the partition layout and `secure_boot_key_staging=owner-setup-mode`.

## 3. Write the media

On Linux, run `lsblk -o NAME,SIZE,TRAN,RM,MODEL,MOUNTPOINTS`. Set `device` to the verified whole-disk path for the unmounted removable media. The write erases that disk.

```bash
(
  set -euo pipefail
  : "${image:?Select and verify the image first}" "${device:?Set device to the verified removable disk}"
  zstd -dc "$image" | sudo dd of="$device" bs=4M conv=fsync status=progress
)
```

On macOS use `/dev/rdiskN` after `diskutil unmountDisk`. On Windows, a raw writer that accepts `.zst` input works; otherwise decompress with `zstd -d` first.

## 4. Prepare the board

- **Radxa ROCK 5B (`rk3588`):** clear or disable the SPI flash boot entry so the SD card's sector-64 U-Boot runs. Release media exist only when a release was built with `publish_rk3588_tpl=true`, because the loader embeds the Rockchip DDR/TPL blob ([ADR-036](ADR.md)).
- **Pine64 RockPro64 v2.1 (`rk3399`):** the SD card boots ahead of the eMMC only when the eMMC is empty or its boot switch is off.
- **x86_64 UEFI PC:** back up existing firmware keys and recovery material first. Follow the vendor instructions to enter UEFI Setup Mode (`SetupMode=1`) and select the USB stick’s `EFI/BOOT/BOOTX64.EFI`. Changing Secure Boot keys can affect other installed systems.

## 5. First boot and enrollment

The first boot runs the 5-step `yubiOS-enroll` wizard on the HDMI console and on the UART before any login prompt or GDM appears. Keep the primary U2F/HSM inserted.

1. **Secure Boot.** The firmware is in Setup Mode (`SetupMode=1`). `enroll-sb.sh` mints `PK`, `KEK` and `db` from PIV slot `9a`, writes `db`, `KEK`, then `PK`, and re-signs every loader and UKI on the ESP with your key. Touch the key when asked.
2. **LUKS2.** The data volume is created and bound to the U2F/HSM with FIDO2. Write down the recovery key the wizard prints and store it offline.
3. **systemd-homed.** Your home directory is created as a LUKS2 home bound to the same key.
4. **SSH.** A resident `ed25519-sk` key is created on the U2F/HSM.
5. **PAM.** `pam_u2f` is enrolled for login, `sudo` and GDM.

**On x86_64**, the initramfs sets the backing disk's read-ahead to zero before mounting `yubiOS-root`. This works around the reported first-boot fs-verity read failure. No diagnostic shell or fixed device name is needed. To confirm the setting on that boot, check `journalctl -b -g 'read_ahead_kb=0 before /sysroot'`.

Some PCs still report `SetupMode=1` after accepting the owner Platform Key. If the PC started in Setup Mode with Secure Boot off and all three firmware variables match the new owner keys, the wizard can report `SB_LOCKDOWN_PENDING`. Continue signing and finish steps 2–5. If signing fails, retry during the same boot. The wizard will recheck the keys and resume signing without writing them again. Wait for both `SB_RESIGN_OK` and `ENROLL_COMPLETE` before rebooting.

**After reboot**, unlock the disk with FIDO2 and check the current boot before enrolling a backup key.

```sh
journalctl -b -u yubiOS-verify-sb-lockdown.service
```

Require `SB_LOCKDOWN_OK context=boot setupmode=0 secureboot=1 pk=owner kek=owner db=owner`. If the result is absent or reports a failure, keep the device out of service and check the firmware's Secure Boot setting and enrolled keys. A stored Platform Key alone does not establish that the firmware enforced Secure Boot.

On ARM64 boards, U-Boot reloads the Secure Boot variables from the ESP at every cold boot, because the variable store is volatile in Beta. Keep the SD card physically secure ([BETA.md](BETA.md), Known Limitations).

## 6. Enroll a backup U2F/HSM

Enroll a second key while the primary still works:

```sh
sudo yubiOS-enroll-backup
sudo yubiOS-verify-backup
```

Use a backup key compatible with homed (firmware 5.4.3 or newer for the standard flow). Check the individual LUKS2, homed, SSH, PAM and Secure Boot db results. Check KEK when enrolled ([ADR-002](ADR.md)). `BACKUP_READY` reports recorded state. Inspect skipped or unavailable fields. With the primary safely set aside, verify actual backup-only access and UKI signing before relying on recovery. Replacing PK requires Setup Mode re-enrollment.

## 7. Day-2 upgrades and /usr changes

Follow the [day-2 bootc upgrade procedure](USAGE.md#day-2-bootc-upgrades) for target selection, signing and verification. Start by checking the current deployment and update channel.

```sh
sudo yubiOS-upgrade status
sudo yubiOS-upgrade check
```

Use `sudo yubiOS-upgrade --apply` with the enrolled key ready for a slot `9a` PIN and touch ([ADR-034](ADR.md)). Before rebooting, confirm both UKIs are owner-signed, the staged entry has a boot counter and `ima_driver_sync=verified`. After reboot, run `sudo yubiOS-upgrade --verify` and check for `UPGRADE_BOOT_OK` with the expected digest. Use `sudo yubiOS-upgrade --rollback` only to [return to the previous image](USAGE.md#return-to-the-previous-image-if-needed).

The staged entry has three boot attempts by default ([ADR-039](ADR.md)).

- `yubiOS-boot-health.service` marks the new deployment good once the root filesystem, `systemd-homed`, the encrypted `/usr` overlay and GDM are up.
- If a deployment panics (`panic=10`), hangs (hardware watchdog, `RuntimeWatchdogSec=30s`) or fails that check, the design calls for a reboot and fallback to the previous deployment after three tries. Physical verification is pending on both ARM64 boards (OMN-212).
- `sudo yubiOS-upgrade status` shows `bootcount=` for the booted entry; `--verify` reports `UPGRADE_BOOT_ROLLED_BACK ... auto_fallback=yes` after an automatic fallback.
- A plain `sudo bootc upgrade` leaves the staged UKI CI-signed. At shutdown `yubiOS-bootcount-finalize.service` keeps the owner-signed deployment as the default until you run `sudo yubiOS-upgrade resign`.

For [app installation](USAGE.md#install-apps), prefer user packages when possible. The [`/usr` overlay](USAGE.md#customize-usr) is read-only by default ([ADR-035](ADR.md)). A direct write to `/usr` normally fails with `EROFS`. To add a small package such as `tree`, check space first, then run `sudo yubiOS-usr-txn dnf install tree`. Local changes persist across image upgrades and rollbacks. Every boot records a manifest of the `/usr` upper layer, and attestation reports its digest.

## 8. Build the media yourself

No release download is required. On a Linux host of the target architecture (aarch64 for Rockchip boards, x86_64 for `x86_64-uefi`), from a checkout of `yubi-OS/yubiOS`:

```sh
digest=$(skopeo inspect --raw docker://docker.io/0mniteck/yubios:latest | sha256sum | cut -d' ' -f1)
sudo FLASH_CONTAINERS_DIR=/var/tmp/yubios-containers \
  scripts/build-board-sd-image.sh --board rockpro64-rk3399 \
  --image "docker.io/0mniteck/yubios@sha256:${digest}" --out dist
```

[`scripts/build-board-sd-image.sh`](../scripts/build-board-sd-image.sh) writes the same three files the release carries, minus the signatures. It runs `flash-device-e2e.sh` against a loop device with `FLASH_SB_KEY_STAGING=owner-setup-mode`, refuses any image that is not digest-pinned, and checks the finished ESP for leftover `*.auth`, `*.esl` and `*.key` files. An x86_64 host builds Rockchip media only with qemu-user binfmt registered and `FLASH_HOST_UNAME_OVERRIDE=aarch64`.

## 9. Supported hardware for Beta.1

[BETA.md](BETA.md) holds the authoritative hardware tiers. In short:

| Target | Tier | Media | Beta notes |
|---|---|---|---|
| Radxa ROCK 5B (`rk3588`) | Primary | `yubios-rock5b-rk3588.img.zst` when `publish_rk3588_tpl=true` | Normal builds preserve existing HUKs and leave blank OTP HUK words untouched (ADR-038); eMMC module fitted, RPMB proof waits on a reseat (`-110` on `fe2e0000`); anti-rollback counter in RK3588 OTP |
| Pine64 RockPro64 v2.1 (`rk3399`) | Primary | `yubios-rockpro64-rk3399.img.zst` | Zero HUK: no RPMB key programming, Secure Boot variables come from the ESP |
| x86_64 UEFI in Setup Mode | Primary | `yubios-x86_64-uefi.img.zst` (USB disk image) | Vendor firmware holds the Secure Boot variables; no hybrid ISO in Beta |
| Pine64 PineTab2 (`rk3566`) | Experimental | build it yourself (section 8) | Onboard eMMC. First secure-storage use can irreversibly provision a blank OTP HUK; blob-free TPL bring-up continues (OMN-167) |

## 10. Known limitations and recovery

- The Secure Boot variable store is volatile on ARM64 boards; the ESP is the persistence anchor (OMN-46).
- IMA measures without appraising executables, and SELinux is off (OMN-211, [ADR-035](ADR.md)).
- The bundled Antimony browser is 156.0.8078.47 while Chrome stable is 159.0.8154.58 (OMN-220).
- To start over, write the medium again (section 3). A reflash erases the LUKS2 volume; the recovery key from step 2 opens an existing volume when the U2F/HSM is lost. On x86_64, clear the firmware Secure Boot keys again before reinstalling.

See [ONBOARDING.md](ONBOARDING.md) for the full wizard walkthrough and [THREAT_MODEL.md](THREAT_MODEL.md) for the Beta trust boundaries.
