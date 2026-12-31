#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# yubiOS Disk Encryption Enrollment (systemd-cryptenroll --fido2-device=auto)
#
# Hierarchy (ADR-003, ADR-012):
#   - Partition p3 (yubiOS-luks) sized to 100% of remaining free space on the BOOT disk after composefs (p2)
#   - LUKS2 container opened as 'crypt' (/dev/mapper/crypt)
#   - LVM2 Volume Group 'lvm' inside /dev/mapper/crypt:
#       * usr_a       : 1%VG  (/dev/lvm/usr_a, ext4 + fs-verity, /usr slot A 3-way overlay)
#       * usr_b       : 1%VG  (/dev/lvm/usr_b, ext4 + fs-verity, /usr slot B 3-way overlay)
#       * yubios-var  : 12%VG (/dev/lvm/yubios-var, ext4, bind-mounted by ab-etc-merge.sh onto
#                       /var/lib/yubiOS/oci and /var/lib/containers so OCI and podman storage
#                       live inside the encrypted VG instead of on p2)
#       * yubios-root : 84%VG (/dev/lvm/yubios-root, ext4, mounted at /var/home for systemd-homed)
#       * 2%VG        : left unallocated/empty at the end of the 'lvm' VG
#
# Disk scoping (fvf47): only the disk that backs the running deployment is ever
# inspected or modified (yubiOS_boot_disk in lib.sh). A LUKS volume on any other
# disk (e.g. the RockPro64 eMMC Ubuntu install, /dev/mmcblk2p3) is logged and
# ignored. An existing partition 3 on the boot disk that is not yubiOS-luks is
# never formatted.

set -euo pipefail

if [ "${EUID:-$(id -u)}" -ne 0 ] && [ "${YUBIOS_TEST_ALLOW_NONROOT:-0}" != 1 ]; then
  echo "[yubiOS] ERROR: Must run as root (use: sudo yubiOS-enroll-luks)" >&2
  exit 1
fi

# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

LIBEXEC="${YUBIOS_LIBEXEC_DIR:-/usr/lib/yubiOS}"
DEV="${YUBIOS_DEV_DIR:-/dev}"
CRYPT_DEV="$DEV/mapper/crypt"
LVM_ROOT_LV="$DEV/lvm/yubios-root"
LVM_VAR_LV="$DEV/lvm/yubios-var"
CRYPTTAB="${YUBIOS_CRYPTTAB:-/etc/crypttab}"
RUN_DIR="${YUBIOS_RUN_DIR:-/run/yubiOS}"
BOOTSTRAP_KEY="$RUN_DIR/luks-bootstrap.key"
LUKS_TYPE_GUID="ca7d7ccb-63ed-4c53-861c-1742536059cc"   # GPT "Linux LUKS" (not a DPS root type)

# Block-device test; the unit tests use plain files as stand-ins.
is_blk() {
  [ -b "$1" ] || { [ "${YUBIOS_TEST_FAKE_BLOCKDEVS:-0}" = 1 ] && [ -e "$1" ]; }
}

find_fido2_hidraw() {
  local dev vid
  # CTAP2 FIDO HID interface first (hidraw1 on a YubiKey; hidraw0 is the OTP keyboard).
  dev="$(fido2-token -L 2>/dev/null | sed -n 's/:.*//p' | head -n1 || true)"
  if [ -n "$dev" ]; then
    echo "$dev"
    return 0
  fi
  for dev in /sys/class/hidraw/hidraw*; do
    [ -e "$dev" ] || continue
    if grep -qi "1050" "$dev/device/uevent" 2>/dev/null; then
      echo "/dev/$(basename "$dev")"
      return 0
    fi
    vid="$(cat "$dev/device/../../idVendor" 2>/dev/null || true)"
    if [ "$vid" = "1050" ]; then
      echo "/dev/$(basename "$dev")"
      return 0
    fi
  done
  return 1
}

part_dev() {
  local disk="$1" pnum="$2"
  case "$disk" in
    *[0-9]) echo "${disk}p${pnum}" ;;
    *)      echo "${disk}${pnum}" ;;
  esac
}

# Backing device of an open dm-crypt mapping ("" when not open).
crypt_backing_dev() {
  cryptsetup status "$1" 2>/dev/null | sed -n 's/^[[:space:]]*device:[[:space:]]*//p' | head -n1
}

same_dev() {
  local a b
  a="$(readlink -f "$1" 2>/dev/null || echo "$1")"
  b="$(readlink -f "$2" 2>/dev/null || echo "$2")"
  [ "$a" = "$b" ]
}

# Open $1 as /dev/mapper/crypt (if needed) and require VG 'lvm' with yubios-root inside it.
open_and_verify_existing() {
  local luks="$1" backing pv_vg
  if [ ! -e "$CRYPT_DEV" ]; then
    echo "[yubiOS] Opening existing yubiOS LUKS2 $luks as /dev/mapper/crypt..." >&2
    if [ -f "$BOOTSTRAP_KEY" ]; then
      cryptsetup open --key-file="$BOOTSTRAP_KEY" "$luks" crypt >&2
    else
      systemd-cryptsetup attach crypt "$luks" - fido2-device=auto >&2 \
        || cryptsetup open "$luks" crypt >&2
    fi
  fi
  if [ ! -e "$CRYPT_DEV" ]; then
    echo "[yubiOS] ERROR: could not open $luks as /dev/mapper/crypt." >&2
    exit 1
  fi
  backing="$(crypt_backing_dev crypt)"
  if [ -n "$backing" ] && ! same_dev "$backing" "$luks"; then
    echo "[yubiOS] ERROR: /dev/mapper/crypt is backed by $backing, not the yubiOS LUKS2 $luks; refusing." >&2
    exit 1
  fi
  lvm vgchange -ay lvm >&2 2>/dev/null || true
  udevadm settle --timeout=10 >/dev/null 2>&1 || true
  pv_vg="$(lvm pvs --noheadings -o vg_name "$CRYPT_DEV" 2>/dev/null | tr -d '[:space:]' || true)"
  if [ "$pv_vg" != "lvm" ]; then
    echo "[yubiOS] ERROR: /dev/mapper/crypt holds VG '${pv_vg:-none}' (expected 'lvm'); refusing to continue." >&2
    exit 1
  fi
  if ! lvm vgs lvm >/dev/null 2>&1 || ! is_blk "$LVM_ROOT_LV"; then
    echo "[yubiOS] ERROR: VG 'lvm' or $LVM_ROOT_LV is missing inside /dev/mapper/crypt." >&2
    exit 1
  fi
}

ensure_luks_partition() {
  local disk existing dev top p_luks keyfile i

  disk="$(yubiOS_boot_disk)" || {
    echo "[yubiOS] ERROR: Cannot determine the boot disk for crypt > lvm provisioning; refusing to guess." >&2
    exit 1
  }
  if [ -z "$disk" ] || ! is_blk "$disk"; then
    echo "[yubiOS] ERROR: Boot disk '${disk:-?}' is not a block device; refusing." >&2
    exit 1
  fi

  # Log (never use) LUKS volumes that live on other disks.
  while IFS= read -r dev; do
    [ -n "$dev" ] || continue
    top="$(yubiOS_top_disk "$dev" || true)"
    if [ "${top:-?}" != "$(basename "$disk")" ]; then
      echo "[yubiOS] Ignoring foreign LUKS $dev (not on boot disk $disk)" >&2
    fi
  done < <(blkid -t TYPE=crypto_LUKS -o device 2>/dev/null || true)

  existing="$(detect_luks2_partition "$disk" || true)"
  if [ -n "$existing" ]; then
    open_and_verify_existing "$existing"
    echo "$existing"
    return 0
  fi

  p_luks="$(part_dev "$disk" 3)"
  if is_blk "$p_luks"; then
    echo "[yubiOS] ERROR: Refusing to overwrite existing non-yubiOS partition $p_luks on boot disk $disk" >&2
    echo "[yubiOS]        (it is not crypto_LUKS labelled yubiOS-luks). Re-flash the card or remove it manually." >&2
    exit 1
  fi
  if [ -e "$CRYPT_DEV" ]; then
    echo "[yubiOS] ERROR: /dev/mapper/crypt is already open on $(crypt_backing_dev crypt || echo '?'), but the boot disk has no yubiOS-luks partition; refusing." >&2
    exit 1
  fi

  echo "[yubiOS] Creating crypt partition ($p_luks, GPT type Linux LUKS) sized to 100% of remaining free space on $disk..." >&2
  printf 'type=%s, name="yubiOS-luks"\n' "$LUKS_TYPE_GUID" | sfdisk --append --no-reread --force "$disk" >&2
  partx -u "$disk" >&2 2>/dev/null || partprobe "$disk" >&2 2>/dev/null || true
  udevadm settle --timeout=10 >/dev/null 2>&1 || true
  for i in $(seq 1 10); do
    is_blk "$p_luks" && break
    sleep 1
    : "$i"
  done
  if ! is_blk "$p_luks"; then
    echo "[yubiOS] ERROR: Failed to create partition $p_luks on $disk" >&2
    exit 1
  fi
  wipefs -a "$p_luks" >&2 2>/dev/null || true

  mkdir -p "$RUN_DIR"
  keyfile="$BOOTSTRAP_KEY"
  dd if=/dev/urandom of="$keyfile" bs=64 count=1 status=none
  chmod 0400 "$keyfile"

  echo "[yubiOS] Formatting $p_luks as LUKS2 and opening as /dev/mapper/crypt..." >&2
  cryptsetup luksFormat --batch-mode --type luks2 --label yubiOS-luks "$p_luks" "$keyfile" >&2
  cryptsetup open --key-file="$keyfile" "$p_luks" crypt >&2

  echo "[yubiOS] Creating LVM2 volume group 'lvm' inside /dev/mapper/crypt..." >&2
  lvm pvcreate -ff -y "$CRYPT_DEV" >&2
  lvm vgcreate -y lvm "$CRYPT_DEV" >&2

  echo "[yubiOS] Creating LVM logical volumes inside 'lvm': usr_a (1%VG), usr_b (1%VG), yubios-var (12%VG), yubios-root (84%VG), leaving 2%VG empty at end..." >&2
  # -Wy -Zy: wipe stale signatures and zero the first 4 KiB of each new LV, so a
  # re-enrollment never finds an old superblock and -y never stops on a prompt.
  lvm lvcreate -Wy -Zy -y -l 1%VG -n usr_a lvm >&2
  lvm lvcreate -Wy -Zy -y -l 1%VG -n usr_b lvm >&2
  lvm lvcreate -Wy -Zy -y -l 12%VG -n yubios-var lvm >&2
  lvm lvcreate -Wy -Zy -y -l 84%VG -n yubios-root lvm >&2
  lvm vgchange -ay lvm >&2
  udevadm settle --timeout=10 >/dev/null 2>&1 || true

  echo "[yubiOS] Formatting /dev/lvm/usr_a and /dev/lvm/usr_b (ext4 + fs-verity)..." >&2
  # NOTE: never pass assume_storage_prezeroed / lazy_journal_init here. These LVs sit on
  # dm-crypt: sectors that were never written decrypt to pseudo-random bytes, not zeros, so
  # mke2fs would flag garbage inode tables as EXT4_BG_INODE_ZEROED (verified with dumpe2fs on a
  # random-backed image: 8/9 groups marked ITABLE_ZEROED over non-zero itables).
  mkfs.ext4 -F -O verity,^has_journal -E nodiscard,lazy_itable_init=1 -L yubiOS_usr_a "$DEV/lvm/usr_a" >&2
  mkfs.ext4 -F -O verity,^has_journal -E nodiscard,lazy_itable_init=1 -L yubiOS_usr_b "$DEV/lvm/usr_b" >&2

  mkdir -p "$RUN_DIR/usr-a-init" "$RUN_DIR/usr-b-init"
  mount "$DEV/lvm/usr_a" "$RUN_DIR/usr-a-init" >&2
  mkdir -p "$RUN_DIR/usr-a-init/upper" "$RUN_DIR/usr-a-init/lower" "$RUN_DIR/usr-a-init/work"
  umount "$RUN_DIR/usr-a-init" >&2

  mount "$DEV/lvm/usr_b" "$RUN_DIR/usr-b-init" >&2
  mkdir -p "$RUN_DIR/usr-b-init/upper" "$RUN_DIR/usr-b-init/lower" "$RUN_DIR/usr-b-init/work"
  umount "$RUN_DIR/usr-b-init" >&2
  rmdir "$RUN_DIR/usr-a-init" "$RUN_DIR/usr-b-init" 2>/dev/null || true

  echo "[yubiOS] Formatting /dev/lvm/yubios-root (ext4)..." >&2
  # 64 MiB journal is zeroed synchronously (seconds, not the 1 GiB default); inode tables stay
  # lazily initialised and are flagged honestly (not "zeroed"), and /var/home is mounted with
  # noinit_itable by ab-etc-merge.sh / enroll-homed.sh so ext4lazyinit never competes with
  # systemd-homework I/O on the SD card.
  mkfs.ext4 -F -J size=64 -E nodiscard,lazy_itable_init=1 -L yubios-root "$LVM_ROOT_LV" >&2

  echo "[yubiOS] Formatting /dev/lvm/yubios-var (ext4, OCI and podman storage)..." >&2
  # Same journal and lazy inode table policy as yubios-root, with a 1% root reserve.
  mkfs.ext4 -F -J size=64 -m 1 -E nodiscard,lazy_itable_init=1 -L yubios-var "$LVM_VAR_LV" >&2

  echo "$p_luks"
}

# Refuse any LUKS device that is not the labelled yubiOS-luks partition on the boot disk.
verify_luks_dev_scope() {
  local luks="$1" disk top label
  disk="$(yubiOS_boot_disk)" || { echo "[yubiOS] ERROR: cannot resolve the boot disk; refusing to enroll $luks." >&2; exit 1; }
  top="$(yubiOS_top_disk "$luks" || true)"
  if [ "${top:-?}" != "$(basename "$disk")" ]; then
    echo "[yubiOS] ERROR: $luks is on /dev/${top:-?}, not on the boot disk $disk; refusing to enroll a foreign LUKS volume." >&2
    exit 1
  fi
  label="$(blkid -s LABEL -o value "$luks" 2>/dev/null || true)"
  if [ "$label" != "yubiOS-luks" ]; then
    echo "[yubiOS] ERROR: $luks has LUKS label '${label:-none}', expected 'yubiOS-luks'; refusing." >&2
    exit 1
  fi
}

# /var/home must now be the yubios-root LV inside /dev/mapper/crypt.
home_on_lvm() {
  local src
  src="$(findmnt -nvo SOURCE /var/home 2>/dev/null | head -n1 || true)"
  case "$src" in
    /dev/mapper/lvm-yubios--root|/dev/lvm/yubios-root) return 0 ;;
    "") return 1 ;;
  esac
  same_dev "$src" "$LVM_ROOT_LV"
}

echo "[yubiOS] Waiting for U2F/HSM FIDO2 interface..."
for _ in $(seq 1 30); do
  if FIDO2_DEV="$(find_fido2_hidraw)"; then
    break
  fi
  sleep 1
done

if [ -z "${FIDO2_DEV:-}" ]; then
  if fido2-token -L 2>/dev/null | grep -q .; then
    FIDO2_DEV="auto"
  else
    echo "[yubiOS] ERROR: No U2F/HSM FIDO2 hidraw device detected." >&2
    exit 1
  fi
fi
echo "[yubiOS] Using FIDO2 device: $FIDO2_DEV"

# Test hook (tests/unit/test-enroll-luks.bats): resolve/provision the partition only.
if [ "${YUBIOS_ENROLL_LUKS_PHASE:-}" = "ensure-only" ]; then
  LUKS_DEV="${1:-$(ensure_luks_partition)}"
  verify_luks_dev_scope "$LUKS_DEV"
  echo "[yubiOS] LUKS2 partition: $LUKS_DEV"
  exit 0
fi

LUKS_DEV="${1:-$(ensure_luks_partition)}"
verify_luks_dev_scope "$LUKS_DEV"
echo "[yubiOS] LUKS2 partition: $LUKS_DEV"
echo ""
echo "Enrolling U2F/HSM FIDO2 (PIN + touch) and generating offline recovery key for $LUKS_DEV..."
read -r -p "Continue with FIDO2 enrollment? [Y/n]: " confirm
if [[ "${confirm:-Y}" =~ ^[Nn]$ ]]; then
  echo "Aborted."
  exit 1
fi

KEYFILE_ARG=()
if [ -f "$BOOTSTRAP_KEY" ]; then
  KEYFILE_ARG=(--unlock-key-file="$BOOTSTRAP_KEY")
fi

if ! cryptsetup luksDump "$LUKS_DEV" 2>/dev/null | grep -q "systemd-recovery"; then
  echo "[yubiOS] Generating offline recovery key (store this offline on paper per ADR-003):"
  # OMN-209: production images show the key on the local display only (PTY mux).
  yubiOS_secret_mode on
  systemd-cryptenroll "${KEYFILE_ARG[@]}" --recovery-key "$LUKS_DEV"
  read -r -p "Press Enter once the recovery key is written down (the screen is cleared next)..." _ || true
  yubiOS_secret_mode off
fi

echo ""
echo "[yubiOS] Enrolling FIDO2 (enter FIDO2 PIN and touch U2F/HSM when prompted)..."
systemd-cryptenroll "${KEYFILE_ARG[@]}"   --fido2-device=auto   --fido2-with-client-pin=yes   --fido2-with-user-presence=yes   "$LUKS_DEV"

if [ -f "$BOOTSTRAP_KEY" ]; then
  systemd-cryptenroll --wipe-slot=0 "$LUKS_DEV" 2>/dev/null || true
  rm -f "$BOOTSTRAP_KEY"
fi

# Re-check right before persisting the UUID: crypttab must only ever name the
# yubiOS-luks partition on the boot disk.
verify_luks_dev_scope "$LUKS_DEV"
LUKS_UUID="$(blkid -s UUID -o value "$LUKS_DEV")"
if [ -z "$LUKS_UUID" ]; then
  echo "[yubiOS] ERROR: no UUID on $LUKS_DEV." >&2
  exit 1
fi
echo "[yubiOS] Updating /etc/crypttab for boot-time FIDO2 unlock (/dev/mapper/crypt)..."
touch "$CRYPTTAB"
sed -i '/^crypt[[:space:]]/d; /^yubios-root[[:space:]]/d' "$CRYPTTAB"
echo "crypt UUID=${LUKS_UUID} none fido2-device=auto,fido2-with-client-pin=yes,fido2-with-user-presence=yes,discard" >> "$CRYPTTAB"

# Let yubiOS-lvm-usr-overlay.service own the overlay/LV mounts so its ExecStop
# unmounts and deactivates them cleanly on the next shutdown (fvf46 reboot 1).
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload >/dev/null 2>&1 || true
  systemctl start yubiOS-lvm-usr-overlay.service
else
  "$LIBEXEC/ab-etc-merge.sh"
fi
if [ -x "$LIBEXEC/ostree-composefs-sync.sh" ]; then
  "$LIBEXEC/ostree-composefs-sync.sh" --boot-sync || true
fi

if ! lvm vgs lvm >/dev/null 2>&1 || ! home_on_lvm; then
  echo "[yubiOS] ERROR: /var/home is not mounted from /dev/lvm/yubios-root after enrollment; not marking LUKS enrolled." >&2
  exit 1
fi

mkdir -p "$YUBIOS_STATE_DIR"
install -m 0644 /dev/null "$YUBIOS_STATE_DIR/.luks-enrolled"
echo ""
echo "FIDO2 disk encryption enrolled on $LUKS_DEV: crypt > lvm > (usr_a 1%, usr_b 1% -> /usr 3-way overlay, yubios-var 12%, yubios-root 84%, 2% empty)."
echo "On next boot: systemd-cryptsetup will prompt for your FIDO2 PIN and U2F/HSM touch."
