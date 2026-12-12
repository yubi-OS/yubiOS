#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS shared library: detection, logging, gating functions

# SC2034: export so sourcing scripts can use these constants
export PATH="$PATH:/usr/lib/systemd:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
# YUBIOS_* overrides exist only so tests/unit/*.bats can run hermetically; the
# enrollment units never set them (and sudo's env_reset strips them).
export YUBIOS_STATE_DIR="${YUBIOS_STATE_DIR:-/var/lib/yubiOS}"
export YUBICOS_U2F_KEYS="${YUBIOS_U2F_KEYS_FILE:-${YUBICOS_U2F_KEYS:-/etc/yubico/u2f_keys}}"
export YUBIOS_PIV_SLOT="${YUBIOS_PIV_SLOT:-9a}"   # PIV Authentication slot 9a for Secure Boot (ADR-002)
export YUBIOS_PKCS11_LIB="${YUBIOS_PKCS11_LIB:-/usr/lib64/libykcs11.so}"
# systemd-boot / U-Boot EFI loader GUID (LoaderDevicePartUUID, Boot Loader Interface)
YUBIOS_LOADER_GUID="4a67b082-0a4c-41cf-b6c7-440b29bb8c4f"

yubiOS_log() { echo "[yubiOS] $*"; }
yubiOS_warn() { echo "[yubiOS WARN] $*" >&2; }
yubiOS_die() { echo "[yubiOS ERROR] $*" >&2; exit 1; }

# Detect first available FIDO2 device via libfido2
# Source: fido2-token -L lists hidraw paths
# Source: https://github.com/Yubico/libfido2
detect_fido2_device() {
  local dev
  dev=$(fido2-token -L 2>/dev/null | awk -F: 'NR==1{print $1}' | tr -d ' ')
  if [[ -z "$dev" ]]; then
    yubiOS_die "No FIDO2 device found. Plug in your U2F/HSM and try again."
  fi
  echo "$dev"
}

# Wait for U2F/HSM to appear on hidraw
wait_for_u2f_hsm() {
  yubiOS_log "Waiting for U2F/HSM... (plug it in now)"
  local attempts=0
  while ! fido2-token -L 2>/dev/null | grep -q /dev/hidraw; do
    sleep 1
    attempts=$((attempts+1))
    [[ $attempts -gt 30 ]] && yubiOS_die "Timed out waiting for U2F/HSM."
  done
  yubiOS_log "U2F/HSM detected."
}

# Verify pam-u2f version >= 1.3.1 (CVE-2025-23013 fix)
# Source: https://www.yubico.com/support/security-advisories/ysa-2025-01/
check_pam_u2f_version() {
  local ver=""
  if ! ver=$(rpm -q pam-u2f --queryformat '%{VERSION}' 2>/dev/null); then
    ver=""
  fi
  if [[ -z "$ver" ]]; then
    if ! ver=$(dpkg-query -W -f='${Version}' pam-u2f 2>/dev/null); then
      ver=""
    fi
  fi
  if [[ -z "$ver" ]] && command -v pamu2fcfg >/dev/null 2>&1; then
    ver=$(pamu2fcfg --version 2>/dev/null | awk '{print $NF; exit}')
  fi
  ver="${ver%%-*}"
  if [[ ! "$ver" =~ ^[0-9]+(\.[0-9]+)+$ ]]; then
    yubiOS_die "Cannot determine installed pam-u2f version (rpmdb/pamu2fcfg unavailable)."
  fi
  # Require >= 1.3.1
  if [[ "$(printf '%s\n%s\n' "1.3.1" "$ver" | sort -V | head -1)" != "1.3.1" ]]; then
    yubiOS_die "pam-u2f version $ver is < 1.3.1. Update before enrolling (CVE-2025-23013)."
  fi
}

# ── Boot-disk scoping (fvf47: never touch LUKS volumes on other disks) ────

# Print the top-level parent disk NAME (no /dev/ prefix) of a block device by
# walking lsblk PKNAME (partition -> disk, dm -> partition -> disk).
yubiOS_top_disk() {
  local dev="$1" cur pk name i
  [[ -n "$dev" ]] || return 1
  cur="$dev"
  name="$(lsblk -ndo NAME "$cur" 2>/dev/null | head -n1 | tr -d '[:space:]')"
  [[ -n "$name" ]] || name="$(basename "$cur")"
  for i in 1 2 3 4 5 6 7 8; do
    pk="$(lsblk -ndo PKNAME "$cur" 2>/dev/null | head -n1 | tr -d '[:space:]')"
    if [[ -z "$pk" ]]; then
      printf '%s\n' "$name"
      return 0
    fi
    name="$pk"
    cur="/dev/$pk"
    : "$i"
  done
  return 1
}

# Decode the systemd-boot/U-Boot LoaderDevicePartUUID efivar (4-byte attribute
# header, then a UTF-16LE GUID string) into a lowercase partition UUID.
yubiOS_loader_partuuid() {
  local efidir="${YUBIOS_EFIVARS_DIR:-/sys/firmware/efi/efivars}"
  local v="$efidir/LoaderDevicePartUUID-${YUBIOS_LOADER_GUID}"
  [[ -r "$v" ]] || return 1
  local pu
  pu="$(dd if="$v" bs=1 skip=4 2>/dev/null | tr -d '\0' | tr 'A-F' 'a-f' | tr -cd '0-9a-f-')"
  [[ -n "$pu" ]] || return 1
  printf '%s\n' "$pu"
}

# Print /dev/<disk> backing the running deployment. Fails closed (return 1)
# when it cannot be resolved or when the ESP the firmware booted from sits on a
# different disk than the root filesystem.
yubiOS_boot_disk() {
  local pk="" src m out
  if [[ -n "${YUBIOS_BOOT_DISK:-}" ]]; then
    out="$YUBIOS_BOOT_DISK"
    pk="$(basename "$YUBIOS_BOOT_DISK")"
  else
    for m in /sysroot /boot /var /; do
      src="$(findmnt -nvo SOURCE "$m" 2>/dev/null | head -n1 || true)"
      if [[ -n "$src" ]] && { [[ -b "$src" ]] || [[ "${YUBIOS_TEST_FAKE_BLOCKDEVS:-0}" == 1 && "$src" == /* ]]; }; then
        pk="$(yubiOS_top_disk "$src" || true)"
        [[ -n "$pk" ]] && break
      fi
    done
    if [[ -z "$pk" ]]; then
      echo "[yubiOS ERROR] Cannot resolve the boot disk from /sysroot, /boot, /var or /; refusing to guess." >&2
      return 1
    fi
    out="/dev/$pk"
  fi

  local pu esp_dev esp_pk
  if pu="$(yubiOS_loader_partuuid)"; then
    esp_dev="${YUBIOS_DEV_DIR:-/dev}/disk/by-partuuid/$pu"
    if [[ -e "$esp_dev" ]]; then
      esp_pk="$(yubiOS_top_disk "$esp_dev" || true)"
      if [[ -n "$esp_pk" && "$esp_pk" != "$pk" ]]; then
        echo "[yubiOS ERROR] ESP disk ($esp_pk) != root disk ($pk); refusing to pick a boot disk." >&2
        return 1
      fi
    fi
  fi
  printf '%s\n' "$out"
}

# Value of KEY="..." in one `lsblk -P` line (empty when absent).
_yubiOS_lsblk_field() {
  local key="$1" line="$2"
  printf '%s\n' "$line" | sed -n "s/^\(.* \)\{0,1\}${key}=\"\([^\"]*\)\".*/\2/p"
}

# Detect the yubiOS LUKS2 partition. Only partitions on the boot disk, of
# FSTYPE crypto_LUKS AND labelled yubiOS-luks (GPT PARTLABEL or LUKS label)
# qualify. Never scans other disks (fvf47: eMMC mmcblk2p3 Ubuntu LUKS).
# Usage: detect_luks2_partition [boot-disk]
detect_luks2_partition() {
  local disk="${1:-}" line name type fstype partlabel label
  if [[ -z "$disk" ]]; then
    disk="$(yubiOS_boot_disk)" || return 1
  fi
  [[ -n "$disk" ]] || return 1
  while IFS= read -r line; do
    [[ -n "$line" ]] || continue
    name="$(_yubiOS_lsblk_field NAME "$line")"
    type="$(_yubiOS_lsblk_field TYPE "$line")"
    fstype="$(_yubiOS_lsblk_field FSTYPE "$line")"
    partlabel="$(_yubiOS_lsblk_field PARTLABEL "$line")"
    label="$(_yubiOS_lsblk_field LABEL "$line")"
    if [[ "$type" == "part" && "$fstype" == "crypto_LUKS" ]] \
       && [[ "$partlabel" == "yubiOS-luks" || "$label" == "yubiOS-luks" ]]; then
      printf '%s\n' "$name"
      return 0
    fi
  done < <(lsblk -nP -p -o NAME,TYPE,FSTYPE,PARTLABEL,LABEL "$disk" 2>/dev/null || true)
  return 0
}

# Enforce CTAP 2.1 minimum PIN length (CTAP 2.1 minPinLength extension)
# U2F/HSM 5.4+ supports minPinLength; enforced locally as a policy gate.
# Source: CTAP 2.1 spec s7.2.3, https://fidoalliance.org/specs/fido-v2.1-ps-20210615/
check_fido2_pin_length() {
  local min_len="${1:-8}"
  local device
  device=$(detect_fido2_device)
  local info
  info=$(fido2-token -I "$device" 2>/dev/null || echo "")
  local current_len
  current_len=$(echo "$info" | awk '/minPinLength/{print $2}' | head -1)
  if [[ -n "$current_len" && "$current_len" -lt "$min_len" ]]; then
    yubiOS_die "FIDO2 PIN too short ($current_len < $min_len). Set a longer PIN: ykman fido access change-pin"
  fi
}

# ── PAM U2F authfile helpers ──────────────────────────────────────────────

# Short per-device tag: first 8 hex chars of /etc/machine-id, else "yubios".
yubiOS_host_tag() {
  local tag
  tag="$(cut -c1-8 "${YUBIOS_MACHINE_ID_FILE:-/etc/machine-id}" 2>/dev/null || true)"
  if [[ "$tag" =~ ^[0-9a-f]{8}$ ]]; then
    printf '%s\n' "$tag"
  else
    printf 'yubios\n'
  fi
}

# Atomically replace $2 with the content of $1 at mode $3, owned by root:root when run as root.
_yubiOS_install_atomic() {
  local tmp="$1" dst="$2" mode="$3"
  chmod "$mode" "$tmp"
  if [[ "$(id -u)" -eq 0 ]]; then
    chown 0:0 "$tmp"
  fi
  mv -f "$tmp" "$dst"
}

# Merge one credential into the authfile. $1 user, $2 either "user:cred" or
# ":cred" (pamu2fcfg -n). Every existing line of that user is folded into a
# single line (pam_u2f reads only the first matching line), so re-enrolling
# appends ":cred2" instead of a second, ignored "user:" line.
yubiOS_u2f_merge_credential() {
  local user="$1" cred="$2" file="${3:-$YUBICOS_U2F_KEYS}" tmp
  [[ -n "$user" && -n "$cred" ]] || { yubiOS_warn "empty user or credential"; return 1; }
  case "$cred" in
    "${user}:"?*) cred="${cred#"${user}"}" ;;
    :?*) ;;
    *) yubiOS_warn "unexpected pamu2fcfg output for $user"; return 1 ;;
  esac
  mkdir -p "$(dirname "$file")"
  [[ -e "$file" ]] || : > "$file"
  tmp="$(mktemp "$(dirname "$file")/.u2f_keys.XXXXXX")"
  awk -F: -v u="$user" -v add="$cred" '
    BEGIN { merged = "" ; seen = 0 }
    $1 == u && !/^#/ {
      rest = substr($0, length(u) + 1)
      if (!seen) { first = NR ; seen = 1 }
      merged = merged rest
      next
    }
    { lines[NR] = $0 }
    END {
      merged = merged add
      for (i = 1; i <= NR; i++) {
        if (seen && i == first) print u merged
        else if (i in lines) print lines[i]
      }
      if (!seen) print u merged
    }' "$file" > "$tmp"
  _yubiOS_install_atomic "$tmp" "$file" 0600
}

# Publish the non-secret list of PAM-U2F-enrolled users (one per line, sorted,
# unique) so unprivileged readers (GNOME System Trust panel) need not read the
# 0600 authfile.
yubiOS_sync_pam_u2f_marker() {
  local file="${1:-$YUBICOS_U2F_KEYS}" marker="${YUBIOS_STATE_DIR}/.pam-u2f-enrolled" tmp
  [[ -f "$file" ]] || return 0
  mkdir -p "$YUBIOS_STATE_DIR"
  tmp="$(mktemp "${YUBIOS_STATE_DIR}/.pam-u2f-enrolled.XXXXXX")"
  awk -F: '/^[^#[:space:]]/ && NF >= 2 && $2 != "" { print $1 }' "$file" | LC_ALL=C sort -u > "$tmp"
  _yubiOS_install_atomic "$tmp" "$marker" 0644
}

# True when the authfile already has a line for user $1.
yubiOS_u2f_has_user() {
  local file="${2:-$YUBICOS_U2F_KEYS}"
  [[ -f "$file" ]] && awk -F: -v u="$1" '$1 == u && !/^#/ {f = 1} END {exit !f}' "$file"
}

# Enroll one PAM U2F credential for a user (idempotent: re-enroll adds :cred2).
yubiOS_enroll_pam_credential() {
  local target_user="$1" line
  if yubiOS_u2f_has_user "$target_user"; then
    yubiOS_log "$target_user already has a PAM U2F credential; adding another to the same line."
    line="$(pamu2fcfg -n -o pam://yubiOS -i pam://yubiOS -N)"
  else
    line="$(pamu2fcfg -u "$target_user" -o pam://yubiOS -i pam://yubiOS -N)"
  fi
  yubiOS_u2f_merge_credential "$target_user" "$line" "$YUBICOS_U2F_KEYS"
  yubiOS_sync_pam_u2f_marker "$YUBICOS_U2F_KEYS"
}

# Multi-user PAM enrollment: add another user to /etc/yubico/u2f_keys
enroll_pam_user() {
  local target_user="${1:-}" line
  [[ -z "$target_user" ]] && yubiOS_die "Usage: enroll_pam_user <username>"
  yubiOS_log "Enrolling PAM U2F for $target_user (touch U2F/HSM twice)..."
  if yubiOS_u2f_has_user "$target_user"; then
    line="$(pamu2fcfg -n -o pam://yubiOS -i pam://yubiOS -N)"
  else
    line="$(pamu2fcfg -u "$target_user" -o pam://yubiOS -i pam://yubiOS -N)"
  fi
  yubiOS_u2f_merge_credential "$target_user" "$line" "$YUBICOS_U2F_KEYS"
  yubiOS_sync_pam_u2f_marker "$YUBICOS_U2F_KEYS"
  yubiOS_log "Done. Test: sudo -u $target_user whoami"
}
