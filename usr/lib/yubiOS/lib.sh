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
  # grep without -q reads the whole listing: under `set -o pipefail` an early grep -q
  # exit can SIGPIPE fido2-token and make a present key look absent.
  while ! fido2-token -L 2>/dev/null | grep /dev/hidraw >/dev/null; do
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

# ── OMN-208/209/210/212 helpers: UART milestones, efivars, signer selection ──

# One greppable milestone line: stdout (journal+console under systemd, the PTY mux
# during the wizard) and, when writable, the kernel log at <5> so it reaches the
# UART even with `quiet`. YUBIOS_NO_KMSG=1 keeps unit tests off /dev/kmsg.
yubiOS_milestone() {
  local m="[yubiOS] $*"
  printf '%s\n' "$m"
  if [[ "${YUBIOS_NO_KMSG:-0}" != 1 && -w "${YUBIOS_KMSG:-/dev/kmsg}" ]]; then
    printf '<5>%s\n' "$m" > "${YUBIOS_KMSG:-/dev/kmsg}" 2>/dev/null || true
  fi
  return 0
}

# efivarfs files carry a 4-byte attribute header before the variable data.
yubiOS_efivar_u8() { [[ -r "$1" ]] || return 1; od -An -t u1 -j4 -N1 "$1" 2>/dev/null | tr -d ' \n'; }
yubiOS_efivar_sha256() { [[ -r "$1" ]] || return 1; tail -c +5 "$1" | sha256sum | awk '{print $1}'; }
yubiOS_efivar_hex() { [[ -r "$1" ]] || return 1; tail -c +5 "$1" | od -An -tx1 -v | tr -d ' \n'; }

# sha256 of a public key's DER encoding. Prints nothing (and fails) when the key
# cannot be parsed, so an unreadable key never "matches" another unreadable key.
_yubiOS_der_fpr() {
  local hex
  hex="$(od -An -tx1 -v | tr -d ' \n')"
  [[ -n "$hex" ]] || return 1
  printf '%s' "$hex" | sha256sum | awk '{print $1}'
}
_yubiOS_pub_fpr_pem() {
  [[ -s "$1" ]] || return 1
  openssl pkey -pubin -in "$1" -outform DER 2>/dev/null | _yubiOS_der_fpr
}
_yubiOS_pub_fpr_crt() {
  local pub
  [[ -s "$1" ]] || return 1
  pub="$(openssl x509 -in "$1" -noout -pubkey 2>/dev/null)" || return 1
  [[ -n "$pub" ]] || return 1
  printf '%s\n' "$pub" | openssl pkey -pubin -outform DER 2>/dev/null | _yubiOS_der_fpr
}

# Serials of the inserted YubiKeys, one per line (empty when ykman is missing).
yubiOS_yk_serials() {
  command -v ykman >/dev/null 2>&1 || return 0
  ykman list --serials 2>/dev/null | tr -cd '0-9\n' | sed '/^$/d' || true
}

# RFC 7512 URI for PIV slot 9a (ykcs11 id %01) on the YubiKey with serial $1.
# The ykcs11 token label is "YubiKey PIV #<serial>"; read it with pkcs11-tool when
# available so a renamed token still resolves.
_yubiOS_ykcs11_token_uri() {
  local s="$1" l=""
  if command -v pkcs11-tool >/dev/null 2>&1; then
    l="$(pkcs11-tool --module "${YUBIOS_PKCS11_LIB}" -L 2>/dev/null \
      | sed -n 's/^[[:space:]]*token label[[:space:]]*:[[:space:]]*//p' | grep -F "#$s" | head -n1 || true)"
  fi
  l="${l:-YubiKey PIV #$s}"
  l="$(printf '%s' "$l" | sed 's/[[:space:]]*$//')"
  l="${l// /%20}"
  l="${l//#/%23}"
  printf 'pkcs11:token=%s;id=%%01;type=private\n' "$l"
}

# Export PIV slot 9a public key of one YubiKey into $2. $1 = serial, or "" when
# exactly one key is inserted (plain `ykman piv keys export 9a`).
yubiOS_export_slot9a() {
  local serial="$1" out="$2"
  if [[ -n "$serial" ]]; then
    ykman --device "$serial" piv keys export 9a "$out" >/dev/null 2>&1
  else
    ykman piv keys export 9a "$out" >/dev/null 2>&1
  fi
}

# Generic signer picker: prints "<cert>\t<pkcs11-uri>\t<tag>\t<serial>" for the
# first inserted YubiKey whose slot 9a public key matches one of the candidate
# certificates ($2...). $1 is a scratch-dir parent. Always a FRESH export.
yubiOS_select_signer_for() {
  local parent="$1"; shift
  local t serials n x pem got c uri tag
  command -v ykman >/dev/null 2>&1 || return 1
  t="$(mktemp -d "${parent:-/tmp}/.yk-sel-XXXXXX" 2>/dev/null || mktemp -d)"
  serials="$(yubiOS_yk_serials)"
  n="$(printf '%s\n' "$serials" | grep -c . || true)"
  for x in ${serials:-single}; do
    pem="$t/$x.pem"
    if [[ "$n" -gt 1 ]]; then
      yubiOS_export_slot9a "$x" "$pem" || continue
      uri="$(_yubiOS_ykcs11_token_uri "$x")"
    else
      yubiOS_export_slot9a "" "$pem" || continue
      uri="${YUBIOS_SB_KEY_URI:-pkcs11:id=%01;type=private}"
    fi
    got="$(_yubiOS_pub_fpr_pem "$pem" || true)"
    [[ -n "$got" ]] || continue
    for c in "$@"; do
      [[ -f "$c" ]] || continue
      [[ "$(_yubiOS_pub_fpr_crt "$c" || true)" == "$got" ]] || continue
      tag="$(basename "$c" .crt)"
      printf '%s\t%s\t%s\t%s\n' "$c" "$uri" "$tag" "$([[ "$x" == single ]] && echo "" || echo "$x")"
      rm -rf "$t"
      return 0
    done
  done
  rm -rf "$t"
  return 1
}

# Pick the db certificate that matches an inserted YubiKey's slot 9a key:
# $1/db.crt (primary) or $1/db-backup.crt (OMN-210 backup key). Prints
# "<cert>\t<pkcs11-uri>\t<db|db-backup>". Never trusts a cached slot9a-pub.pem.
yubiOS_select_db_signer() {
  local kd="$1" sel
  sel="$(yubiOS_select_signer_for "$kd" "$kd/db.crt" "$kd/db-backup.crt")" || return 1
  printf '%s\n' "$sel" | cut -f1-3
}

# True only when the inserted (single) key's slot 9a public key and certificate $1
# can both be read and they differ. Unreadable keys are "unknown", not a mismatch.
yubiOS_slot9a_mismatch() {
  local t got want rc=1
  command -v ykman >/dev/null 2>&1 || return 1
  t="$(mktemp)"
  if yubiOS_export_slot9a "" "$t"; then
    got="$(_yubiOS_pub_fpr_pem "$t" || true)"
    want="$(_yubiOS_pub_fpr_crt "$1" || true)"
    [[ -n "$got" && -n "$want" && "$got" != "$want" ]] && rc=0
  fi
  rm -f "$t"
  return "$rc"
}

# True when the DER of certificate $1 appears inside efivar (or plain file) $2.
yubiOS_cert_in_efivar() {
  local d v
  d="$(openssl x509 -in "$1" -outform DER 2>/dev/null | od -An -tx1 -v | tr -d ' \n')"
  [[ -n "$d" ]] || return 1
  v="$(yubiOS_efivar_hex "$2")" || return 1
  [[ "$v" == *"$d"* ]]
}

# True when the DER of certificate $1 appears anywhere in file $2 (e.g. ESP db.auth).
yubiOS_cert_in_file() {
  local d v
  [[ -r "$2" ]] || return 1
  d="$(openssl x509 -in "$1" -outform DER 2>/dev/null | od -An -tx1 -v | tr -d ' \n')"
  [[ -n "$d" ]] || return 1
  v="$(od -An -tx1 -v "$2" | tr -d ' \n')"
  [[ "$v" == *"$d"* ]]
}

# :dev images ship root autologin on the serial getty and boot with plymouth off;
# :latest (production) does neither. YUBIOS_IMAGE_CHANNEL=dev|production forces it.
yubiOS_is_dev_image() {
  local root="${YUBIOS_IMAGE_ROOT:-}" cmdline="${YUBIOS_PROC_CMDLINE:-/proc/cmdline}" f
  case "${YUBIOS_IMAGE_CHANNEL:-}" in
    dev) return 0 ;;
    production) return 1 ;;
  esac
  [[ -e "$root/.yubios-dev-image" ]] && return 0
  [[ -e "$root/etc/systemd/system/serial-getty@ttyS2.service.d/autologin.conf" ]] && return 0
  for f in "$root"/usr/lib/systemd/system/serial-getty@.service.d/*.conf; do
    [[ -f "$f" ]] && grep -q -- '--autologin' "$f" 2>/dev/null && return 0
  done
  if [[ -r "$cmdline" ]] && tr ' ' '\n' < "$cmdline" | grep -qx 'plymouth.enable=0'; then
    return 0
  fi
  return 1
}

# Secret output around a recovery-key printout (OMN-209). The enroll.sh PTY mux
# sees the in-band marker (ordered with the key bytes) and the flag file; on
# production images it keeps the key off serial consoles, and on "off" it clears
# the local tty scrollback. Outside the mux, "off" clears the terminal directly.
yubiOS_secret_flag_path() { printf '%s\n' "${YUBIOS_MUX_SECRET_FLAG:-${YUBIOS_RUN_DIR:-/run/yubiOS}/mux-secret-mode}"; }
yubiOS_secret_mode() {
  local flag
  flag="$(yubiOS_secret_flag_path)"
  case "${1:-}" in
    on)
      mkdir -p "$(dirname "$flag")" 2>/dev/null || true
      : > "$flag" 2>/dev/null || true
      printf '\033]777;yubios-secret;on\007'
      ;;
    off)
      printf '\033]777;yubios-secret;off\007'
      rm -f "$flag" 2>/dev/null || true
      if [[ "${YUBIOS_MUX_ACTIVE:-0}" != 1 && -t 1 ]]; then
        printf '\033[H\033[2J\033[3J'
      fi
      ;;
  esac
  return 0
}
