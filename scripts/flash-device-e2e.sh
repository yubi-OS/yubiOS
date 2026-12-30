#!/usr/bin/env bash
# scripts/flash-device-e2e.sh
#
# Clean direct-to-SD/USB provisioning pipeline for yubiOS on the rock1 self-hosted
# ARM64 runner or x86_64 runner with removable block device (/dev/mmcblk1 or USB)
# and physical U2F/HSM PIV slot 9a signing.
#
# All OS/initramfs/systemd/enrollment configurations live inside the built OCI
# image (Containerfile / Containerfile.dev / usr/). This script never mutates
# the installed composefs rootfs, /etc, or UKI contents — it only:
#   1. Resolves & validates the target board architecture and UAPI DPS GPT root GUID
#   2. Pulls $OS_IMAGE with --arch $TARGET_OCI_ARCH and validates .Architecture BEFORE touching $SD_DEVICE
#   3. Wipes & partitions $SD_DEVICE (GPT @ sector 32768: p1 ESP, p2 yubiOS-root with arch-matched DPS GUID)
#   4. Runs `bootc install to-filesystem --composefs-backend` from $OS_IMAGE
#   5. Verifies the installed ESP contains the target-architecture EFI loader & UKI (PE Machine 0x8664 vs 0xaa64)
#   6. Signs the installed EFI loaders & UKI on the ESP with U2F/HSM PIV slot 9a
#   7. Writes board `u-boot-rockchip.bin` at sector 64 of $SD_DEVICE (Rockchip ARM64 boards only)
#
# Environment knobs added for self-service media (OMN-213, ADR-036):
#   FLASH_SB_KEY_STAGING=ci|owner-setup-mode
#       ci (default): copy the image's CI-staged PK/KEK/db/PK_null .auth files to the ESP
#       (current rock1 behaviour). owner-setup-mode: stage no Secure Boot variables at all,
#       so first boot stays in SetupMode=1 and enroll-sb.sh mints PK/KEK/db from the
#       owner's PIV slot 9a. scripts/build-board-sd-image.sh always uses owner-setup-mode.
#   FLASH_CONTAINERS_DIR=<dir>   disk-backed podman storage bound onto /var/lib/containers
#       (hosted runners and laptops without /mnt/extended; avoids the 12 GiB /dev/shm image).
#   FLASH_WORK_BASE=<dir>        work/tmp directory base used with FLASH_CONTAINERS_DIR.
#   FLASH_HOST_UNAME_OVERRIDE=<uname -m>  declare the host arch (qemu-user binfmt builds).
#   FLASH_AMD64_ON_ROCK1=1  native ARM64 bootc installs the AMD64 image on rock1;
#       both child digests must come from the same verified multi-arch index.
#   FLASH_EXPECT_CHANNEL=any|production|dev  refuse an image from the other channel.
#   FLASH_TARGET_IMGREF=<ref>    image reference the installed system tracks (bootc
#       spec.image). Default: the floating channel tag (<repo>:latest for production,
#       <repo>:dev for dev), even when FLASH_OS_IMAGE is a digest: the pull and the
#       install use the verified digest, the board then follows the tag with
#       `bootc upgrade`. FLASH_DIGEST_LOCK=1 keeps the digest as spec.image instead.
# CI-signed loaders are verified with db.crt read from the image (CI_DB_CRT), never with
# the CI private key; any *.key file found in the image's secureboot directory is skipped.

set -euo pipefail

log()  { printf '\n=== [flash-e2e %s] %s ===\n' "$(date -u +%H:%M:%S)" "$*"; }
warn() { printf '::warning::[flash-e2e] %s\n' "$*"; }
die()  { printf '::error::[flash-e2e] %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------------------
# Target Board Architecture & UAPI Group Discoverable Partitions Spec (DPS)
# ---------------------------------------------------------------------------
# Per UAPI Group Discoverable Partitions Specification:
#   - EFI System Partition (ESP): c12a7328-f81f-11d2-ba4b-00a0c93ec93b
#   - Root Partition (x86-64):    4f68bce3-e8cd-4db1-96e7-fbcaf984b709 (SD_GPT_ROOT_X86_64)
#   - Root Partition (ARM64):     b921b045-1df0-41c3-af44-4c6f280d3fae (SD_GPT_ROOT_ARM64)
resolve_board_target_spec() {
  local board_name="$1"
  case "$board_name" in
    x86_64-uefi|amd64-uefi)
      TARGET_OCI_ARCH="amd64"
      TARGET_UNAME_M="x86_64"
      DPS_ROOT_PART_UUID="4f68bce3-e8cd-4db1-96e7-fbcaf984b709"
      EXPECTED_EFI_BOOT_LOADER="EFI/BOOT/BOOTX64.EFI"
      EXPECTED_SDBOOT_LOADER="EFI/systemd/systemd-bootx64.efi"
      EXPECTED_PE_MACHINE_HEX="0x8664"
      NEEDS_ROCKCHIP_SPL="0"
      ;;
    rock5b-rk3588|rockpro64-rk3399|pinetab2-rk3566)
      TARGET_OCI_ARCH="arm64"
      TARGET_UNAME_M="aarch64"
      DPS_ROOT_PART_UUID="b921b045-1df0-41c3-af44-4c6f280d3fae"
      EXPECTED_EFI_BOOT_LOADER="EFI/BOOT/BOOTAA64.EFI"
      EXPECTED_SDBOOT_LOADER="EFI/systemd/systemd-bootaa64.efi"
      EXPECTED_PE_MACHINE_HEX="0xaa64"
      NEEDS_ROCKCHIP_SPL="1"
      ;;
    *)
      die "Unsupported FLASH_BOARD '$board_name' (expected rock5b-rk3588, rockpro64-rk3399, pinetab2-rk3566, or x86_64-uefi)"
      ;;
  esac
}

# p2 (yubiOS-root, /sysroot) size. 16 GiB leaves room for two composefs deployments
# plus the persistent journal; enroll-luks.sh appends p3 (yubiOS-luks) after it.
FLASH_ROOT_SIZE="${FLASH_ROOT_SIZE:-16G}"

render_sfdisk_layout() {
  local board_name="$1"
  resolve_board_target_spec "$board_name"
  case "$FLASH_ROOT_SIZE" in
    ''|*[!0-9KMGT]*|[KMGT]*|*[KMGT]?*) die "FLASH_ROOT_SIZE must be an sfdisk size such as 16G or 16384M (got '$FLASH_ROOT_SIZE')" ;;
  esac
  cat <<EOF
label: gpt
first-lba: 32768
start=32768, size=512M, type=c12a7328-f81f-11d2-ba4b-00a0c93ec93b, name="ESP"
size=${FLASH_ROOT_SIZE}, type=${DPS_ROOT_PART_UUID}, name="yubiOS-root"
EOF
}

verify_esp_loader_arch() {
  local esp_dir="$1"
  local board_name="$2"
  local uki_path="${3:-}"
  resolve_board_target_spec "$board_name"

  local boot_loader="${esp_dir}/${EXPECTED_EFI_BOOT_LOADER}"
  local sdboot_loader="${esp_dir}/${EXPECTED_SDBOOT_LOADER}"
  [ -f "$boot_loader" ] || die "ESP missing required ${TARGET_UNAME_M} fallback loader: ${boot_loader}"
  [ -f "$sdboot_loader" ] || die "ESP missing required ${TARGET_UNAME_M} systemd-boot loader: ${sdboot_loader}"

  python3 - "$EXPECTED_PE_MACHINE_HEX" "$boot_loader" "$sdboot_loader" ${uki_path:+"$uki_path"} <<'PY'
import struct
import sys
from pathlib import Path

want_machine = int(sys.argv[1], 16)
for p_str in sys.argv[2:]:
    p = Path(p_str)
    if not p.is_file():
        print(f"FAIL: missing EFI binary {p}", file=sys.stderr)
        sys.exit(1)
    raw = p.read_bytes()
    if len(raw) < 128 or raw[:2] != b"MZ":
        print(f"FAIL: {p} is not a valid MZ/PE binary", file=sys.stderr)
        sys.exit(1)
    pe_off = struct.unpack_from("<I", raw, 60)[0]
    if pe_off + 6 > len(raw) or raw[pe_off : pe_off + 4] != b"PE\x00\x00":
        print(f"FAIL: {p} missing PE\\0\\0 signature at offset {pe_off}", file=sys.stderr)
        sys.exit(1)
    (got_machine,) = struct.unpack_from("<H", raw, pe_off + 4)
    if got_machine != want_machine:
        print(
            f"FAIL: PE COFF Machine mismatch in {p.name}: got 0x{got_machine:04x}, expected 0x{want_machine:04x}",
            file=sys.stderr,
        )
        sys.exit(1)
    print(f"Verified PE32+ architecture for {p.name}: Machine=0x{got_machine:04x}")
PY
}

# ---------------------------------------------------------------------------
# eMMC guard + stale-tail wipe helpers (fvf47: the RockPro64 eMMC is mmcblk2,
# so a name-only mmcblk0 guard is not enough). FLASH_SYSFS_ROOT / FLASH_DEV_ROOT
# only exist for the hermetic unit tests (tests/unit/test-flash-device-guard.bats).
# ---------------------------------------------------------------------------
# Parent disk name of a /dev/<name> (mmcblk2p1 -> mmcblk2, sdb1 -> sdb, nvme0n1p2 -> nvme0n1).
flash_parent_disk_name() {
  local base
  base="$(basename "$1")"
  case "$base" in
    mmcblk*p[0-9]*|nvme*n*p[0-9]*) printf '%s\n' "${base%p*}" ;;
    sd*[0-9]|vd*[0-9]) printf '%s\n' "${base%%[0-9]*}" ;;
    *) printf '%s\n' "$base" ;;
  esac
}

# Returns 0 when $1 is (or is a partition of) a non-removable eMMC: the MMC core
# reports device/type MMC for eMMC (SD for cards) and only eMMC exposes boot0/boot1.
flash_is_emmc() {
  local disk sysfs="${FLASH_SYSFS_ROOT:-}" devroot="${FLASH_DEV_ROOT:-}" type
  disk="$(flash_parent_disk_name "$1")"
  type="$(cat "${sysfs}/sys/block/${disk}/device/type" 2>/dev/null || true)"
  [ "$type" = "MMC" ] && return 0
  [ -e "${devroot}/dev/${disk}boot0" ] && return 0
  [ -e "${sysfs}/sys/block/${disk}boot0" ] && return 0
  return 1
}

guard_not_emmc() {
  if flash_is_emmc "$1"; then
    die "REFUSING: $1 is an onboard eMMC ($(flash_parent_disk_name "$1")), not a removable SD/USB target"
  fi
}

# MiB offset (bs=1M seek) of the first MiB boundary after p2, printed only when
# the card is large enough to hold a stale p3 there (p2_end + 32768 sectors).
tail_wipe_seek_mib() {
  local p2_start="$1" p2_size="$2" disk_sectors="$3" p2_end
  p2_end=$((p2_start + p2_size))
  if [ "$disk_sectors" -gt $((p2_end + 32768)) ]; then
    printf '%s\n' $(( (p2_end + 2047) / 2048 ))
  fi
}

# Zero 16 MiB right after p2 so a LUKS2 header left by an earlier enrollment's p3
# (enroll-luks.sh appends p3 at the same offset every time) never survives a reflash.
wipe_stale_tail() {
  local dev="$1" p2="$2" sys_p2 start size disk_sectors seek
  sys_p2="/sys/class/block/$(basename "$p2")"
  start="$(cat "$sys_p2/start" 2>/dev/null || true)"
  size="$(cat "$sys_p2/size" 2>/dev/null || true)"
  disk_sectors="$(cat "/sys/class/block/$(basename "$dev")/size" 2>/dev/null || true)"
  if [ -z "$start" ] || [ -z "$size" ] || [ -z "$disk_sectors" ]; then
    warn "cannot read p2 geometry for $p2; stale p3 header wipe skipped"
    return 0
  fi
  seek="$(tail_wipe_seek_mib "$start" "$size" "$disk_sectors")"
  [ -n "$seek" ] || return 0
  sudo dd if=/dev/zero of="$dev" bs=1M count=16 seek="$seek" conv=fsync status=none
  echo "Zeroed 16 MiB at ${seek} MiB on $dev (stale p3/LUKS2 header region after p2)"
}

# Handle non-destructive inspection / self-test modes before touching host state
if [ "${1:-}" = "--print-board-config" ]; then
  [ -n "${2:-}" ] || die "--print-board-config requires a board name"
  resolve_board_target_spec "$2"
  printf 'BOARD=%s\nTARGET_OCI_ARCH=%s\nTARGET_UNAME_M=%s\nDPS_ROOT_PART_UUID=%s\nEXPECTED_EFI_BOOT_LOADER=%s\nEXPECTED_SDBOOT_LOADER=%s\nEXPECTED_PE_MACHINE_HEX=%s\nNEEDS_ROCKCHIP_SPL=%s\n' \
    "$2" "$TARGET_OCI_ARCH" "$TARGET_UNAME_M" "$DPS_ROOT_PART_UUID" "$EXPECTED_EFI_BOOT_LOADER" "$EXPECTED_SDBOOT_LOADER" "$EXPECTED_PE_MACHINE_HEX" "$NEEDS_ROCKCHIP_SPL"
  exit 0
fi

if [ "${1:-}" = "--guard-emmc" ]; then
  [ -n "${2:-}" ] || die "--guard-emmc requires a device path"
  guard_not_emmc "$2"
  echo "OK: $2 is not an eMMC"
  exit 0
fi

if [ "${1:-}" = "--print-tail-wipe-seek" ]; then
  [ -n "${4:-}" ] || die "--print-tail-wipe-seek requires <p2_start> <p2_size> <disk_sectors> (512-byte sectors)"
  tail_wipe_seek_mib "$2" "$3" "$4"
  exit 0
fi

if [ "${1:-}" = "--print-sfdisk-layout" ]; then
  [ -n "${2:-}" ] || die "--print-sfdisk-layout requires a board name"
  render_sfdisk_layout "$2"
  exit 0
fi

if [ "${1:-}" = "--verify-esp-arch" ]; then
  if [ -z "${2:-}" ] || [ -z "${3:-}" ]; then
    die "--verify-esp-arch requires <esp_dir> <board> [uki_path]"
  fi
  verify_esp_loader_arch "$2" "$3" "${4:-}"
  exit 0
fi

BOARD="${FLASH_BOARD:-rock5b-rk3588}"
SD_DEVICE="${FLASH_SD_DEVICE:-/dev/mmcblk1}"
OS_IMAGE="${FLASH_OS_IMAGE:-docker.io/0mniteck/yubios:dev}"
SIGNKEY="${FLASH_SIGNKEY:-test}"
SIGN_WITH_U2F_HSM="${FLASH_SIGN_WITH_U2F_HSM:-false}"
PIV_TOUCH_OVERRIDE="${FLASH_PIV_TOUCH_POLICY:-auto}"
SB_KEY_STAGING="${FLASH_SB_KEY_STAGING:-ci}"
EXPECT_CHANNEL="${FLASH_EXPECT_CHANNEL:-any}"
CONTAINERS_DIR="${FLASH_CONTAINERS_DIR:-}"
TARGET_IMGREF_OVERRIDE="${FLASH_TARGET_IMGREF:-}"
DIGEST_LOCK="${FLASH_DIGEST_LOCK:-0}"

# Image reference the installed system tracks (bootc spec.image). Without it bootc
# install records the --source-imgref digest and `bootc upgrade` never moves (fvf52:
# "No changes in: docker.io/0mniteck/yubios@sha256:...").
#   $1 = FLASH_OS_IMAGE as given, $2 = image channel (production|dev)
resolve_target_imgref() {
  local img="$1" channel="$2" repo tag
  if [ -n "$TARGET_IMGREF_OVERRIDE" ]; then printf '%s\n' "$TARGET_IMGREF_OVERRIDE"; return 0; fi
  repo="${img%%@*}"
  case "${repo##*/}" in *:*) tag="${repo##*:}"; repo="${repo%:*}" ;; *) tag="" ;; esac
  case "$img" in
    *@sha256:*)
      if [ "$DIGEST_LOCK" = "1" ]; then printf '%s\n' "$img"; return 0; fi
      tag="" ;;
  esac
  if [ -z "$tag" ]; then
    if [ "$channel" = "dev" ]; then tag="dev"; else tag="latest"; fi
  fi
  case "$repo" in */*) ;; *) repo="docker.io/library/$repo" ;; esac
  case "${repo%%/*}" in *.*|*:*|localhost) ;; *) repo="docker.io/$repo" ;; esac
  printf '%s:%s\n' "$repo" "$tag"
}
if [ "${1:-}" = "--resolve-target-imgref" ]; then
  # Test hook: --resolve-target-imgref <image> <production|dev>
  resolve_target_imgref "${2:?image}" "${3:?channel}"
  exit 0
fi

resolve_board_target_spec "$BOARD"

HOST_UNAME_M="${FLASH_HOST_UNAME_OVERRIDE:-$(uname -m)}"
CROSS_AMD64_ACTIVE=0
TARGET_RUN_PLATFORM=()
NATIVE_ARM_REF=""
NATIVE_AMD_REF=""
NATIVE_CARD_ID=""
NATIVE_MONITOR_PID=""

validate_flash_config() {
  case "$SB_KEY_STAGING" in
    ci|owner-setup-mode) ;;
    *) die "FLASH_SB_KEY_STAGING must be ci or owner-setup-mode (got '$SB_KEY_STAGING')" ;;
  esac
  if [ "$SB_KEY_STAGING" = "owner-setup-mode" ] && [ "$SIGN_WITH_U2F_HSM" = "true" ]; then
    die "REFUSING: owner-setup-mode media must not be pre-signed or key-staged with a flash-time U2F/HSM (the owner enrolls at first boot)"
  fi
  case "$EXPECT_CHANNEL" in
    any|production|dev) ;;
    *) die "FLASH_EXPECT_CHANNEL must be any, production or dev (got '$EXPECT_CHANNEL')" ;;
  esac
  if [ -n "$CONTAINERS_DIR" ]; then
    case "$CONTAINERS_DIR" in
      /*) ;;
      *) die "FLASH_CONTAINERS_DIR must be an absolute path (got '$CONTAINERS_DIR')" ;;
    esac
    case "$CONTAINERS_DIR" in
      /|/var/lib/containers|/var/lib/containers/*) die "FLASH_CONTAINERS_DIR must not be / or /var/lib/containers itself" ;;
    esac
  fi
  case "${FLASH_AMD64_ON_ROCK1:-0}" in
    0) ;;
    1)
      if [ "$TARGET_OCI_ARCH" != amd64 ] || [ "$HOST_UNAME_M" != aarch64 ] ||
         [ "$(uname -m)" != aarch64 ] || [ "$(hostname -s)" != rock1 ] || [ "${RUNNER_NAME:-}" != rock1 ] ||
         [ -n "${FLASH_HOST_UNAME_OVERRIDE:-}" ]; then
        die "REFUSING: AMD64 installation is explicitly scoped to the real ARM64 rock1 runner"
      fi
      if ! grep -qx enabled /proc/sys/fs/binfmt_misc/status ||
         ! grep -qx enabled /proc/sys/fs/binfmt_misc/qemu-x86_64 ||
         ! grep -Eq '^flags:.*F' /proc/sys/fs/binfmt_misc/qemu-x86_64; then
        die "REFUSING: fixed-interpreter AMD64 binfmt registration is required for target image reads"
      fi
      CROSS_AMD64_ACTIVE=1
      TARGET_RUN_PLATFORM=(--arch amd64 --pull=never)
      ;;
    *) die "FLASH_AMD64_ON_ROCK1 must be 0 or 1" ;;
  esac
  if [ "$HOST_UNAME_M" != "$TARGET_UNAME_M" ] && [ "$CROSS_AMD64_ACTIVE" != 1 ]; then
    die "REFUSING: BOARD=$BOARD targets $TARGET_UNAME_M ($TARGET_OCI_ARCH), but runner host architecture is $HOST_UNAME_M"
  fi
}

# Parse one OCI index; no platform fallback or attestation descriptor.
resolve_native_image_pair() {
  jq -er '
    def child($arch):
      [.manifests[] | select(.platform.os=="linux" and .platform.architecture==$arch) | .digest]
      | if length==1 and (.[0]|test("^sha256:[0-9a-f]{64}$")) then .[0]
        else error("expected exactly one valid " + $arch + " image") end;
    [child("amd64"),child("arm64")] | if .[0] != .[1] then @tsv else error("same child digest") end'
}

# Test hook: pure index parsing, no runner or device access.
if [ "${1:-}" = "--resolve-native-image-pair" ]; then
  resolve_native_image_pair
  exit 0
fi

validate_flash_config

# Resolve a tag or index digest once. A pinned AMD64 child must match a
# current selected release index; never mix unrelated ARM64/AMD64 versions.
native_pair_for_image() {
  local raw pair candidate selected="" image_ref="$1"
  raw="$(sudo timeout --kill-after=5s 60s skopeo inspect --raw "docker://$image_ref")" ||
    die "REFUSING: unable to read selected OCI manifest"
  if jq -e '.manifests | type == "array"' <<<"$raw" >/dev/null; then
    resolve_native_image_pair <<<"$raw"
    return
  fi
  [[ "$image_ref" =~ @sha256:[0-9a-f]{64}$ ]] ||
    die "REFUSING: selected image is not a multi-arch index"
  # Podman manifest inspect expects an index; an exact child digest is not an index.
  local -a candidates=(docker.io/0mniteck/yubios:dev docker.io/0mniteck/yubios:latest)
  if [[ "$TARGET_IMGREF_OVERRIDE" =~ ^docker\.io/0mniteck/yubios:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]]; then
    candidates=("$TARGET_IMGREF_OVERRIDE")
  fi
  for candidate in "${candidates[@]}"; do
    raw="$(sudo timeout --kill-after=5s 60s skopeo inspect --raw "docker://$candidate")" || continue
    pair="$(resolve_native_image_pair <<<"$raw")" || continue
    [ "${pair%%$'\t'*}" = "${image_ref##*@}" ] || continue
    [ -z "$selected" ] || [ "$selected" = "$pair" ] ||
      die "REFUSING: ambiguous ARM64 sibling for pinned AMD64 child"
    selected="$pair"
  done
  [ -n "$selected" ] || die "REFUSING: pinned AMD64 child has no matching selected multi-arch index"
  printf '%s\n' "$selected"
}

# Do not alter host storage layout or use the small root filesystem.
verify_native_external_store() {
  local containers_mount containers_dev extended_dev root_dev block
  if ! containers_mount="$(findmnt -no TARGET -T /var/lib/containers)" ||
     [ "$containers_mount" != /var/lib/containers ] ||
     ! containers_dev="$(findmnt -no MAJ:MIN -T /var/lib/containers)" ||
     ! extended_dev="$(findmnt -no MAJ:MIN -T /mnt/extended)" ||
     ! root_dev="$(findmnt -no MAJ:MIN -T /)" ||
     [ -z "$extended_dev" ] || [ -z "$root_dev" ] ||
     [ "$containers_dev" != "$extended_dev" ] || [ "$extended_dev" = "$root_dev" ] ||
     ! mountpoint -q /mnt/extended; then
    die "REFUSING: rock1 needs its existing external Podman storage mounted"
  fi
  block="$(findmnt -no SOURCE -M /mnt/extended)"
  [[ "$block" =~ ^/dev/[A-Za-z0-9]+$ ]] &&
    [ "$(findmnt -no FSTYPE -M /mnt/extended)" = ext4 ] &&
    [ -r "/sys/fs/ext4/${block##*/}/errors_count" ] &&
    [ "$(cat "/sys/fs/ext4/${block##*/}/errors_count")" = 0 ] ||
    die "REFUSING: external ext4 identity or health check failed"
}

# Pull and probe the exact target and native installer without media access.
probe_amd64_on_rock1() {
  local repo="docker.io/0mniteck/yubios" pair amd_digest arm_digest arch ref exists_rc
  [ "$CROSS_AMD64_ACTIVE" = 1 ] || die "AMD64 rock1 mode is not enabled"
  [[ "$OS_IMAGE" =~ ^docker\.io/0mniteck/yubios(:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}|@sha256:[0-9a-f]{64})$ ]] ||
    die "REFUSING: cross-architecture preflight requires an explicit yubiOS image reference"
  [ -z "$CONTAINERS_DIR" ] || die "REFUSING: native rock1 uses the existing external store only"
  verify_native_external_store
  if pgrep -x 'bootc|podman|conmon|skopeo' >/dev/null; then
    die "REFUSING: concurrent Podman process or installer during cross-architecture preflight"
  fi
  pair="$(native_pair_for_image "$OS_IMAGE")"
  IFS=$'\t' read -r amd_digest arm_digest <<<"$pair"
  [[ "$amd_digest" =~ ^sha256:[0-9a-f]{64}$ && "$arm_digest" =~ ^sha256:[0-9a-f]{64}$ ]] ||
    die "Invalid native image pair"
  NATIVE_AMD_REF="$repo@$amd_digest"
  NATIVE_ARM_REF="$repo@$arm_digest"
  CROSS_AMD64_REF="$NATIVE_AMD_REF"
  for arch in amd64 arm64; do
    if [ "$arch" = amd64 ]; then ref="$NATIVE_AMD_REF"; else ref="$NATIVE_ARM_REF"; fi
    exists_rc=0
    sudo timeout --kill-after=5s 30s podman image exists "$ref" || exists_rc=$?
    case "$exists_rc" in
      0) ;;
      1)
        [ "$(df -PB1 /var/lib/containers | awk 'NR==2 {print $4}')" -ge $((20 * 1024 * 1024 * 1024)) ] ||
          die "REFUSING: external image store has less than 20 GiB available"
        ;;
      *) die "REFUSING: unable to validate existing image store (exit $exists_rc)" ;;
    esac
    sudo timeout --kill-after=30s 90m nice -n 10 ionice -c2 -n5 podman pull --retry=0 --policy missing --arch "$arch" "$ref"
    [ "$(sudo timeout --kill-after=5s 30s podman image inspect "$ref" --format '{{.Architecture}}')" = "$arch" ] ||
      die "REFUSING: preflight image architecture differs from index"
  done
  sudo timeout 120s sync -f /var/lib/containers
  verify_native_external_store
  # Emulation is used only for target userspace reads, not the privileged installer.
  sudo timeout --kill-after=10s 120s podman run --rm --pull=never --arch amd64 --network=none --read-only --cap-drop=all \
    --entrypoint /bin/sh "$NATIVE_AMD_REF" -ec 'test "$(uname -m)" = x86_64; command -v bootc >/dev/null; test -s /usr/lib/yubiOS/secureboot/db.crt'
  sudo timeout --kill-after=10s 120s podman run --rm --pull=never --arch arm64 --network=none --read-only --cap-drop=all \
    --entrypoint /bin/sh "$NATIVE_ARM_REF" -ec '
      test "$(uname -m)" = aarch64
      bootc --version
      bootctl --version
      bootctl --help | grep -F -- "--all-architectures"
      bootctl --help | grep -F -- "--install-source"
      bootctl --help | grep -F -- "--variables="
      bootc install to-filesystem --help | grep -F -- "--source-imgref"
    '
  log "stage=native-arm64-flash-preflight-pass installer=$NATIVE_ARM_REF target=$NATIVE_AMD_REF"
}

if [ "${1:-}" = "--probe-amd64-on-rock1" ]; then
  probe_amd64_on_rock1
  exit 0
fi

if [ "${1:-}" = "--check-config" ]; then
  printf 'BOARD=%s\nTARGET_UNAME_M=%s\nHOST_UNAME_M=%s\nSB_KEY_STAGING=%s\nEXPECT_CHANNEL=%s\nCONTAINERS_DIR=%s\nSIGN_WITH_U2F_HSM=%s\n' \
    "$BOARD" "$TARGET_UNAME_M" "$HOST_UNAME_M" "$SB_KEY_STAGING" "$EXPECT_CHANNEL" "${CONTAINERS_DIR:-<none>}" "$SIGN_WITH_U2F_HSM"
  exit 0
fi

if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
  probe_amd64_on_rock1
fi

# For native cross-architecture flash, restrict to the actual removable SD card
# on rock1; capture its physical identity before any write and check it again.
guard_native_card() {
  [ "$CROSS_AMD64_ACTIVE" = 1 ] || return 0
  local dev="$1" identity part parts swap_devices
  [ "$dev" = /dev/mmcblk1 ] && [ -b "$dev" ] &&
    [ "$(cat /sys/class/block/mmcblk1/device/type)" = SD ] &&
    [ "$(lsblk -dn -o TYPE "$dev")" = disk ] &&
    [ "$(lsblk -dn -o RO "$dev")" = 0 ] ||
    die "REFUSING: native rock1 requires the explicitly selected removable SD /dev/mmcblk1"
  guard_not_emmc "$dev"
  identity="$(cat /sys/class/block/mmcblk1/device/cid):$(sudo blockdev --getsize64 "$dev"):$(stat -Lc '%t:%T' "$dev")"
  [[ "$identity" =~ ^[0-9a-fA-F]{32}:[0-9]+:[0-9a-fA-F]+:[0-9a-fA-F]+$ ]] ||
    die "REFUSING: cannot establish physical SD identity"
  if [ -n "$NATIVE_CARD_ID" ]; then
    [ "$identity" = "$NATIVE_CARD_ID" ] || die "REFUSING: SD identity changed"
  else
    NATIVE_CARD_ID="$identity"
  fi
  parts="$(lsblk -nrpo NAME "$dev")" || die "REFUSING: cannot list target partitions"
  [ -n "$parts" ] || die "REFUSING: no target block entries"
  swap_devices="$(swapon --noheadings --show=NAME)" || die "REFUSING: cannot check active swap"
  for part in $parts; do
    ! findmnt -rn -S "$part" >/dev/null || die "REFUSING: native SD target is mounted"
    [ -z "$(ls -A "/sys/class/block/${part##*/}/holders")" ] || die "REFUSING: native SD target has holders"
    ! grep -Fxq "$part" <<<"$swap_devices" || die "REFUSING: native SD target is swap"
  done
}

if [ "$PIV_TOUCH_OVERRIDE" = "auto" ] || [ -z "$PIV_TOUCH_OVERRIDE" ]; then
  if [ "$SIGNKEY" = "test" ]; then
    PIV_TOUCH_POLICY="never"
  else
    PIV_TOUCH_POLICY="cached"
  fi
else
  PIV_TOUCH_POLICY="$PIV_TOUCH_OVERRIDE"
fi

USE_BIND_CONTAINERS=0
if [ -n "$CONTAINERS_DIR" ]; then
  WORK_BASE="${FLASH_WORK_BASE:-/var/tmp}"
  USE_RAM_CONTAINERS=0
  USE_BIND_CONTAINERS=1
elif mountpoint -q /mnt/extended 2>/dev/null; then
  WORK_BASE="/var/tmp"
  USE_RAM_CONTAINERS=0
else
  WORK_BASE="/dev/shm"
  USE_RAM_CONTAINERS=1
fi

if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
  WORK_BASE=/mnt/extended
  WORK_DIR="$(sudo mktemp -d "$WORK_BASE"/yubios-native-flash.XXXXXXXX)"
  [[ "$WORK_DIR" == "$WORK_BASE"/yubios-native-flash.* ]] && [ "$(realpath "$WORK_DIR")" = "$WORK_DIR" ] || die "Unexpected native work directory"
  sudo chown "$(id -u):$(id -g)" "$WORK_DIR"
else
  WORK_DIR="${WORK_BASE}/yubios-flash-e2e"
fi
export TMPDIR="${WORK_DIR}/tmp"
KEY_DIR="${WORK_DIR}/keys"
FW_DIR="${WORK_DIR}/firmware"
PODMAN_RAM_IMG="/dev/shm/yubios-podman-ext4.img"
MNT_DIR="/mnt/yubios-sd-target"
if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then MNT_DIR="$WORK_DIR/target"; fi
PODMAN_LOOP=""
SIGN_MODE="none"

THROTTLE=(nice -n 19 ionice -c2 -n7)

cleanup() {
  set +e
  if [ -n "$NATIVE_MONITOR_PID" ]; then kill "$NATIVE_MONITOR_PID" 2>/dev/null || true; wait "$NATIVE_MONITOR_PID" 2>/dev/null || true; fi
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    if mountpoint -q "$MNT_DIR/boot"; then sudo umount "$MNT_DIR/boot" || true; fi
    if mountpoint -q "$MNT_DIR"; then sudo umount "$MNT_DIR" || true; fi
  else
    sudo umount -R "$MNT_DIR" 2>/dev/null || true
  fi
  if { [ "$USE_RAM_CONTAINERS" = "1" ] || [ "$USE_BIND_CONTAINERS" = "1" ]; } && mountpoint -q /var/lib/containers; then
    sudo umount -l /var/lib/containers 2>/dev/null || true
  fi
  if [ -n "${PODMAN_LOOP:-}" ]; then
    sudo losetup --detach "$PODMAN_LOOP" 2>/dev/null || true
  fi
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    if findmnt -rn -o TARGET | grep -Fq "$WORK_DIR"; then
      warn "Target still mounted; preserving scoped work directory"
    elif [[ "$WORK_DIR" == /mnt/extended/yubios-native-flash.* ]] && [ "$(realpath "$WORK_DIR")" = "$WORK_DIR" ]; then
      sudo rm -rf -- "$WORK_DIR"
    fi
  else
    sudo rm -rf "$WORK_DIR" "$PODMAN_RAM_IMG" 2>/dev/null || true
  fi
}
trap cleanup EXIT

if [ "$CROSS_AMD64_ACTIVE" = 0 ]; then sudo rm -rf "$WORK_DIR"; fi
mkdir -p "$WORK_DIR" "$TMPDIR" "$KEY_DIR" "$FW_DIR"

log "Configuration: BOARD=$BOARD TARGET_OCI_ARCH=$TARGET_OCI_ARCH DPS_ROOT_PART_UUID=$DPS_ROOT_PART_UUID SD_DEVICE=$SD_DEVICE SIGNKEY=$SIGNKEY PIV_TOUCH_POLICY=$PIV_TOUCH_POLICY OS_IMAGE=$OS_IMAGE WORK_DIR=$WORK_DIR SB_KEY_STAGING=$SB_KEY_STAGING EXPECT_CHANNEL=$EXPECT_CHANNEL"

# ---------------------------------------------------------------------------
# Stage 1: Preflight & host safety guards
# ---------------------------------------------------------------------------
log "Stage 1: Host preflight & storage safety guards"
uptime
df -h / /dev/shm /mnt/extended 2>/dev/null || df -h / /dev/shm
ps -eo pid,pcpu,pmem,comm,args --sort=-pcpu | head -n 10
lsblk -o NAME,SIZE,TYPE,RM,RO,TRAN,MODEL,FSTYPE,LABEL,UUID,MOUNTPOINTS
lsusb || true

guard_block_device() {
  local dev="$1"
  [ -b "$dev" ] || die "Target $dev is not a block device"
  guard_not_emmc "$dev"
  local base
  base="$(basename "$dev")"
  case "$base" in
    mmcblk0*|nvme0n1*|dm-*|ubuntu*)
      die "REFUSING: $dev is a protected host disk ($base)"
      ;;
  esac
  local mnt src pk
  for mnt in / /boot /boot/efi /mnt/extended /var/lib/containers /var/tmp; do
    src="$(findmnt -no SOURCE "$mnt" 2>/dev/null || true)"
    [ -n "$src" ] || continue
    pk="$(lsblk -no PKNAME "$src" 2>/dev/null | head -n1 || true)"
    if [ "$src" = "$dev" ] || [ "$pk" = "$base" ]; then
      die "REFUSING: $dev backs a mounted host filesystem ($mnt on $src)"
    fi
  done
  # Only this disk and its own partitions: a "${dev}"* glob on /dev/loop1 would also match
  # /dev/loop10..19 (snap mounts on a laptop) and unmount them.
  for part in $(lsblk -lnpo NAME "$dev" 2>/dev/null); do
    [ -b "$part" ] || continue
    if findmnt -rn -S "$part" >/dev/null 2>&1; then
      sudo umount "$part" || true
    fi
  done
  local mounts
  mounts="$(lsblk -no MOUNTPOINT "$dev" 2>/dev/null | grep -v '^$' || true)"
  if [ -n "$mounts" ]; then
    die "REFUSING: $dev still has active mountpoints ($mounts)"
  fi
  local tran rm_flag
  tran="$(lsblk -dn -o TRAN "$dev" 2>/dev/null | tr -d ' ' || true)"
  rm_flag="$(lsblk -dn -o RM "$dev" 2>/dev/null | tr -d ' ' || true)"
  echo "Verified safe removable target: $dev (TRAN=${tran:-?}, RM=${rm_flag:-?}, SIZE=$(lsblk -dn -o SIZE "$dev" | tr -d ' '))"
}

guard_native_card "$SD_DEVICE"
guard_block_device "$SD_DEVICE"

part_dev() {
  local dev="$1"
  local num="$2"
  case "$dev" in
    *[0-9]) printf '%sp%s' "$dev" "$num" ;;
    *)      printf '%s%s' "$dev" "$num" ;;
  esac
}

# ---------------------------------------------------------------------------
# Stage 2: U2F/HSM PIV Slot 9a Key & PK/KEK/db Auth Bundle Preparation
# ---------------------------------------------------------------------------
log "Stage 2: PIV slot 9a & Secure Boot PK/KEK/db preparation (SIGNKEY=$SIGNKEY, touch=$PIV_TOUCH_POLICY)"

OWNER_GUID="${YUBIOS_OWNER_GUID:-1404b45e-798b-4249-b5cd-b7f961b44894}"
PIV_PIN="${YUBIOS_PIV_PIN:-123456}"
PIV_MGMT_KEY="${YUBIOS_PIV_MGMT_KEY:-010203040506070801020304050607080102030405060708}"
CN_LABEL="YUBIOS Owner Slot 9a"
[ "$SIGNKEY" = "test" ] && CN_LABEL="YUBIOS Test Slot 9a"

PKCS11_LIB=""
for c in /usr/lib/aarch64-linux-gnu/libykcs11.so /usr/lib/x86_64-linux-gnu/libykcs11.so /usr/lib64/libykcs11.so /usr/lib/libykcs11.so; do
  if [ -e "$c" ]; then PKCS11_LIB="$c"; break; fi
done

if [ "$SIGN_WITH_U2F_HSM" = "true" ]; then
  if lsusb | grep -qi '1050:' && [ -n "$PKCS11_LIB" ]; then
    SIGN_MODE="u2f_hsm"
    export PKCS11_MODULE_PATH="$PKCS11_LIB"
    export PKCS11_PROVIDER_MODULE="$PKCS11_LIB"
    sudo systemctl start pcscd.socket pcscd.service 2>/dev/null || true
    sudo ykman info
    sudo ykman piv info
    need_mint=0
    if ! sudo ykman piv certificates export 9a - 2>/dev/null | tee "$KEY_DIR/db.crt" >/dev/null || [ ! -s "$KEY_DIR/db.crt" ]; then
      need_mint=1
    elif [ "$SIGNKEY" = "test" ] && ! openssl x509 -in "$KEY_DIR/db.crt" -noout -subject 2>/dev/null | grep -Fq "YUBIOS Test Slot 9a"; then
      need_mint=1
    elif sudo ykman piv keys export 9a - 2>/dev/null | tee "$KEY_DIR/slot9a-pub.pem" >/dev/null && [ -s "$KEY_DIR/slot9a-pub.pem" ]; then
      openssl x509 -in "$KEY_DIR/db.crt" -pubkey -noout > "$KEY_DIR/cert-pub.pem" 2>/dev/null || true
      if ! cmp -s "$KEY_DIR/slot9a-pub.pem" "$KEY_DIR/cert-pub.pem"; then
        echo "Slot 9a public key and certificate public key differ; regenerating matching cert..."
        # shellcheck disable=SC2024
        sudo ykman piv certificates generate \
          -m "$PIV_MGMT_KEY" \
          -P "$PIV_PIN" \
          -s "CN=${CN_LABEL}" \
          -d 1826 \
          9a - < "$KEY_DIR/slot9a-pub.pem"
        sudo ykman piv certificates export 9a - | tee "$KEY_DIR/db.crt" >/dev/null
      fi
    fi
    if [ "$need_mint" -eq 1 ]; then
      log "Generating RSA-2048 key in PIV slot 9a on physical U2F/HSM (SIGNKEY=$SIGNKEY, pin-policy=ONCE, touch-policy=${PIV_TOUCH_POLICY^^})"
      sudo ykman piv keys generate \
        -a RSA2048 \
        -m "$PIV_MGMT_KEY" \
        --pin-policy ONCE \
        --touch-policy "${PIV_TOUCH_POLICY^^}" \
        9a - | tee "$KEY_DIR/slot9a-pub.pem" >/dev/null
      log "Generating self-signed slot 9a X.509 certificate ($CN_LABEL) on physical U2F/HSM"
      # shellcheck disable=SC2024
      sudo ykman piv certificates generate \
        -m "$PIV_MGMT_KEY" \
        -P "$PIV_PIN" \
        -s "CN=${CN_LABEL}" \
        -d 1826 \
        9a - < "$KEY_DIR/slot9a-pub.pem"
      sudo ykman piv certificates export 9a - | tee "$KEY_DIR/db.crt" >/dev/null
    fi
    sudo chown -R "$(id -u):$(id -g)" "$KEY_DIR"
    openssl x509 -in "$KEY_DIR/db.crt" -noout -subject -issuer -dates -fingerprint -sha256
    cp -f "$KEY_DIR/db.crt" "$KEY_DIR/PK.crt"
    cp -f "$KEY_DIR/db.crt" "$KEY_DIR/KEK.crt"
    openssl x509 -in "$KEY_DIR/db.crt" -outform DER -out "$KEY_DIR/yubiOS-db.cer"

    T="2026-01-01 00:00:00"
    T_NULL="2026-01-01 00:01:00"
    for var in PK KEK db; do
      cert-to-efi-sig-list -g "$OWNER_GUID" "$KEY_DIR/${var}.crt" "$KEY_DIR/${var}.esl"
    done

    PKCS11_PROV=""
    for p in /usr/lib/aarch64-linux-gnu/ossl-modules/pkcs11prov.so /usr/lib/x86_64-linux-gnu/ossl-modules/pkcs11prov.so /usr/lib64/ossl-modules/pkcs11prov.so; do
      if [ -e "$p" ]; then PKCS11_PROV="$p"; break; fi
    done
    [ -n "$PKCS11_PROV" ] || PKCS11_PROV="pkcs11"
    PKCS11_ENGINE="/usr/lib/aarch64-linux-gnu/engines-3/pkcs11.so"
    for e in /usr/lib/aarch64-linux-gnu/engines-3/pkcs11.so /usr/lib/x86_64-linux-gnu/engines-3/pkcs11.so /usr/lib64/engines-3/pkcs11.so; do
      if [ -e "$e" ]; then PKCS11_ENGINE="$e"; break; fi
    done
    cat > "$WORK_DIR/openssl-pkcs11.cnf" <<EOF
openssl_conf = openssl_init
[openssl_init]
engines = engine_section
[engine_section]
pkcs11 = pkcs11_section
[pkcs11_section]
engine_id = pkcs11
dynamic_path = ${PKCS11_ENGINE}
MODULE_PATH = ${PKCS11_LIB}
PIN = ${PIV_PIN}
init = 0
EOF

    SB_KEY_URI="pkcs11:id=%01;type=private?pin-value=${PIV_PIN}"
    for var in PK KEK db; do
      sign-efi-sig-list -c "$KEY_DIR/PK.crt" -t "$T" -o "$var" "$KEY_DIR/${var}.esl" "$KEY_DIR/${var}.forsig"
      if [ "$PIV_TOUCH_POLICY" != "never" ]; then
        echo ">>> [U2F/HSM TOUCH] Signing ${var}.auth via PIV slot 9a — touch your U2F/HSM now <<<"
      fi
      if ! sudo env PKCS11_MODULE_PATH="$PKCS11_LIB" PKCS11_PROVIDER_MODULE="$PKCS11_LIB" openssl smime -sign -binary \
        -provider "$PKCS11_PROV" -provider default \
        -in "$KEY_DIR/${var}.forsig" \
        -out "$KEY_DIR/${var}.signed" \
        -signer "$KEY_DIR/PK.crt" \
        -inkey "$SB_KEY_URI" \
        -outform DER -md sha256; then
        sudo env OPENSSL_CONF="$WORK_DIR/openssl-pkcs11.cnf" PKCS11_MODULE_PATH="$PKCS11_LIB" openssl smime -sign -binary \
          -engine pkcs11 -keyform engine \
          -in "$KEY_DIR/${var}.forsig" \
          -out "$KEY_DIR/${var}.signed" \
          -signer "$KEY_DIR/PK.crt" \
          -inkey "pkcs11:id=%01;type=private?pin-value=${PIV_PIN}" \
          -outform DER -md sha256
      fi
      sudo chown "$(id -u):$(id -g)" "$KEY_DIR/${var}.signed"
      sign-efi-sig-list -i "$KEY_DIR/${var}.signed" -t "$T" "$var" "$KEY_DIR/${var}.esl" "$KEY_DIR/${var}.auth"
    done
    : > "$KEY_DIR/null.esl"
    sign-efi-sig-list -c "$KEY_DIR/PK.crt" -t "$T_NULL" -o PK "$KEY_DIR/null.esl" "$KEY_DIR/PK_null.forsig"
    if [ "$PIV_TOUCH_POLICY" != "never" ]; then
      echo ">>> [U2F/HSM TOUCH] Signing PK_null.auth (blank ESL unlock) via PIV slot 9a — touch your U2F/HSM now <<<"
    fi
    if ! sudo env PKCS11_MODULE_PATH="$PKCS11_LIB" PKCS11_PROVIDER_MODULE="$PKCS11_LIB" openssl smime -sign -binary \
      -provider "$PKCS11_PROV" -provider default \
      -in "$KEY_DIR/PK_null.forsig" \
      -out "$KEY_DIR/PK_null.signed" \
      -signer "$KEY_DIR/PK.crt" \
      -inkey "$SB_KEY_URI" \
      -outform DER -md sha256; then
      sudo env OPENSSL_CONF="$WORK_DIR/openssl-pkcs11.cnf" PKCS11_MODULE_PATH="$PKCS11_LIB" openssl smime -sign -binary \
        -engine pkcs11 -keyform engine \
        -in "$KEY_DIR/PK_null.forsig" \
        -out "$KEY_DIR/PK_null.signed" \
        -signer "$KEY_DIR/PK.crt" \
        -inkey "pkcs11:id=%01;type=private?pin-value=${PIV_PIN}" \
        -outform DER -md sha256
    fi
    sudo chown "$(id -u):$(id -g)" "$KEY_DIR/PK_null.signed"
    sign-efi-sig-list -i "$KEY_DIR/PK_null.signed" -t "$T_NULL" PK "$KEY_DIR/null.esl" "$KEY_DIR/PK_null.auth"
    ls -la "$KEY_DIR"
  elif [ "$SIGNKEY" = "test" ]; then
    SIGN_MODE="soft_test"
    log "No physical U2F/HSM on USB; SIGNKEY=test -> minting ephemeral RSA-2048 Slot 9a test key ($CN_LABEL)"
    if ! openssl req -x509 -newkey rsa:2048 -nodes \
      -keyout "$KEY_DIR/db.key" \
      -out "$KEY_DIR/db.crt" \
      -subj "/CN=${CN_LABEL}" \
      -not_before 20250101000000Z -not_after 20360101000000Z \
      -sha256; then
      openssl req -x509 -newkey rsa:2048 -nodes \
        -keyout "$KEY_DIR/db.key" \
        -out "$KEY_DIR/db.crt" \
        -subj "/CN=${CN_LABEL}" \
        -days 1826 \
        -sha256
    fi
    openssl x509 -in "$KEY_DIR/db.crt" -noout -subject -issuer -dates -fingerprint -sha256
    cp -f "$KEY_DIR/db.crt" "$KEY_DIR/PK.crt"
    cp -f "$KEY_DIR/db.crt" "$KEY_DIR/KEK.crt"
    cp -f "$KEY_DIR/db.key" "$KEY_DIR/PK.key"
    cp -f "$KEY_DIR/db.key" "$KEY_DIR/KEK.key"
    openssl x509 -in "$KEY_DIR/db.crt" -outform DER -out "$KEY_DIR/yubiOS-db.cer"
    T="2026-01-01 00:00:00"
    T_NULL="2026-01-01 00:01:00"
    for var in PK KEK db; do
      cert-to-efi-sig-list -g "$OWNER_GUID" "$KEY_DIR/${var}.crt" "$KEY_DIR/${var}.esl"
      sign-efi-sig-list -g "$OWNER_GUID" -t "$T" -k "$KEY_DIR/PK.key" -c "$KEY_DIR/PK.crt" "$var" "$KEY_DIR/${var}.esl" "$KEY_DIR/${var}.auth"
    done
    : > "$KEY_DIR/null.esl"
    sign-efi-sig-list -g "$OWNER_GUID" -t "$T_NULL" -k "$KEY_DIR/PK.key" -c "$KEY_DIR/PK.crt" PK "$KEY_DIR/null.esl" "$KEY_DIR/PK_null.auth"
    ls -la "$KEY_DIR"
  else
    die "SIGNKEY=production requires a physical U2F/HSM (1050:*) attached on USB"
  fi
fi

sign_efi_binary() {
  local efi_path="$1"
  local tmp_in tmp_out
  tmp_in="$(mktemp "${WORK_DIR}/efi-in-XXXXXX.efi")"
  tmp_out="$(mktemp "${WORK_DIR}/efi-out-XXXXXX.efi")"
  sudo cp -f "$efi_path" "$tmp_in"
  sudo chown "$(id -u):$(id -g)" "$tmp_in"

  if [ "$SIGN_MODE" = "u2f_hsm" ]; then
    if [ "$PIV_TOUCH_POLICY" != "never" ]; then
      echo ">>> [U2F/HSM TOUCH] Touch U2F/HSM to sign $(basename "$efi_path") <<<"
    fi
    sudo env OPENSSL_CONF="$WORK_DIR/openssl-pkcs11.cnf" PKCS11_MODULE_PATH="$PKCS11_LIB" sbsign \
      --engine pkcs11 \
      --key "pkcs11:id=%01;type=private?pin-value=${PIV_PIN}" \
      --cert "$KEY_DIR/db.crt" \
      --output "$tmp_out" \
      "$tmp_in"
  else
    sbsign \
      --key "$KEY_DIR/db.key" \
      --cert "$KEY_DIR/db.crt" \
      --output "$tmp_out" \
      "$tmp_in"
  fi
  sudo chown "$(id -u):$(id -g)" "$tmp_out"
  sbverify --cert "$KEY_DIR/db.crt" "$tmp_out"
  sudo cp -f "$tmp_out" "$efi_path"
  rm -f "$tmp_in" "$tmp_out"
}

# ---------------------------------------------------------------------------
# Stage 3: Prepare Container Storage & Pull Target-Architecture Images
# ---------------------------------------------------------------------------
if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
  log "Stage 3: existing external store only; no binding or global cleanup"
  sudo timeout 120s sync -f /var/lib/containers
  verify_native_external_store
elif [ "$USE_BIND_CONTAINERS" = "1" ]; then
  log "Stage 3: Binding $CONTAINERS_DIR onto /var/lib/containers (disk-backed podman storage, no RAM image)"
  sudo mkdir -p "$CONTAINERS_DIR" /var/lib/containers
  sudo mount --bind "$CONTAINERS_DIR" /var/lib/containers
elif [ "$USE_RAM_CONTAINERS" = "1" ]; then
  log "Stage 3: Mounting 12 GiB ext4-in-RAM (/dev/shm) onto /var/lib/containers"
  sudo rm -f "$PODMAN_RAM_IMG"
  truncate -s 12G "$PODMAN_RAM_IMG"
  mkfs.ext4 -F -q -O ^has_journal "$PODMAN_RAM_IMG"
  PODMAN_LOOP="$(sudo losetup --find --show "$PODMAN_RAM_IMG")"
  sudo mkdir -p /var/lib/containers
  sudo mount -o noatime "$PODMAN_LOOP" /var/lib/containers
else
  log "Stage 3: Using /mnt/extended-backed /var/lib/containers on rock1 (0 writes to 12G root disk)"
  if [ "$(findmnt -no TARGET -T /var/lib/containers 2>/dev/null || true)" = "/" ] && [ -d /mnt/extended/containers ]; then
    log "Restoring /mnt/extended/containers -> /var/lib/containers bind mount after host reboot"
    sudo rm -rf /var/lib/containers/storage/overlay* /var/lib/containers/storage/tmp* 2>/dev/null || true
    sudo mkdir -p /var/lib/containers
    sudo mount --bind /mnt/extended/containers /var/lib/containers
  fi
  if [ "$(findmnt -no TARGET -T /var/tmp 2>/dev/null || true)" = "/" ] && [ -d /mnt/extended/var-tmp ]; then
    log "Restoring /mnt/extended/var-tmp -> /var/tmp bind mount after host reboot"
    sudo rm -rf /var/tmp/yubios-flash-e2e* 2>/dev/null || true
    sudo mount --bind /mnt/extended/var-tmp /var/tmp
    mkdir -p "$WORK_DIR" "$TMPDIR" "$KEY_DIR" "$FW_DIR"
  fi
  # Clear any unseen kernel superblock errseq_t on /var/lib/containers so overlayfs volatile mounts never fail with EIO
  sudo sync -f /var/lib/containers/storage/overlay /var/lib/containers /mnt/extended 2>/dev/null || true
  sudo sync -f /var/lib/containers/storage/overlay /var/lib/containers /mnt/extended 2>/dev/null || true
fi
df -h /var/lib/containers "$WORK_BASE"

if [ -n "${DOCKER_PASSWORD:-}" ]; then
  printf '%s' "$DOCKER_PASSWORD" | sudo podman login --username 0mniteck42 --password-stdin docker.io
fi

PULLED_OS_REF="$OS_IMAGE"
if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
  PULLED_OS_REF="$CROSS_AMD64_REF"
  # Use the exact already-executed image; do not prune the preflight image.
  sudo podman image exists "$PULLED_OS_REF" || die "REFUSING: preflight image no longer cached"
  RESOLVED_OS="$PULLED_OS_REF"
else
  sudo "${THROTTLE[@]}" podman image prune -f >/dev/null 2>&1 || true
  log "Stage 3b: Pulling $OS_IMAGE for target architecture --arch $TARGET_OCI_ARCH (BEFORE wiping $SD_DEVICE)"
  sudo env TMPDIR="$TMPDIR" "${THROTTLE[@]}" podman pull --arch "$TARGET_OCI_ARCH" "$OS_IMAGE"
  RESOLVED_OS="$(sudo podman image inspect "$OS_IMAGE" --format '{{ index .RepoDigests 0 }}')"
fi
PULLED_OCI_ARCH="$(sudo podman image inspect "$PULLED_OS_REF" --format '{{.Architecture}}')"
echo "Resolved OS image: $RESOLVED_OS (Architecture=$PULLED_OCI_ARCH, expected=$TARGET_OCI_ARCH)"
[ "$PULLED_OCI_ARCH" = "$TARGET_OCI_ARCH" ] \
  || die "REFUSING to wipe $SD_DEVICE: pulled $OS_IMAGE has Architecture=$PULLED_OCI_ARCH, expected $TARGET_OCI_ARCH for BOARD=$BOARD"

# Image channel (OMN-209): :dev carries the yubiOS.image.kind=dev-test label (root autologin,
# swu2f); :latest is the production channel. The label decides; the tag is reported alongside.
IMAGE_KIND="$(sudo podman image inspect "$PULLED_OS_REF" --format '{{ index .Labels "yubiOS.image.kind" }}' 2>/dev/null || true)"
if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
  NATIVE_IMAGE_KIND="$(sudo podman image inspect "$NATIVE_ARM_REF" --format '{{ index .Labels "yubiOS.image.kind" }}')" ||
    die "REFUSING: cannot inspect native installer image channel"
  [ "$NATIVE_IMAGE_KIND" = "$IMAGE_KIND" ] || die "REFUSING: source and native installer image channels differ"
fi
case "$IMAGE_KIND" in
  dev-test) IMAGE_CHANNEL="dev" ;;
  *) IMAGE_CHANNEL="production" ;;
esac
case "$OS_IMAGE" in
  *:latest) IMAGE_TAG_LABEL=":latest" ;;
  *:dev) IMAGE_TAG_LABEL=":dev" ;;
  *@sha256:*) IMAGE_TAG_LABEL="digest" ;;
  *) IMAGE_TAG_LABEL=":${OS_IMAGE##*:}" ;;
esac
log "[yubiOS] FLASH_IMAGE_CHANNEL=${IMAGE_CHANNEL} tag=${IMAGE_TAG_LABEL} kind=${IMAGE_KIND:-none} image=${RESOLVED_OS}"
echo "[yubiOS] FLASH_IMAGE_CHANNEL=${IMAGE_CHANNEL} (production means :latest, dev means :dev)"
if [ "$EXPECT_CHANNEL" != "any" ] && [ "$EXPECT_CHANNEL" != "$IMAGE_CHANNEL" ]; then
  die "REFUSING to wipe $SD_DEVICE: FLASH_EXPECT_CHANNEL=$EXPECT_CHANNEL but $OS_IMAGE is the $IMAGE_CHANNEL channel"
fi
TARGET_IMGREF="$(resolve_target_imgref "$OS_IMAGE" "$IMAGE_CHANNEL")"
echo "[yubiOS] FLASH_TARGET_IMGREF=${TARGET_IMGREF} (installed from ${RESOLVED_OS}; bootc upgrade follows the target)"
if [ "$IMAGE_CHANNEL" = "production" ]; then
  sudo podman run --rm "${TARGET_RUN_PLATFORM[@]}" --entrypoint /bin/sh "$RESOLVED_OS" -c \
    '! grep -rqs -- --autologin /usr/lib/systemd/system/serial-getty@.service.d /usr/lib/systemd/system/getty@.service.d && ! command -v passless >/dev/null 2>&1' \
    || die "REFUSING to wipe $SD_DEVICE: production-channel image carries a root autologin drop-in or the swu2f authenticator"
fi

pull_board_firmware() {
  local b="$1"
  local fw_ref="docker.io/0mniteck/yubios:firmware-${b}"
  sudo env TMPDIR="$TMPDIR" "${THROTTLE[@]}" podman pull "$fw_ref"
  local fw_resolved
  fw_resolved="$(sudo podman image inspect "$fw_ref" --format '{{ index .RepoDigests 0 }}')"
  echo "Resolved firmware for $b: $fw_resolved"
  mkdir -p "$FW_DIR/$b"
  sudo podman rm -f "fw-$b" >/dev/null 2>&1 || true
  sudo "${THROTTLE[@]}" podman create --name "fw-$b" "$fw_resolved" >/dev/null
  sudo "${THROTTLE[@]}" podman export "fw-$b" | "${THROTTLE[@]}" tar -xf - -C "$FW_DIR/$b"
  sudo podman rm -f "fw-$b" >/dev/null
  local bin="$FW_DIR/$b/firmware/u-boot-rockchip.bin"
  [ -f "$bin" ] || bin="$(find "$FW_DIR/$b" -name 'u-boot-rockchip.bin' | head -n1)"
  [ -f "$bin" ] || die "u-boot-rockchip.bin missing in $fw_resolved"
  # Rockchip idbloader header magic differs by SoC generation:
  #   - RK3568/RK3566/RK3588 (mkimage rksd header v2): plaintext "RKNS" = 524b4e53
  #   - RK3399 (legacy header v1, 0x0FF0AA55 RC4-encrypted with the Rockchip
  #     boot-ROM key, which is what mkimage -T rksd emits for rk3399): 3b8cdcfc
  local magic expected_magic expected_desc
  case "$b" in
    rockpro64-rk3399)
      expected_magic="3b8cdcfc"; expected_desc="RK3399 RC4-encrypted v1 idbloader header (0x0FF0AA55)" ;;
    rock5b-rk3588|pinetab2-rk3566)
      expected_magic="524b4e53"; expected_desc="RKNS v2 idbloader header" ;;
    *)
      die "No Rockchip idbloader magic known for board '$b'" ;;
  esac
  magic="$(xxd -p -l 4 "$bin")"
  [ "$magic" = "$expected_magic" ] || die "$bin does not start with $expected_desc magic $expected_magic (got $magic)"
  echo "Verified $b idbloader magic: $magic ($expected_desc)"
  sha256sum "$bin" | tee "$FW_DIR/$b/u-boot-rockchip.bin.sha256"
  cp -f "$bin" "$FW_DIR/$b/u-boot-rockchip.bin"
  local spi_bin="$FW_DIR/$b/firmware/u-boot-rockchip-spi.bin"
  [ -f "$spi_bin" ] || spi_bin="$(find "$FW_DIR/$b" -name 'u-boot-rockchip-spi.bin' | head -n1 || true)"
  if [ -n "$spi_bin" ] && [ -f "$spi_bin" ]; then
    sha256sum "$spi_bin" | tee "$FW_DIR/$b/u-boot-rockchip-spi.bin.sha256"
    cp -f "$spi_bin" "$FW_DIR/$b/u-boot-rockchip-spi.bin"
  fi
  ls -la "$FW_DIR/$b/firmware/" 2>/dev/null || ls -la "$FW_DIR/$b/"
}

if [ "$NEEDS_ROCKCHIP_SPL" = "0" ]; then
  log "BOARD=$BOARD uses standard ${TARGET_UNAME_M} UEFI boot from ESP (/${EXPECTED_EFI_BOOT_LOADER}); skipping Rockchip firmware-rk pull"
else
  pull_board_firmware "$BOARD"
fi

# ---------------------------------------------------------------------------
# Stage 4: Partition, Install, Verify ESP Arch, Sign EFI Binaries & Write SPL
# ---------------------------------------------------------------------------
provision_sd_directly() {
  local dev="$1"
  local board_name="$2"
  local fw_bin="$FW_DIR/$board_name/u-boot-rockchip.bin"
  local p1 p2 p
  p1="$(part_dev "$dev" 1)"
  p2="$(part_dev "$dev" 2)"

  resolve_board_target_spec "$board_name"
  log "Stage 4: Partitioning & provisioning $dev ($board_name, arch=$TARGET_OCI_ARCH, DPS root GUID=$DPS_ROOT_PART_UUID) directly from $RESOLVED_OS"
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    local active_containers
    active_containers="$(sudo podman ps -q)" || die "REFUSING: unable to verify Podman is idle"
    [ -z "$active_containers" ] || die "REFUSING: other rootful containers are running on rock1"
    verify_native_external_store
    sudo podman image exists "$NATIVE_ARM_REF" || die "REFUSING: native installer no longer cached"
    sudo podman image exists "$NATIVE_AMD_REF" || die "REFUSING: target image no longer cached"
  fi
  guard_native_card "$dev"
  guard_block_device "$dev"

  if [ "$CROSS_AMD64_ACTIVE" = 0 ]; then
    sudo podman rm -f yubios-bootc-install 2>/dev/null || true
    for cid in $(sudo podman ps -aq 2>/dev/null || true); do
      sudo podman rm -f "$cid" 2>/dev/null || true
    done
  fi
  if [ "$CROSS_AMD64_ACTIVE" = 0 ]; then
    sudo umount -R "$MNT_DIR" 2>/dev/null || true
    sudo umount "$p1" "$p2" 2>/dev/null || true
  fi
  # Wipe every existing partition's signatures (incl. a stale p3 LUKS2 header), then the disk.
  for part in $(lsblk -lnpo NAME,TYPE "$dev" 2>/dev/null | awk '$2 == "part" { print $1 }'); do
    sudo wipefs -a "$part" 2>/dev/null || true
  done
  sudo wipefs -a "$p1" "$p2" "$dev" 2>/dev/null || sudo wipefs -a "$dev" 2>/dev/null || true
  sudo dd if=/dev/zero of="$dev" bs=1M count=16 conv=fsync status=none 2>/dev/null || true
  sudo partprobe "$dev" 2>/dev/null || true
  sudo udevadm settle
  render_sfdisk_layout "$board_name" | sudo sfdisk --wipe always "$dev"
  sudo partprobe "$dev" 2>/dev/null || sudo partx --update "$dev" 2>/dev/null || true
  sudo udevadm settle
  sleep 2
  [ -b "$p1" ] || die "ESP partition $p1 did not appear on $dev"
  [ -b "$p2" ] || die "Root partition $p2 did not appear on $dev"
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    for p in "$p1" "$p2"; do [ "$(lsblk -ndo PKNAME "$p")" = "${dev##*/}" ] || die "Partition parent mismatch"; done
    [ "$(lsblk -ndo PARTTYPE "$p1")" = c12a7328-f81f-11d2-ba4b-00a0c93ec93b ] &&
      [ "$(lsblk -ndo PARTTYPE "$p2")" = "$DPS_ROOT_PART_UUID" ] || die "Wrong new GPT layout"
  fi
  wipe_stale_tail "$dev" "$p2"

  sudo "${THROTTLE[@]}" mkfs.vfat -F 32 -n EFI "$p1"
  # p2 keeps a 64 MiB ext4 journal (an unclean power cut no longer leaves /sysroot
  # needing a full fsck) and a 1% root reserve instead of the 5% default.
  sudo "${THROTTLE[@]}" mkfs.ext4 -F -q -O verity -J size=64 -m 1 -E lazy_itable_init=1,nodiscard -L yubiOS-root "$p2"
  sudo mkdir -p "$MNT_DIR"
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    sudo mount -o noatime "$p2" "$MNT_DIR"
  else
    sudo mount -o noatime,nobarrier "$p2" "$MNT_DIR"
  fi
  sudo install -d -m 0755 "$MNT_DIR/boot"
  sudo mount "$p1" "$MNT_DIR/boot"

  log "Running bootc install to-filesystem directly onto $dev ($board_name)"
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    sudo timeout 120s sync -f /var/lib/containers
    verify_native_external_store
  else
    sudo sync -f /var/lib/containers/storage/overlay /var/lib/containers /mnt/extended 2>/dev/null || true
    sudo sync -f /var/lib/containers/storage/overlay /var/lib/containers /mnt/extended 2>/dev/null || true
    sudo sysctl -w vm.dirty_background_bytes=16777216 vm.dirty_bytes=67108864 >/dev/null 2>&1 || true
  fi
  PRELOAD_ENV=()
  if [ "$CROSS_AMD64_ACTIVE" = 0 ] && command -v gcc >/dev/null 2>&1; then
    cat > "$TMPDIR/nofsync.c" <<'EOF'
int fsync(int fd) { (void)fd; return 0; }
int fdatasync(int fd) { (void)fd; return 0; }
int syncfs(int fd) { (void)fd; return 0; }
void sync(void) {}
EOF
    if gcc -shared -fPIC -O2 "$TMPDIR/nofsync.c" -o "$TMPDIR/libnofsync.so" 2>/dev/null; then
      PRELOAD_ENV=(-e LD_PRELOAD=/var/tmp/libnofsync.so)
    fi
  fi
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    [ "$(findmnt -n -o SOURCE -T "$MNT_DIR")" = "$p2" ] &&
      [ "$(findmnt -n -o SOURCE -T "$MNT_DIR/boot")" = "$p1" ] || die "Target mount identity mismatch"
    mkdir -m 0700 "$WORK_DIR/native-bin"
    cat > "$WORK_DIR/native-bin/bootctl" <<'EOF_BOOTCTL'
#!/bin/sh
set -eu
case "${1:-}" in
  install) exec /usr/bin/bootctl "$@" --all-architectures --install-source=image --variables=no ;;
  --help|--version) exec /usr/bin/bootctl "$@" ;;
  *) echo "Unexpected bootctl invocation; refusing" >&2; exit 64 ;;
esac
EOF_BOOTCTL
    chmod 0755 "$WORK_DIR/native-bin/bootctl"
    (
      while sleep 60; do
        [ -r "/sys/class/block/${dev##*/}/stat" ] || exit 0
        awk '{printf "stage=native-card-progress read_sectors=%s written_sectors=%s in_flight=%s io_ms=%s\n",$3,$7,$9,$10}' "/sys/class/block/${dev##*/}/stat"
      done
    ) &
    NATIVE_MONITOR_PID=$!
    sudo timeout --kill-after=30s 120m nice -n 10 ionice -c2 -n5 podman run --rm --pull=never --arch arm64 --privileged --pid=host --ipc=host \
      --security-opt label=type:unconfined_t \
      -v /var/lib/containers:/var/lib/containers -v "$TMPDIR:/var/tmp" \
      -v "$WORK_DIR/native-bin:/native-probe-bin:ro" -v "$MNT_DIR:/target" \
      -e PATH=/native-probe-bin:/usr/sbin:/usr/bin:/sbin:/bin -e TMPDIR=/var/tmp -e TOKIO_WORKER_THREADS=1 -e RAYON_NUM_THREADS=1 \
      --entrypoint /bin/sh "$NATIVE_ARM_REF" -ec '
        test "$(uname -m)" = aarch64
        test "$(command -v bootctl)" = /native-probe-bin/bootctl
        exec taskset -c 0 bootc install to-filesystem --source-imgref="$1" --target-imgref="$2" --composefs-backend --disable-selinux --bootloader=systemd --generic-image --root-mount-spec="" --skip-finalize /target
      ' native-flash "containers-storage:$RESOLVED_OS" "$TARGET_IMGREF"
    kill "$NATIVE_MONITOR_PID" 2>/dev/null || true
    wait "$NATIVE_MONITOR_PID" 2>/dev/null || true
    NATIVE_MONITOR_PID=""
    log "stage=native-arm64-bootc-amd64-install-pass"
  else
    sudo env TMPDIR="$TMPDIR" "${THROTTLE[@]}" podman run --rm "${TARGET_RUN_PLATFORM[@]}" --privileged --pid=host --ipc=host \
      --security-opt label=type:unconfined_t \
      -v /var/lib/containers:/var/lib/containers \
      -v "$TMPDIR:/var/tmp" \
      -e TMPDIR=/var/tmp \
      -e TOKIO_WORKER_THREADS=1 \
      -e RAYON_NUM_THREADS=1 \
      "${PRELOAD_ENV[@]}" \
      -v /dev:/dev \
      -v "$MNT_DIR:/target" \
      "$RESOLVED_OS" \
      taskset -c 0 bootc install to-filesystem \
        --source-imgref="containers-storage:${RESOLVED_OS}" \
        --target-imgref="${TARGET_IMGREF}" \
        --composefs-backend \
        --disable-selinux \
        --bootloader=systemd \
        --root-mount-spec="" \
        --skip-finalize \
        /target
  fi

  entry="$(sudo find "$MNT_DIR/boot" -type f -path '*/loader/entries/*.conf' | head -n1 || true)"
  [ -n "$entry" ] || die "No BLS entry created under $MNT_DIR/boot/loader/entries"
  sudo cat "$entry"
  uki_rel="$(sudo awk '$1 == "uki" || $1 == "efi" {sub(/^(uki|efi)[[:space:]]+/, ""); print}' "$entry" | head -n1 || true)"
  [ -n "$uki_rel" ] || die "No uki/efi path found in $entry"
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    [[ "$uki_rel" == /EFI/* && "$uki_rel" != *..* ]] || die "Unexpected signed UKI path"
    sudo test ! -e "$MNT_DIR/boot/EFI/BOOT/BOOTAA64.EFI" || die "Unexpected ARM64 EFI fallback"
  fi

  log "Verifying installed ESP loaders & UKI match target architecture ($TARGET_UNAME_M / PE Machine $EXPECTED_PE_MACHINE_HEX)"
  verify_esp_loader_arch "$MNT_DIR/boot" "$board_name" "$MNT_DIR/boot${uki_rel}"

  installed_cmdline="$(python3 scripts/extract_uki_cmdline.py "$MNT_DIR/boot${uki_rel}" | tr -d '\0\r\n' || true)"
  echo "Installed UKI cmdline: $installed_cmdline"
  cd_digest="$(printf '%s' "$installed_cmdline" | grep -oE 'composefs(\.digest=v[12]-sha(256|512)-[0-9]+:|=)\??[0-9a-f]{64,128}' | head -1 | sed -E 's/^.*[:=]\??//' || true)"
  [ -n "$cd_digest" ] || die "Could not extract composefs digest from installed UKI/BLS entry"
  echo "Verified installed composefs digest: $cd_digest"

  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    sudo python3 -c 'import configparser,pathlib,sys; root=pathlib.Path(sys.argv[1]); a=list((root/"state/deploy").glob("*/*.origin")); assert len(a)==1,a; assert a[0].parent.name==sys.argv[4]; c=configparser.ConfigParser(); c.read(a[0]); assert c["image"]["manifest_digest"]==sys.argv[2]; assert any(v.endswith("docker://"+sys.argv[3]) or v.endswith("registry:"+sys.argv[3]) or v.endswith(":"+sys.argv[3]) for v in c["origin"].values()); print("stage=native-cross-origin-verified",c["image"]["manifest_digest"],sys.argv[3])' "$MNT_DIR" "${NATIVE_AMD_REF##*@}" "$TARGET_IMGREF" "$cd_digest"
  fi

  sudo mkdir -p "$MNT_DIR/boot/EFI/yubiOS/secureboot" "$MNT_DIR/boot/EFI/yubiOS/keys" "$MNT_DIR/boot/EFI/yubiOS/firmware"
  # CI db certificate (public) for sbverify of the CI-signed loaders, read straight from the
  # image. The CI private key is never read, copied or needed here.
  CI_DB_CRT="$WORK_DIR/ci-db.crt"
  # shellcheck disable=SC2024  # $WORK_DIR is owned by the invoking user; only podman needs root
  sudo podman run --rm "${TARGET_RUN_PLATFORM[@]}" --entrypoint /bin/cat "$RESOLVED_OS" /usr/lib/yubiOS/secureboot/db.crt > "$CI_DB_CRT" \
    || die "image has no /usr/lib/yubiOS/secureboot/db.crt to verify the CI-signed loaders"
  openssl x509 -in "$CI_DB_CRT" -noout -subject -fingerprint -sha256 \
    || die "image /usr/lib/yubiOS/secureboot/db.crt is not a PEM X.509 certificate"
  if [ "$SB_KEY_STAGING" = "ci" ]; then
    sudo podman run --rm "${TARGET_RUN_PLATFORM[@]}" --entrypoint /bin/sh "$RESOLVED_OS" -c 'if [ -d /usr/lib/yubiOS/secureboot ]; then tar -C /usr/lib/yubiOS/secureboot --exclude="*.key" -cf - .; fi' \
      | sudo tar -C "$MNT_DIR/boot/EFI/yubiOS/secureboot" --no-same-owner --no-same-permissions -xf -
    sudo rm -f "$MNT_DIR/boot/EFI/yubiOS/secureboot/"*.key 2>/dev/null || true
    sudo cp -f "$MNT_DIR/boot/EFI/yubiOS/secureboot/"* "$MNT_DIR/boot/EFI/yubiOS/keys/"
    sudo test -s "$MNT_DIR/boot/EFI/yubiOS/secureboot/PK.auth" || die "PK.auth missing on ESP"
    sudo test -s "$MNT_DIR/boot/EFI/yubiOS/secureboot/PK_null.auth" || die "PK_null.auth missing on ESP"
    sudo test -s "$MNT_DIR/boot/EFI/yubiOS/keys/PK_null.auth" || die "keys/PK_null.auth missing on ESP"
  else
    log "owner-setup-mode: staging no Secure Boot variables; first boot stays in SetupMode=1 and enrolls from the owner's PIV slot 9a"
    # bootc may carry the image's /boot/EFI/yubiOS copies onto the ESP: remove every variable payload.
    while IFS= read -r -d '' stale; do
      echo "owner-setup-mode: removing $stale"
      sudo rm -f "$stale"
    done < <(sudo find "$MNT_DIR/boot/EFI/yubiOS" -type f \( -name '*.auth' -o -name '*.esl' -o -name '*.key' -o -name '*.crt' -o -name '*.cer' \) -print0)
    if sudo find "$MNT_DIR/boot/EFI/yubiOS" -type f \( -name '*.auth' -o -name '*.esl' -o -name '*.key' \) | grep -q .; then
      die "owner-setup-mode: Secure Boot key material is still present on the ESP"
    fi
    # bootctl install (run by bootc install) always creates an empty loader/keys/ (systemd
    # bootctl-install.c esp_subdirs). systemd-boot only auto-enrolls from loader/keys/<name>/,
    # so an empty directory is inert, but owner-setup-mode media ships without it.
    if sudo test -d "$MNT_DIR/boot/loader/keys"; then
      if sudo find "$MNT_DIR/boot/loader/keys" -mindepth 1 | grep -q .; then
        die "owner-setup-mode: ESP loader/keys/ carries systemd-boot auto-enroll content"
      fi
      echo "owner-setup-mode: removing empty $MNT_DIR/boot/loader/keys (created by bootctl install)"
      sudo rmdir "$MNT_DIR/boot/loader/keys"
    fi
    printf 'owner-setup-mode\n' | sudo tee "$MNT_DIR/boot/EFI/yubiOS/KEY_STAGING" >/dev/null
  fi

  # systemd-boot drivers (EFI/systemd/drivers/*<arch>.efi): yubios-ima-mokvar installs the
  # LINUX_EFI_MOK_VARIABLE_TABLE that puts the IMA CA into .machine. bootc install does not copy
  # them. U2F/HSM signing: take the unsigned CA-patched copy so the owner signature is the only one;
  # otherwise take the CI-signed copy (verified below with every other ESP binary).
  sdboot_arch="${EXPECTED_SDBOOT_LOADER##*systemd-boot}"
  sdboot_arch="${sdboot_arch%.efi}"
  sudo mkdir -p "$MNT_DIR/boot/EFI/systemd/drivers"
  if [ "$SIGN_WITH_U2F_HSM" = "true" ]; then
    drv_src_dir=/usr/lib/yubiOS/ima
  else
    drv_src_dir=/usr/lib/systemd/boot/efi/drivers
  fi
  # shellcheck disable=SC2016  # expanded inside the container shell
  sudo podman run --rm "${TARGET_RUN_PLATFORM[@]}" --entrypoint /bin/sh -e DRV_DIR="$drv_src_dir" "$RESOLVED_OS" \
    -c 'cd "$DRV_DIR" 2>/dev/null && set -- yubios-ima-mokvar-*.efi* && [ -f "$1" ] && tar -cf - "$@" || true' \
    | sudo tar -C "$MNT_DIR/boot/EFI/systemd/drivers" --no-same-owner --no-same-permissions -xf - || true
  for drv_patched in "$MNT_DIR"/boot/EFI/systemd/drivers/*.efi.patched; do
    [ -e "$drv_patched" ] || continue
    sudo mv -f "$drv_patched" "${drv_patched%.patched}"
  done
  sudo rm -f "$MNT_DIR"/boot/EFI/systemd/drivers/*.efi.tmpl
  if sudo test -s "$MNT_DIR/boot/EFI/systemd/drivers/yubios-ima-mokvar-${sdboot_arch}.efi"; then
    log "Staged systemd-boot driver EFI/systemd/drivers/yubios-ima-mokvar-${sdboot_arch}.efi"
  else
    log "WARNING: image ships no yubios-ima-mokvar-${sdboot_arch}.efi; signed IMA policy will be skipped at boot (99yubios-ima guard)"
  fi

  if [ -f "$fw_bin" ]; then
    sudo cp -f "$fw_bin" "$MNT_DIR/boot/u-boot-rockchip.bin"
    sudo cp -f "$fw_bin" "$MNT_DIR/boot/EFI/yubiOS/firmware/u-boot-rockchip.bin"
  fi
  if [ -f "$FW_DIR/$board_name/u-boot-rockchip-spi.bin" ]; then
    sudo cp -f "$FW_DIR/$board_name/u-boot-rockchip-spi.bin" "$MNT_DIR/boot/u-boot-rockchip-spi.bin"
    sudo cp -f "$FW_DIR/$board_name/u-boot-rockchip-spi.bin" "$MNT_DIR/boot/EFI/yubiOS/firmware/u-boot-rockchip-spi.bin"
  fi

  if [ "$SIGN_WITH_U2F_HSM" = "true" ]; then
    log "Signing installed EFI loaders & UKIs on $p1 (mode=$SIGN_MODE, SIGNKEY=$SIGNKEY)"
    sudo cp -f "$KEY_DIR"/*.auth "$KEY_DIR"/*.crt "$KEY_DIR"/*.cer "$KEY_DIR"/*.esl "$MNT_DIR/boot/EFI/yubiOS/secureboot/"
    sudo cp -f "$KEY_DIR"/*.auth "$KEY_DIR"/*.crt "$KEY_DIR"/*.cer "$KEY_DIR"/*.esl "$MNT_DIR/boot/EFI/yubiOS/keys/"
    while IFS= read -r -d '' efi_file; do
      echo "Signing $efi_file..."
      sign_efi_binary "$efi_file"
    done < <(sudo find "$MNT_DIR/boot/EFI" -type f \( -iname '*.efi' \) -print0)
  else
    log "Verifying CI-signed EFI loaders & UKIs on $p1 against the image db.crt ($CI_DB_CRT)"
    while IFS= read -r -d '' efi_file; do
      echo "Verifying CI signature on $efi_file..."
      sudo sbverify --cert "$CI_DB_CRT" "$efi_file"
    done < <(sudo find "$MNT_DIR/boot/EFI" -type f \( -iname '*.efi' \) -print0)
  fi

  bls_name="$(basename "$entry")"
  bls_content="$(sudo cat "$entry")"
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    sudo timeout 120s sync -f "$MNT_DIR/boot"
    sudo timeout 120s sync -f "$MNT_DIR"
    sudo sha256sum "$MNT_DIR/boot/$EXPECTED_EFI_BOOT_LOADER" "$MNT_DIR/boot/$EXPECTED_SDBOOT_LOADER" "$MNT_DIR/boot$uki_rel" | tee "$WORK_DIR/efi.sha256" >/dev/null
  else
    sudo sync
  fi
  sudo umount "$MNT_DIR/boot"
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    sudo mount -o ro "$p1" "$MNT_DIR/boot"
    sudo sha256sum -c "$WORK_DIR/efi.sha256"
    verify_esp_loader_arch "$MNT_DIR/boot" "$board_name" "$MNT_DIR/boot$uki_rel"
    local readback_cert="$CI_DB_CRT"
    if [ "$SIGN_WITH_U2F_HSM" = "true" ]; then readback_cert="$KEY_DIR/db.crt"; fi
    sudo sbverify --cert "$readback_cert" "$MNT_DIR/boot/$EXPECTED_EFI_BOOT_LOADER"
    sudo sbverify --cert "$readback_cert" "$MNT_DIR/boot/$EXPECTED_SDBOOT_LOADER"
    sudo sbverify --cert "$CI_DB_CRT" "$MNT_DIR/boot$uki_rel"
    sudo umount "$MNT_DIR/boot"
    log "stage=native-cross-signed-x64-esp-readback-verified"
  fi
  sudo mkdir -p "$MNT_DIR/boot/loader.1/entries" "$MNT_DIR/boot/EFI" "$MNT_DIR/efi"
  if [ -f "$fw_bin" ]; then
    sudo cp -f "$fw_bin" "$MNT_DIR/boot/u-boot-rockchip.bin"
  fi
  if [ -f "$FW_DIR/$board_name/u-boot-rockchip-spi.bin" ]; then
    sudo cp -f "$FW_DIR/$board_name/u-boot-rockchip-spi.bin" "$MNT_DIR/boot/u-boot-rockchip-spi.bin"
  fi
  sudo ln -sfn loader.1 "$MNT_DIR/boot/loader"
  csum_short="$(printf '%s' "$cd_digest" | cut -c1-64)"
  bootcsum="81203731b9d52c596bd97690fadbbbc715d10055bd98f0599cc68550edf1b686"
  sudo mkdir -p "$MNT_DIR/ostree/repo/objects" "$MNT_DIR/ostree/repo/refs/heads" "$MNT_DIR/ostree/repo/refs/remotes" \
    "$MNT_DIR/ostree/repo/refs/mirrors" "$MNT_DIR/ostree/repo/state" "$MNT_DIR/ostree/repo/tmp/cache" \
    "$MNT_DIR/ostree/repo/extensions" "$MNT_DIR/ostree/deploy/default/var" \
    "$MNT_DIR/ostree/deploy/default/deploy/${csum_short}.0/etc" \
    "$MNT_DIR/ostree/deploy/default/deploy/${csum_short}.0/usr/lib" "$MNT_DIR/ostree/boot.1.1/default/${bootcsum}"
  sudo podman run --rm "${TARGET_RUN_PLATFORM[@]}" --entrypoint /bin/cat "$RESOLVED_OS" /usr/lib/os-release | sudo tee "$MNT_DIR/ostree/deploy/default/deploy/${csum_short}.0/usr/lib/os-release" "$MNT_DIR/ostree/deploy/default/deploy/${csum_short}.0/etc/os-release" >/dev/null || true
  sudo tee "$MNT_DIR/ostree/repo/config" >/dev/null <<'EOF_REPO'
[core]
repo_version=1
mode=bare

[sysroot]
bootloader=none

[ex-integrity]
composefs=true
EOF_REPO
  sudo tee "$MNT_DIR/ostree/deploy/default/deploy/${csum_short}.0.origin" >/dev/null <<EOF_ORIG
[origin]
refspec=yubios/latest
container-image-reference=ostree-unverified-registry:${OS_IMAGE}
EOF_ORIG
  sudo ln -sfn "../../../deploy/default/deploy/${csum_short}.0" "$MNT_DIR/ostree/boot.1.1/default/${bootcsum}/0"
  sudo ln -sfn boot.1.1 "$MNT_DIR/ostree/boot.1"
  {
    printf '%s\n' "$bls_content"
    printf 'options ostree=/ostree/boot.1/default/%s/0\n' "$bootcsum"
  } | sudo tee "$MNT_DIR/boot/loader.1/entries/$bls_name" >/dev/null
  sudo cp -f "$MNT_DIR/boot/loader.1/entries/$bls_name" "$MNT_DIR/boot/loader.1/entries/ostree-1.conf"
  if [ "$CROSS_AMD64_ACTIVE" = 1 ]; then
    sudo timeout 120s sync -f "$MNT_DIR"
    verify_native_external_store
  else
    sudo sync
  fi
  sudo umount "$MNT_DIR"

  if [ "$NEEDS_ROCKCHIP_SPL" = "0" ]; then
    lsblk -o NAME,SIZE,TYPE,PARTTYPE,FSTYPE,LABEL,UUID "$dev"
    log "PASS: $dev ($board_name) provisioned for ${TARGET_UNAME_M} UEFI Setup-Mode boot (DPS root GUID=${DPS_ROOT_PART_UUID}, loader=${EXPECTED_EFI_BOOT_LOADER})"
  else
    log "Writing $board_name u-boot-rockchip.bin directly at sector 64 of $dev"
    local bytes cnt want_sha got_sha
    bytes="$(stat -c '%s' "$fw_bin")"
    cnt=$(( (bytes + 511) / 512 ))
    want_sha="$(sha256sum "$fw_bin" | awk '{print $1}')"
    sudo "${THROTTLE[@]}" dd if="$fw_bin" of="$dev" bs=512 seek=64 conv=notrunc,fsync status=none
    got_sha="$(sudo dd if="$dev" bs=512 skip=64 count="$cnt" status=none | head -c "$bytes" | sha256sum | awk '{print $1}')"
    echo "SD card ($dev) sector-64 firmware sha256: want=$want_sha got=$got_sha"
    [ "$want_sha" = "$got_sha" ] || die "SD card sector-64 readback sha256 mismatch on $dev!"
    lsblk -o NAME,SIZE,TYPE,PARTTYPE,FSTYPE,LABEL,UUID "$dev"
    log "PASS: $dev ($board_name) provisioned directly and verified ($got_sha)"
  fi
}

provision_sd_directly "$SD_DEVICE" "$BOARD"

if { [ "$USE_RAM_CONTAINERS" = "1" ] || [ "$USE_BIND_CONTAINERS" = "1" ]; } && mountpoint -q /var/lib/containers; then
  sudo umount -l /var/lib/containers 2>/dev/null || true
fi
if [ -n "${PODMAN_LOOP:-}" ]; then
  sudo losetup --detach "$PODMAN_LOOP" 2>/dev/null || true
  PODMAN_LOOP=""
fi
if [ "$CROSS_AMD64_ACTIVE" = 0 ]; then sudo rm -f "$PODMAN_RAM_IMG"; fi

log "COMPLETE: flash-device-e2e ($BOARD -> $SD_DEVICE, key staging $SB_KEY_STAGING, channel $IMAGE_CHANNEL) finished successfully."
