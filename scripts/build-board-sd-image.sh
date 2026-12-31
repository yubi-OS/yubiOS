#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# scripts/build-board-sd-image.sh (OMN-213, ADR-036)
#
# Runner-free builder for flashable yubiOS media. It runs scripts/flash-device-e2e.sh
# unchanged in logic against a loop device backed by a sparse file instead of a
# physical SD card or USB stick, with FLASH_SB_KEY_STAGING=owner-setup-mode: the ESP
# carries no PK/KEK/db/PK_null variables, so the first boot stays in Setup Mode and
# enroll-sb.sh enrolls the owner's PIV slot 9a key.
#
# Output (in --out DIR):
#   yubios-<board>.img.zst          zstd-compressed raw disk image (write with dd)
#   yubios-<board>.MANIFEST.txt     OS digest, firmware digest, sector-64 sha256, layout, key staging
#   SHA256SUMS                      sha256 of every file above (one line per file, sorted)
#
# Usage:
#   sudo scripts/build-board-sd-image.sh --board rockpro64-rk3399 \
#     --image docker.io/0mniteck/yubios@sha256:<digest> --out dist/
#   boards: rock5b-rk3588 rockpro64-rk3399 pinetab2-rk3566 x86_64-uefi
#
# Requirements: Linux host of the target architecture (aarch64 for Rockchip boards,
# x86_64 for x86_64-uefi; FLASH_HOST_UNAME_OVERRIDE declares a qemu-user binfmt host),
# root or sudo, podman, losetup, sfdisk, parted, mkfs.vfat, mkfs.ext4, xxd, zstd,
# sbverify, openssl, python3. No secrets, no U2F/HSM, no self-hosted runner.
# Optional: FLASH_CONTAINERS_DIR=<abs dir> keeps podman storage on disk instead of /dev/shm.
set -euo pipefail

die() { printf '::error::[build-board-sd-image] %s\n' "$*" >&2; exit 1; }
log() { printf '=== [build-board-sd-image] %s ===\n' "$*"; }

BOARD="" IMAGE="" OUT="dist" SIZE_MIB="${YUBIOS_IMAGE_SIZE_MIB:-16928}"
while [ $# -gt 0 ]; do
  case "$1" in
    --board) BOARD="${2:-}"; shift 2 ;;
    --image) IMAGE="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    --size-mib) SIZE_MIB="${2:-}"; shift 2 ;;
    -h|--help) sed -n '2,24p' "$0"; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done
[ -n "$BOARD" ] || die "--board is required"
[ -n "$IMAGE" ] || die "--image is required"
case "$IMAGE" in
  *@sha256:*) ;;
  *) die "--image must be digest-pinned (name@sha256:<64 hex>), got '$IMAGE'" ;;
esac
printf '%s\n' "${IMAGE##*@sha256:}" | grep -Eqx '[0-9a-f]{64}' \
  || die "--image digest must be 64 lowercase hex characters, got '${IMAGE##*@sha256:}'"
case "$SIZE_MIB" in ''|*[!0-9]*) die "--size-mib must be an integer" ;; esac
# flash-device-e2e.sh layout: first-lba 32768 (16 MiB) + 512 MiB ESP + 16 GiB root + GPT backup.
# The default (16928 MiB) adds 15 MiB of slack past the 16913 MiB floor.
[ "$SIZE_MIB" -ge 16913 ] || die "--size-mib must be >= 16913 (16 + 512 + 16384 MiB plus the backup GPT)"

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/.." && pwd)"
FLASH="$HERE/flash-device-e2e.sh"
[ -f "$FLASH" ] || die "missing $FLASH"
[ -f "$REPO_ROOT/scripts/extract_uki_cmdline.py" ] || die "missing scripts/extract_uki_cmdline.py (run from a yubiOS checkout)"

board_cfg="$(bash "$FLASH" --print-board-config "$BOARD")" || die "unsupported board '$BOARD'"
TARGET_UNAME_M="$(printf '%s\n' "$board_cfg" | sed -n 's/^TARGET_UNAME_M=//p')"
TARGET_OCI_ARCH="$(printf '%s\n' "$board_cfg" | sed -n 's/^TARGET_OCI_ARCH=//p')"
NEEDS_ROCKCHIP_SPL="$(printf '%s\n' "$board_cfg" | sed -n 's/^NEEDS_ROCKCHIP_SPL=//p')"
HOST_UNAME_M="${FLASH_HOST_UNAME_OVERRIDE:-$(uname -m)}"
[ "$HOST_UNAME_M" = "$TARGET_UNAME_M" ] \
  || die "board $BOARD needs a $TARGET_UNAME_M host (this host is $HOST_UNAME_M; set FLASH_HOST_UNAME_OVERRIDE only with qemu-user binfmt registered)"

SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"

mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
RAW="$OUT/yubios-${BOARD}.img"
LOGF="$OUT/yubios-${BOARD}.build.log"
LOOP=""
ESP_MNT=""
cleanup() {
  set +e
  if [ -n "$ESP_MNT" ]; then
    $SUDO umount "$ESP_MNT" 2>/dev/null
    rmdir "$ESP_MNT" 2>/dev/null
  fi
  [ -z "$LOOP" ] || $SUDO losetup --detach "$LOOP" 2>/dev/null
}
trap cleanup EXIT

log "Creating ${SIZE_MIB} MiB sparse image $RAW"
rm -f "$RAW" "$RAW.zst"
truncate -s "${SIZE_MIB}M" "$RAW"
LOOP="$($SUDO losetup --find --show --partscan "$RAW")"
case "$LOOP" in /dev/loop[0-9]*) ;; *) die "losetup returned an unexpected device '$LOOP'" ;; esac
log "Attached $RAW at $LOOP"

(
  cd "$REPO_ROOT"
  FLASH_BOARD="$BOARD" FLASH_SD_DEVICE="$LOOP" FLASH_OS_IMAGE="$IMAGE" \
  FLASH_SIGNKEY=test FLASH_SIGN_WITH_U2F_HSM=false FLASH_SB_KEY_STAGING=owner-setup-mode \
  FLASH_HOST_UNAME_OVERRIDE="$HOST_UNAME_M" \
    bash "$FLASH"
) 2>&1 | tee "$LOGF"

os_line="$(grep -E '^Resolved OS image: ' "$LOGF" | tail -n1 || true)"
fw_line="$(grep -E '^Resolved firmware for ' "$LOGF" | tail -n1 || true)"
channel_line="$(grep -oE '\[yubiOS\] FLASH_IMAGE_CHANNEL=[a-z]+ tag=[^ ]+' "$LOGF" | tail -n1 || true)"
[ -n "$os_line" ] || die "flash log has no 'Resolved OS image' line"
grep -q 'owner-setup-mode: staging no Secure Boot variables' "$LOGF" \
  || die "flash log does not confirm owner-setup-mode key staging"
want="" got=""
if [ "$NEEDS_ROCKCHIP_SPL" = "1" ]; then
  [ -n "$fw_line" ] || die "flash log has no 'Resolved firmware' line for $BOARD"
  sector_line="$(grep -oE 'sector-64 firmware sha256: want=[0-9a-f]{64} got=[0-9a-f]{64}' "$LOGF" | tail -n1 || true)"
  [ -n "$sector_line" ] || die "flash log has no sector-64 readback line"
  want="$(printf '%s\n' "$sector_line" | sed -E 's/.*want=([0-9a-f]{64}).*/\1/')"
  got="$(printf '%s\n' "$sector_line" | sed -E 's/.*got=([0-9a-f]{64}).*/\1/')"
  [ "$want" = "$got" ] || die "sector-64 readback mismatch in flash log (want=$want got=$got)"
fi

# Independent check of the finished ESP: KEY_STAGING marker present, no variable payloads.
$SUDO partprobe "$LOOP" 2>/dev/null || $SUDO partx --update "$LOOP" 2>/dev/null || true
ESP_DEV="${LOOP}p1"
[ -b "$ESP_DEV" ] || die "ESP partition $ESP_DEV not visible after flash"
ESP_MNT="$(mktemp -d)"
$SUDO mount -o ro "$ESP_DEV" "$ESP_MNT"
[ "$($SUDO cat "$ESP_MNT/EFI/yubiOS/KEY_STAGING" 2>/dev/null || true)" = "owner-setup-mode" ] \
  || die "ESP has no EFI/yubiOS/KEY_STAGING=owner-setup-mode marker"
if $SUDO find "$ESP_MNT/EFI" -type f \( -name '*.auth' -o -name '*.esl' -o -name '*.key' \) | grep -q .; then
  die "ESP still carries Secure Boot variable payloads or private keys"
fi
if $SUDO test -d "$ESP_MNT/loader/keys" && $SUDO find "$ESP_MNT/loader/keys" -mindepth 1 | grep -q .; then
  die "ESP loader/keys/ carries systemd-boot auto-enroll content"
fi
efi_count="$($SUDO find "$ESP_MNT/EFI" -type f -iname '*.efi' | wc -l)"
[ "$efi_count" -gt 0 ] || die "ESP carries no EFI binaries"
$SUDO umount "$ESP_MNT"; rmdir "$ESP_MNT"; ESP_MNT=""

$SUDO losetup --detach "$LOOP"; LOOP=""
if [ -n "${SUDO_UID:-}" ]; then
  chown "${SUDO_UID}:${SUDO_GID:-$SUDO_UID}" "$RAW" "$LOGF" 2>/dev/null || true
fi

log "Compressing $RAW (zstd -19 --long=27)"
zstd -T0 -19 --long=27 --rm -q -o "$RAW.zst" "$RAW"
{
  echo "board=$BOARD"
  echo "target_arch=$TARGET_OCI_ARCH"
  echo "os_image_requested=$IMAGE"
  echo "$os_line"
  [ -z "$channel_line" ] || echo "$channel_line"
  [ -z "$fw_line" ] || echo "$fw_line"
  [ -z "$want" ] || echo "u-boot-rockchip.bin sector-64 sha256=$want (readback $got)"
  echo "layout=$(bash "$FLASH" --print-sfdisk-layout "$BOARD" | tr '\n' ';')"
  echo "image_size_mib=$SIZE_MIB"
  echo "decompressed_size_bytes=$((SIZE_MIB * 1024 * 1024))"
  echo "secure_boot_key_staging=owner-setup-mode (no PK/KEK/db/PK_null on the ESP; the owner enrolls PIV slot 9a at first boot)"
  echo "esp_loaders=CI-signed and sbverify-checked against the image db.crt; enroll-sb.sh re-signs them with the owner key"
  echo "esp_efi_binaries=$efi_count"
} > "$OUT/yubios-${BOARD}.MANIFEST.txt"

(
  cd "$OUT"
  touch SHA256SUMS
  grep -v -E "  yubios-${BOARD}\.(img\.zst|MANIFEST\.txt)$" SHA256SUMS > SHA256SUMS.tmp || true
  sha256sum "yubios-${BOARD}.img.zst" "yubios-${BOARD}.MANIFEST.txt" >> SHA256SUMS.tmp
  sort -k2 SHA256SUMS.tmp > SHA256SUMS
  rm -f SHA256SUMS.tmp
  sha256sum --check --strict SHA256SUMS
)
log "Done: $RAW.zst ($(du -h "$RAW.zst" | cut -f1))"
