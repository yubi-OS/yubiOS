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
# OMN-210: remember whether the CALLER set YUBIOS_PKCS11_LIB (CI SoftHSM, VM tests)
# before the default below fills it in; yubiOS_pkcs11_env honours only that value.
_YUBIOS_PKCS11_LIB_CALLER="${_YUBIOS_PKCS11_LIB_CALLER-${YUBIOS_PKCS11_LIB:-}}"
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

# ── OMN-210: PKCS#11 module and PIV slot 9a state machine ───────────────────

# Point the OpenSSL pkcs11-provider (PKCS11_PROVIDER_MODULE) and pkcs11 engine /
# pkcs11-tool (PKCS11_MODULE_PATH) at one module, so `-provider pkcs11` never falls
# back to p11-kit-proxy (fvf52: "Could not find or decode private key" plus
# "p11-kit: 'bound != NULL' not true at fixed1_C_CloseSession").
# Order: $1, a YUBIOS_PKCS11_LIB the caller set, a pre-set PKCS11_PROVIDER_MODULE /
# PKCS11_MODULE_PATH (CI SoftHSM keeps libsofthsm2.so; p11-kit-proxy is skipped),
# then the libykcs11 search list (YUBIOS_PKCS11_SEARCH overrides it for tests).
# Exports PKCS11_MODULE_PATH, PKCS11_PROVIDER_MODULE and YUBIOS_PKCS11_LIB.
# Returns 1 when nothing usable exists and the caller named no module.
yubiOS_pkcs11_env() {
  local mod="" c
  local -a cands=() search=()
  [[ -n "${1:-}" ]] && cands+=("$1")
  [[ -n "${_YUBIOS_PKCS11_LIB_CALLER:-}" ]] && cands+=("$_YUBIOS_PKCS11_LIB_CALLER")
  for c in "${PKCS11_PROVIDER_MODULE:-}" "${PKCS11_MODULE_PATH:-}"; do
    [[ -n "$c" ]] || continue
    case "$(basename "$c")" in p11-kit-proxy.so*|p11-kit-client.so*) continue ;; esac
    cands+=("$c")
  done
  if [[ -n "${YUBIOS_PKCS11_SEARCH:-}" ]]; then
    read -ra search <<< "$YUBIOS_PKCS11_SEARCH"
  else
    search=(/usr/lib64/libykcs11.so /usr/lib64/libykcs11.so.2 /usr/lib/libykcs11.so
      /usr/lib/aarch64-linux-gnu/libykcs11.so /usr/lib/aarch64-linux-gnu/libykcs11.so.2
      /usr/lib/x86_64-linux-gnu/libykcs11.so /usr/lib/x86_64-linux-gnu/libykcs11.so.2
      /usr/local/lib/libykcs11.so)
  fi
  cands+=(${search[@]+"${search[@]}"})
  for c in "${cands[@]}"; do
    if [[ -n "$c" && -e "$c" ]]; then mod="$c"; break; fi
  done
  # A module the caller named explicitly wins even when absent (hermetic tests).
  [[ -n "$mod" ]] || mod="${1:-${_YUBIOS_PKCS11_LIB_CALLER:-}}"
  [[ -n "$mod" ]] || return 1
  export PKCS11_MODULE_PATH="$mod"
  export PKCS11_PROVIDER_MODULE="$mod"
  export YUBIOS_PKCS11_LIB="$mod"
  return 0
}

# True when the active PKCS#11 module is SoftHSM (CI / VM token, no PIV applet).
yubiOS_pkcs11_is_softhsm() {
  case "$(basename "${PKCS11_PROVIDER_MODULE:-${YUBIOS_PKCS11_LIB:-}}")" in
    *softhsm*) return 0 ;;
  esac
  return 1
}

# ykman with an optional --device <serial> prefix ($1 = serial or "").
_yubiOS_ykman_dev() {
  local s="$1"; shift
  if [[ -n "$s" ]]; then ykman --device "$s" "$@"; else ykman "$@"; fi
}

# Public key PEM $1 is RSA-2048 (UEFI and the firmware ROTPK need RSA-2048).
_yubiOS_pub_is_rsa2048() {
  [[ -s "$1" ]] || return 1
  openssl pkey -pubin -in "$1" -noout -text 2>/dev/null | grep '(2048 bit)' >/dev/null
}

# Certificate $1 parses, carries an RSA-2048 key and, when self-issued, its
# signature verifies with its own public key (-check_ss_sig). A certificate
# minted against a stale public key fails here, because the real slot key signed it.
yubiOS_cert_selfsig_ok() {
  local c="$1" subj iss pub
  [[ -s "$c" ]] || return 1
  openssl x509 -in "$c" -noout >/dev/null 2>&1 || return 1
  pub="$(mktemp)"
  if ! openssl x509 -in "$c" -noout -pubkey > "$pub" 2>/dev/null; then rm -f "$pub"; return 1; fi
  if [[ -s "$pub" ]] && ! _yubiOS_pub_is_rsa2048 "$pub"; then rm -f "$pub"; return 1; fi
  rm -f "$pub"
  subj="$(openssl x509 -in "$c" -noout -subject -nameopt RFC2253 2>/dev/null | sed 's/^subject=[[:space:]]*//')"
  iss="$(openssl x509 -in "$c" -noout -issuer -nameopt RFC2253 2>/dev/null | sed 's/^issuer=[[:space:]]*//')"
  if [[ "$subj" == "$iss" ]]; then
    openssl verify -no_check_time -check_ss_sig -CAfile "$c" "$c" >/dev/null 2>&1 || return 1
  fi
  return 0
}

# Gate for a freshly minted certificate $1: yubiOS_cert_selfsig_ok, plus (when
# public key PEM $2 is given) the certificate key equals that key. An unreadable
# fingerprint on either side is not a mismatch; the self-signature check decides.
yubiOS_cert_gate() {
  local c="$1" want="${2:-}" a b
  yubiOS_cert_selfsig_ok "$c" || return 1
  if [[ -n "$want" && -s "$want" ]]; then
    a="$(_yubiOS_pub_fpr_crt "$c" || true)"
    b="$(_yubiOS_pub_fpr_pem "$want" || true)"
    if [[ -n "$a" && -n "$b" && "$a" != "$b" ]]; then return 1; fi
  fi
  return 0
}

# Slot 9a certificate of serial $1 ("" = the only key) exported to $2:
# prints present | missing | unreadable (ykman failed for another reason).
_yubiOS_slot9a_cert_fetch() {
  local s="$1" out="$2" msg rc=0
  rm -f "$out"
  msg="$(_yubiOS_ykman_dev "$s" piv certificates export 9a "$out" 2>&1)" || rc=$?
  if [[ "$rc" -eq 0 ]]; then
    [[ -s "$out" ]] && { echo present; return 0; }
    echo missing; return 0
  fi
  if printf '%s\n' "$msg" | grep -Eiq 'no certificate|certificate not found|is empty|no data'; then
    echo missing
  else
    echo unreadable
  fi
}

# True slot 9a public key of serial $1, never taken from the slot certificate.
# Writes PEM $2 and prints the source: metadata (fw >= 5.3, ykman piv keys info
# answers, so keys export reads GET METADATA) or attest (fw >= 4.3, on-device
# generated key). Prints "empty" when metadata says the slot holds no key and
# "alg:<ALG>" for a non RSA-2048 metadata algorithm. Returns 1 when unknown.
yubiOS_slot9a_true_pub() {
  local s="$1" out="$2" info="" alg="" att
  command -v ykman >/dev/null 2>&1 || return 1
  rm -f "$out"
  if info="$(_yubiOS_ykman_dev "$s" piv keys info 9a 2>&1)"; then
    alg="$(printf '%s\n' "$info" | sed -nE 's/^[[:space:]]*Algorithm:[[:space:]]*([A-Za-z0-9_]+).*/\1/p' | head -n1)"
    if [[ -n "$alg" ]]; then
      alg="$(printf '%s' "$alg" | tr '[:lower:]' '[:upper:]')"
      if [[ "$alg" != RSA2048 ]]; then echo "alg:$alg"; return 0; fi
      if _yubiOS_ykman_dev "$s" piv keys export 9a "$out" >/dev/null 2>&1 && [[ -s "$out" ]]; then
        echo metadata; return 0
      fi
    fi
  elif printf '%s\n' "$info" | grep -Eiq 'no key|is empty|not stored|no private key'; then
    echo empty; return 0
  fi
  att="$(mktemp)"
  if _yubiOS_ykman_dev "$s" piv keys attest 9a "$att" >/dev/null 2>&1 && [[ -s "$att" ]] \
     && openssl x509 -in "$att" -noout -pubkey > "$out" 2>/dev/null && [[ -s "$out" ]]; then
    rm -f "$att"
    echo attest; return 0
  fi
  rm -f "$att" "$out"
  return 1
}

# Classify PIV slot 9a of serial $1 ("" = the only key). Read-only (no PIN, no
# touch). Prints one of: ok | no-key | no-cert | bad-cert | mismatch | wrong-alg | unknown
#   no-key    : metadata says empty, or no key, attestation or certificate is readable
#   wrong-alg : the key (or its certificate) is not RSA-2048
#   no-cert   : a key, but no certificate object in the slot
#   bad-cert  : the certificate does not parse or fails its own self-signature
#   mismatch  : the certificate key differs from the true key (metadata/attest)
#   unknown   : imported key on fw < 5.3, or ykman could not read the certificate
# With $2 (a directory) the evidence is kept there: true.pem or export.pem,
# cert.pem and source (metadata | attest | export | none).
yubiOS_slot9a_state() {
  local s="${1:-}" keep="${2:-}" t src="" cst st="" a b have_export=0
  command -v ykman >/dev/null 2>&1 || { echo unknown; return 0; }
  t="$(mktemp -d)"
  src="$(yubiOS_slot9a_true_pub "$s" "$t/true.pem" || true)"
  case "$src" in
    empty) st=no-key ;;
    alg:*) st=wrong-alg ;;
    metadata|attest) _yubiOS_pub_is_rsa2048 "$t/true.pem" || st=wrong-alg ;;
    *) src="" ;;
  esac
  if [[ -z "$st" ]]; then
    cst="$(_yubiOS_slot9a_cert_fetch "$s" "$t/cert.pem")"
    if [[ "$cst" == present ]] && ! yubiOS_cert_selfsig_ok "$t/cert.pem"; then
      # Parses with an RSA-2048 key but fails the self-signature: bad-cert.
      # Parses with another algorithm: wrong-alg.
      if openssl x509 -in "$t/cert.pem" -noout -pubkey > "$t/cpub.pem" 2>/dev/null \
         && [[ -s "$t/cpub.pem" ]] && ! _yubiOS_pub_is_rsa2048 "$t/cpub.pem"; then
        cst=wrong-alg
      else
        cst=bad
      fi
    fi
    if [[ -n "$src" ]]; then
      case "$cst" in
        missing) st=no-cert ;;
        bad) st=bad-cert ;;
        wrong-alg) st=wrong-alg ;;
        unreadable) st=unknown ;;
        present)
          a="$(_yubiOS_pub_fpr_crt "$t/cert.pem" || true)"
          b="$(_yubiOS_pub_fpr_pem "$t/true.pem" || true)"
          if [[ -n "$a" && -n "$b" && "$a" != "$b" ]]; then st=mismatch; else st=ok; fi ;;
      esac
    else
      if _yubiOS_ykman_dev "$s" piv keys export 9a "$t/export.pem" >/dev/null 2>&1 && [[ -s "$t/export.pem" ]]; then
        have_export=1
        src="export"
      fi
      case "$cst" in
        missing|unreadable)
          if [[ "$have_export" == 1 ]]; then
            if ! _yubiOS_pub_is_rsa2048 "$t/export.pem"; then st=wrong-alg
            elif [[ "$cst" == missing ]]; then st=no-cert
            else st=unknown
            fi
          else
            st=no-key
          fi ;;
        bad) st=bad-cert ;;
        wrong-alg) st=wrong-alg ;;
        present) st=unknown ;;
      esac
    fi
  fi
  if [[ -n "$keep" ]]; then
    mkdir -p "$keep"
    rm -f "$keep/true.pem" "$keep/export.pem" "$keep/cert.pem"
    [[ -s "$t/true.pem" ]] && cp -f "$t/true.pem" "$keep/true.pem"
    [[ -s "$t/export.pem" ]] && cp -f "$t/export.pem" "$keep/export.pem"
    [[ -s "$t/cert.pem" ]] && cp -f "$t/cert.pem" "$keep/cert.pem"
    printf '%s\n' "${src:-none}" > "$keep/source"
  fi
  rm -rf "$t"
  printf '%s\n' "${st:-unknown}"
}

# Overwrite decision for state $1 under policy $2 (auto | force | never):
#   reuse     keep the key and certificate (ok)
#   probe     keep it, but the caller must prove it with a PKCS#11 mint + gate (unknown)
#   overwrite regenerate key + on-card certificate (callers still apply their hard guards)
#   refuse    malformed slot and --no-overwrite-9a
yubiOS_slot9a_decide() {
  local st="$1" pol="${2:-auto}"
  case "$pol" in
    force) echo overwrite; return 0 ;;
  esac
  case "$st" in
    ok) echo reuse ;;
    unknown) echo probe ;;
    no-key|no-cert|bad-cert|mismatch|wrong-alg)
      if [[ "$pol" == never ]]; then echo refuse; else echo overwrite; fi ;;
    *) echo probe ;;
  esac
}

# Firmware 5.2.6-safe provisioning of slot 9a on serial $1 ("" = the only key):
#   1. ykman piv keys generate -a RSA2048 (pin/touch policy $4/$5, default ALWAYS)
#   2. ykman piv certificates generate -s "CN=$2": a self-signed certificate written
#      INTO slot 9a, so libykcs11 finds the key on firmware < 5.3 too
#   3. export that certificate to $3 and gate it (RSA-2048, key match, -check_ss_sig)
# YUBIOS_PIV_MGM_KEY / YUBIOS_PIV_PIN (optional) are passed as -m / -P; without them
# ykman asks for the management key, the PIN and the touch itself.
yubiOS_slot9a_provision() {
  local s="$1" cn="$2" out="$3" pinp="${4:-ALWAYS}" touchp="${5:-ALWAYS}" days="${YUBIOS_SLOT9A_DAYS:-1826}" pub
  local -a m=() p=()
  [[ -n "${YUBIOS_PIV_MGM_KEY:-}" ]] && m=(-m "$YUBIOS_PIV_MGM_KEY")
  [[ -n "${YUBIOS_PIV_PIN:-}" ]] && p=(-P "$YUBIOS_PIV_PIN")
  pub="$(mktemp)"
  _yubiOS_ykman_dev "$s" piv keys generate ${m[@]+"${m[@]}"} ${p[@]+"${p[@]}"} -a RSA2048 \
    --pin-policy "$pinp" --touch-policy "$touchp" 9a "$pub" || { rm -f "$pub"; return 1; }
  _yubiOS_pub_is_rsa2048 "$pub" || { rm -f "$pub"; yubiOS_warn "slot 9a: generated key is not RSA-2048"; return 1; }
  _yubiOS_ykman_dev "$s" piv certificates generate ${m[@]+"${m[@]}"} ${p[@]+"${p[@]}"} \
    -s "CN=$cn" -d "$days" 9a "$pub" || { rm -f "$pub"; return 1; }
  rm -f "$out"
  _yubiOS_ykman_dev "$s" piv certificates export 9a "$out" >/dev/null 2>&1 \
    || { rm -f "$pub"; yubiOS_warn "slot 9a: the on-card certificate cannot be exported"; return 1; }
  if ! yubiOS_cert_gate "$out" "$pub"; then
    rm -f "$pub"
    yubiOS_warn "slot 9a: the on-card certificate does not verify against the new key"
    return 1
  fi
  if [[ -n "${YUBIOS_SLOT9A_PUB_OUT:-}" ]]; then cp -f "$pub" "$YUBIOS_SLOT9A_PUB_OUT"; fi
  rm -f "$pub"
  return 0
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
