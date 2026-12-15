#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS backup U2F/HSM enrollment (OMN-210). Adds a second YubiKey to all five
# trust boundaries so losing the primary key never locks the owner out:
#   (1) LUKS2   : FIDO2 token on the yubiOS-luks partition of the BOOT disk only
#   (2) homed   : second FIDO2 credential on the systemd-homed user (appends)
#   (3) SSH     : resident ed25519-sk stub id_ed25519_sk_backup
#   (4) PAM U2F : second credential spliced onto the user's u2f_keys line
#   (5) UEFI db : backup PIV slot 9a certificate in the owner db (and KEK), written
#                 as a full-replace two-certificate ESL signed by the primary KEK
#                 (db) or PK (KEK), with a timestamp strictly newer than the
#                 owner enrollment, then mirrored to ESP EFI/yubiOS/{secureboot,keys}
#                 so U-Boot's cold-boot reload of volatile StMM keeps both certs.
#
# Two ways to run it:
#   * one key at a time (swap): start with ONLY the backup key inserted. PAM and
#     SSH run on it; LUKS2 and homed then use the primary if you insert it next to
#     the backup, otherwise they ask for the recovery key; the db update asks you
#     to swap in the primary for the KEK signature.
#   * both keys inserted: the backup is told apart by serial (ykman list --serials,
#     the primary's slot 9a matches db.crt) and by hidraw path, so every FIDO2 and
#     PKCS#11 call targets one exact device (never --fido2-device=auto).
#
# Usage: enroll-backup.sh [--user U] [--only luks,homed,ssh,pam,sb] [--backup-serial S]
#                         [--recovery] [--no-kek] [--force] [--yes] [--verify-backup] [U]
#   U defaults to the first PAM-U2F-enrolled user, then ${SUDO_USER:-yubios}.
#   --recovery : the primary key is lost; LUKS2/homed use the recovery key, the db
#                update is skipped unless the backup is already in KEK.
#   --verify-backup : run the read-only verify-backup.sh and exit.
# Every step is idempotent: a boundary that already holds >= 2 credentials is
# skipped unless --force.
set -euo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

default_backup_user() {
  local u="" marker="${YUBIOS_STATE_DIR}/.pam-u2f-enrolled"
  if [[ -r "$marker" ]]; then
    u="$(grep -Em1 '^[^#[:space:]]+' "$marker" 2>/dev/null || true)"
  fi
  if [[ -z "$u" && -r "$YUBICOS_U2F_KEYS" ]]; then
    u="$(awk -F: '/^[^#[:space:]]/ && NF >= 2 && $2 != "" { print $1; exit }' "$YUBICOS_U2F_KEYS" 2>/dev/null || true)"
  fi
  printf '%s\n' "${u:-${SUDO_USER:-yubios}}"
}

ONLY="luks,homed,ssh,pam,sb"
ONLY_EXPLICIT=0
RECOVERY=0
WITH_KEK=1
FORCE=0
VERIFY=0
ASSUME_YES=0
TARGET_USER=""
BACKUP_SERIAL="${YUBIOS_BACKUP_SERIAL:-}"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --user) TARGET_USER="${2:?--user needs a name}"; shift 2 ;;
    --only) ONLY="${2:?--only needs a list}"; ONLY_EXPLICIT=1; shift 2 ;;
    --backup-serial) BACKUP_SERIAL="${2:?--backup-serial needs a serial}"; shift 2 ;;
    --recovery) RECOVERY=1; shift ;;
    --no-kek) WITH_KEK=0; shift ;;
    --force) FORCE=1; shift ;;
    --yes|-y) ASSUME_YES=1; shift ;;
    --verify-backup) VERIFY=1; shift ;;
    -h|--help) sed -n '2,32p' "$0"; exit 0 ;;
    -*) yubiOS_die "unknown option $1 (see --help)" ;;
    *) TARGET_USER="$1"; shift ;;
  esac
done
TARGET_USER="${TARGET_USER:-$(default_backup_user)}"

if [[ "$VERIFY" == 1 ]]; then
  v="${YUBIOS_VERIFY_BACKUP_SH:-/usr/lib/yubiOS/verify-backup.sh}"
  [[ -x "$v" ]] || v="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/verify-backup.sh"
  exec "$v" --user "$TARGET_USER"
fi

# Production state needs root; hermetic tests point YUBIOS_STATE_DIR elsewhere.
if [[ "$(id -u)" -ne 0 && "${YUBIOS_TEST_ALLOW_NONROOT:-0}" != 1 && "$YUBIOS_STATE_DIR" == /var/lib/yubiOS ]]; then
  yubiOS_die "Run as root: sudo yubiOS-enroll-backup"
fi

want() { [[ ",$ONLY," == *",$1,"* ]]; }
KEYDIR="${YUBIOS_SB_KEYDIR:-/var/lib/yubiOS/secureboot}"
OWNER_GUID="${YUBIOS_OWNER_GUID:-1404b45e-798b-4249-b5cd-b7f961b44894}"
EFIVARS="${YUBIOS_EFIVARS:-/sys/firmware/efi/efivars}"
GUID_GLOBAL=8be4df61-93ca-11d2-aa0d-00e098032b8c
GUID_DB=d719b2cb-3d3a-4596-a3bc-dad00e67656f
CN_PREFIX="${YUBIOS_CN_PREFIX:-YUBIOS}"
DAYS=1826
WAIT_SECS="${YUBIOS_BACKUP_WAIT_SECS:-60}"
SB_KEY_URI="${YUBIOS_SB_KEY_URI:-pkcs11:id=%01;type=private}"
declare -A RESULT=()

ask_yes() {  # $1 prompt; default No. --yes answers yes.
  local a=""
  [[ "$ASSUME_YES" == 1 ]] && return 0
  printf '%s [y/N]: ' "$1"
  read -r a || a=""
  [[ "$a" =~ ^[Yy] ]]
}
# Prompts are printed explicitly (read -p stays silent when stdin is not a tty).
pause() { local _a; [[ -n "$1" ]] && printf '%s\n' "$1"; read -r _a || true; }

hids() { fido2-token -L 2>/dev/null | sed -n 's/^\(\/dev\/[^:[:space:]]*\).*/\1/p' | sort -u; }
hid_count() { hids | grep -c . || true; }
wait_hid_count() {  # $1 = wanted count
  local i
  for ((i = 0; i < WAIT_SECS; i++)); do
    [[ "$(hid_count)" -eq "$1" ]] && return 0
    sleep 1
  done
  [[ "$(hid_count)" -eq "$1" ]]
}

# USB serial of a hidraw device when the key exposes it (sysfs), else empty.
hid_serial() {
  local n d i
  n="$(basename "$1")"
  d="$(readlink -f "${YUBIOS_SYSFS_ROOT:-}/sys/class/hidraw/$n/device" 2>/dev/null || true)"
  [[ -n "$d" ]] || return 0
  for i in 1 2 3 4; do
    d="$(dirname "$d")"
    if [[ -r "$d/serial" ]]; then
      tr -cd '0-9' < "$d/serial"
      return 0
    fi
  done
}

# Slot 9a public key of serial $1 ("" = the only key) matches certificate $2?
slot9a_matches() {
  local t got want rc=1
  [[ -f "$2" ]] && command -v ykman >/dev/null 2>&1 || return 1
  t="$(mktemp)"
  if yubiOS_export_slot9a "$1" "$t"; then
    got="$(_yubiOS_pub_fpr_pem "$t" || true)"
    want="$(_yubiOS_pub_fpr_crt "$2" || true)"
    [[ -n "$got" && "$got" == "$want" ]] && rc=0
  fi
  rm -f "$t"
  return "$rc"
}
is_primary_key() {  # $1 serial or ""
  local c
  for c in "$KEYDIR/db.crt" "$KEYDIR/KEK.crt" "$KEYDIR/PK.crt"; do
    slot9a_matches "$1" "$c" && return 0
  done
  return 1
}

BACKUP_HID=""
PRIMARY_HID=""
PRIMARY_SERIAL=""

# ── identify the backup key ────────────────────────────────────────────────
identify_single() {
  local serials
  BACKUP_HID="$(hids | head -n1)"
  serials="$(yubiOS_yk_serials)"
  if [[ "$(printf '%s\n' "$serials" | grep -c . || true)" -eq 1 ]]; then
    BACKUP_SERIAL="${BACKUP_SERIAL:-$serials}"
  fi
  if is_primary_key ""; then
    yubiOS_die "The inserted key is the PRIMARY (its slot 9a matches the enrolled Secure Boot certificate). Insert the BACKUP key instead."
  fi
}

# Steps that pass a hidraw path (SB alone works by serial / PKCS#11 token).
needs_hid() { want luks || want homed || want ssh || want pam; }

identify_dual() {
  local serials s h a b
  serials="$(yubiOS_yk_serials)"
  if [[ -z "$BACKUP_SERIAL" && "$(printf '%s\n' "$serials" | grep -c . || true)" -eq 2 ]]; then
    for s in $serials; do
      if is_primary_key "$s"; then PRIMARY_SERIAL="$s"; else BACKUP_SERIAL="$s"; fi
    done
    [[ -n "$PRIMARY_SERIAL" ]] || BACKUP_SERIAL=""
  fi
  if [[ -n "$BACKUP_SERIAL" && -z "$PRIMARY_SERIAL" ]]; then
    PRIMARY_SERIAL="$(printf '%s\n' "$serials" | grep -vx "$BACKUP_SERIAL" | head -n1 || true)"
  fi
  # Map serials to hidraw paths through sysfs when the keys expose a USB serial.
  if [[ -n "$BACKUP_SERIAL" ]]; then
    for h in $(hids); do
      [[ "$(hid_serial "$h")" == "$BACKUP_SERIAL" ]] && BACKUP_HID="$h"
      [[ -n "$PRIMARY_SERIAL" && "$(hid_serial "$h")" == "$PRIMARY_SERIAL" ]] && PRIMARY_HID="$h"
    done
  fi
  if [[ -n "$BACKUP_HID" && -n "$PRIMARY_HID" ]]; then
    return 0
  fi
  if ! needs_hid && [[ -n "$BACKUP_SERIAL" && -n "$PRIMARY_SERIAL" ]]; then
    PRIMARY_HID="(serial $PRIMARY_SERIAL)"
    return 0
  fi
  # Fallback: the user unplugs the backup for a moment. The key that stays is the
  # primary (its hidraw path is stable while plugged); the one that comes back
  # is the backup.
  yubiOS_log "Unplug the BACKUP key now (keep the primary inserted)."
  wait_hid_count 1 || yubiOS_die "Expected exactly one key after unplugging the backup."
  PRIMARY_HID="$(hids | head -n1)"
  a="$(yubiOS_yk_serials)"
  [[ "$(printf '%s\n' "$a" | grep -c . || true)" -eq 1 ]] && PRIMARY_SERIAL="$a"
  yubiOS_log "Plug the BACKUP key back in."
  wait_hid_count 2 || yubiOS_die "Expected the primary and the backup key."
  BACKUP_HID="$(hids | grep -vxF "$PRIMARY_HID" | head -n1)"
  b="$(yubiOS_yk_serials)"
  [[ -n "$PRIMARY_SERIAL" ]] && BACKUP_SERIAL="$(printf '%s\n' "$b" | grep -vx "$PRIMARY_SERIAL" | head -n1 || true)"
  [[ -n "$BACKUP_HID" ]] || yubiOS_die "Could not tell the backup key apart from the primary."
}

# ── (4) PAM U2F ────────────────────────────────────────────────────────────
pam_creds() { [[ -r "$YUBICOS_U2F_KEYS" ]] && awk -F: -v u="$TARGET_USER" '$1 == u && !/^#/ {print NF - 1; f = 1; exit} END {if (!f) print 0}' "$YUBICOS_U2F_KEYS" || echo 0; }
step_pam() {
  local cred n
  want pam || return 0
  n="$(pam_creds)"
  if [[ "$n" -ge 2 && "$FORCE" != 1 ]]; then
    yubiOS_log "PAM U2F: $TARGET_USER already has $n credentials; skipping (use --force to add another)."
    RESULT[pam]="$n"
    return 0
  fi
  yubiOS_log "Enrolling backup: PAM U2F (touch the BACKUP key)"
  check_pam_u2f_version
  mkdir -p "$(dirname "$YUBICOS_U2F_KEYS")"
  [[ -e "$YUBICOS_U2F_KEYS" ]] || install -m 0600 /dev/null "$YUBICOS_U2F_KEYS"
  # -n: credential only (":cred"), spliced onto $TARGET_USER's existing line (pam_u2f reads
  #     only the first line per user); -o/-i must match origin=pam://yubiOS in the PAM stacks;
  #     -N: require PIN verification.
  if yubiOS_u2f_has_user "$TARGET_USER"; then
    cred="$(pamu2fcfg -n -o pam://yubiOS -i pam://yubiOS -N)"
  else
    cred="$(pamu2fcfg -u "$TARGET_USER" -o pam://yubiOS -i pam://yubiOS -N)"
  fi
  yubiOS_u2f_merge_credential "$TARGET_USER" "$cred" "$YUBICOS_U2F_KEYS"
  yubiOS_sync_pam_u2f_marker "$YUBICOS_U2F_KEYS"
  RESULT[pam]="$(pam_creds)"
  yubiOS_log "Backup PAM U2F enrolled for $TARGET_USER."
  yubiOS_milestone "BACKUP_STEP step=pam user=$TARGET_USER creds=${RESULT[pam]}"
}

# ── (3) SSH ────────────────────────────────────────────────────────────────
step_ssh() {
  local st key tag uid
  want ssh || return 0
  st="${YUBIOS_STATE_DIR}/ssh/$TARGET_USER"
  key="$st/id_ed25519_sk_backup"
  if [[ ! -e "$st/id_ed25519_sk" && "$ONLY_EXPLICIT" != 1 ]]; then
    yubiOS_log "SSH: no primary key stub for $TARGET_USER (yubiOS-enroll-ssh not run); skipping. Use --only ssh to force."
    RESULT[ssh]=skipped
    return 0
  fi
  if [[ -f "$key" && "$FORCE" != 1 ]]; then
    yubiOS_log "SSH: backup stub $key already exists; skipping."
  else
    command -v ssh-keygen >/dev/null 2>&1 || { yubiOS_warn "ssh-keygen not found; SSH backup skipped."; RESULT[ssh]=failed; return 0; }
    tag="$(yubiOS_host_tag)"
    install -d -m 0755 "${YUBIOS_STATE_DIR}/ssh"
    install -d -m 0700 "$st"
    rm -f "$key" "$key.pub"
    yubiOS_log "Enrolling backup: SSH ed25519-sk resident key on $BACKUP_HID (PIN + touch)"
    if ! ssh-keygen -t ed25519-sk -O resident -O verify-required -O application=ssh:yubiOS \
        -O "user=${TARGET_USER}@${tag}-backup" -O "device=$BACKUP_HID" \
        -N "" -f "$key" -C "${TARGET_USER}@yubiOS-${tag}-backup"; then
      yubiOS_warn "SSH backup key generation failed."
      RESULT[ssh]=failed
      return 0
    fi
    chmod 0600 "$key"
    chmod 0644 "$key.pub"
    uid="$(id -u "$TARGET_USER" 2>/dev/null || true)"
    if [[ -n "$uid" ]]; then chown -R "$uid:$uid" "$st" 2>/dev/null || true; fi
  fi
  RESULT[ssh]=1
  yubiOS_milestone "BACKUP_STEP step=ssh stub=$key"
  echo "Backup SSH public key (add it to remote authorized_keys):"
  cat "$key.pub" 2>/dev/null || true
}

# ── primary for LUKS2/homed/db ────────────────────────────────────────────
offer_primary() {
  [[ "$RECOVERY" == 1 || -n "$PRIMARY_HID" ]] && return 0
  want luks || want homed || return 0
  echo ""
  yubiOS_log "Insert the PRIMARY key next to the backup so it can authorize LUKS2/homed."
  if ! ask_yes "Is the primary key inserted now?"; then
    yubiOS_log "Continuing without the primary: LUKS2 and homed will ask for the recovery key."
    return 0
  fi
  if wait_hid_count 2; then
    PRIMARY_HID="$(hids | grep -vxF "$BACKUP_HID" | head -n1)"
    yubiOS_log "Primary FIDO2 device: $PRIMARY_HID, backup: $BACKUP_HID"
  else
    yubiOS_warn "Primary key not detected; continuing with the recovery key."
  fi
}

# ── (1) LUKS2 boot disk ─────────────────────────────────────────────────────
luks_fido2_tokens() {
  local json
  json="$(cryptsetup luksDump --dump-json-metadata "$1" 2>/dev/null || true)"
  printf '%s' "$json" | python3 -c '
import json, sys
try:
    print(sum(1 for t in json.load(sys.stdin).get("tokens", {}).values() if t.get("type") == "systemd-fido2"))
except Exception:
    print(0)' 2>/dev/null || true
}
step_luks() {
  local bd lp n
  want luks || return 0
  yubiOS_log "Enrolling backup: LUKS2 FIDO2"
  lp=""
  if bd="$(yubiOS_boot_disk)"; then
    lp="$(detect_luks2_partition "$bd" || true)"
  fi
  if [[ -z "$lp" ]]; then
    yubiOS_warn "No yubiOS-luks partition on the boot disk; skipping the LUKS2 backup key."
    RESULT[luks]=none
    return 0
  fi
  n="$(luks_fido2_tokens "$lp")"
  if [[ "$n" -ge 2 && "$FORCE" != 1 ]]; then
    yubiOS_log "LUKS2: $lp already has $n FIDO2 tokens; skipping."
  else
    local -a unlock=()
    if [[ -n "$PRIMARY_HID" ]]; then
      unlock=(--unlock-fido2-device="$PRIMARY_HID")
    else
      yubiOS_log "No primary key inserted: systemd-cryptenroll asks for the recovery key (or passphrase)."
    fi
    systemd-cryptenroll \
      --fido2-device="$BACKUP_HID" \
      ${unlock[@]+"${unlock[@]}"} \
      --fido2-with-client-pin=yes \
      --fido2-with-user-presence=yes \
      "$lp"
    n="$(luks_fido2_tokens "$lp")"
  fi
  RESULT[luks]="$n"
  yubiOS_log "Backup LUKS2 FIDO2 enrolled on $lp."
  yubiOS_milestone "BACKUP_STEP step=luks part=$lp fido2_tokens=$n"
}

# ── (2) systemd-homed ──────────────────────────────────────────────────────
homed_creds() {
  local json
  json="$(homectl inspect --json=short "$TARGET_USER" 2>/dev/null || true)"
  printf '%s' "$json" | python3 -c '
import json, sys
def walk(o):
    if isinstance(o, dict):
        if "fido2HmacCredential" in o:
            return len(o["fido2HmacCredential"] or [])
        for v in o.values():
            n = walk(v)
            if n:
                return n
    return 0
try:
    print(walk(json.load(sys.stdin)))
except Exception:
    print(0)' 2>/dev/null || true
}
step_homed() {
  local c0 rc w
  want homed || return 0
  if ! command -v homectl >/dev/null 2>&1 || ! homectl inspect "$TARGET_USER" >/dev/null 2>&1; then
    yubiOS_log "homed: no systemd-homed user '$TARGET_USER'; skipping."
    RESULT[homed]=none
    return 0
  fi
  c0="$(homed_creds)"
  if [[ "$c0" -ge 2 && "$FORCE" != 1 ]]; then
    yubiOS_log "homed: $TARGET_USER already has $c0 FIDO2 credentials; skipping."
    RESULT[homed]="$c0"
    return 0
  fi
  yubiOS_log "Enrolling backup: systemd-homed FIDO2 for $TARGET_USER (appends; the primary stays)"
  rc=0
  # No homed restart and no discard flags here (fvf35): homectl update only adds a
  # credential. homectl's client gives up after 2 min; homed keeps working.
  homectl update "$TARGET_USER" --fido2-device="$BACKUP_HID" \
    --fido2-with-client-pin=yes --fido2-with-user-presence=yes || rc=$?
  if [[ "$rc" -ne 0 ]]; then
    w=0
    until [[ "$(homed_creds)" -gt "$c0" ]]; do
      if [[ "$w" -ge "${YUBIOS_HOMED_CREATE_WAIT:-900}" ]]; then
        yubiOS_warn "systemd-homed did not add the backup credential (homectl rc=$rc)."
        RESULT[homed]="$c0"
        return 0
      fi
      sleep 5
      w=$((w + 5))
    done
  fi
  RESULT[homed]="$(homed_creds)"
  yubiOS_milestone "BACKUP_STEP step=homed user=$TARGET_USER fido2_credentials=${RESULT[homed]}"
}

# ── (5) UEFI Secure Boot db (and KEK) ──────────────────────────────────────
efivars_rw() {
  [[ "$EFIVARS" == /sys/firmware/efi/efivars ]] || return 0
  modprobe tee_stmm_efi 2>/dev/null || true
  mount -o remount,rw "$EFIVARS" 2>/dev/null || true
  chattr -i "$EFIVARS"/PK-* "$EFIVARS"/KEK-* "$EFIVARS"/db-* 2>/dev/null || true
}

# Strictly newer than every earlier authenticated write (User Mode rejects <=).
next_auth_time() {
  local base prev=0
  base="$(( $(date -u +%s) + 86400 + 120 ))"
  if [[ -r "$KEYDIR/.sb-auth-time" ]]; then
    prev="$(sed -n 's/^T_EPOCH=//p' "$KEYDIR/.sb-auth-time" | tr -cd '0-9')"
    prev="${prev:-0}"
  fi
  (( prev + 120 > base )) && base=$((prev + 120))
  printf '%s\n' "$base"
}

# Two-certificate ESL: primary first, backup second, both under OWNER_GUID.
# Always rebuilt from the certificates so a rerun never stacks a third entry.
build_dual_esl() {  # $1 var (db|KEK) $2 primary.crt $3 backup.crt
  local v="$1"
  cert-to-efi-sig-list -g "$OWNER_GUID" "$2" "$v.esl.primary"
  cert-to-efi-sig-list -g "$OWNER_GUID" "$3" "$(basename "$3" .crt).esl"
  cat "$v.esl.primary" "$(basename "$3" .crt).esl" > "$v.dual.esl"
}

# Sign a full-replace update of $1 with signer cert $2 / URI $3 at time $4, write it
# through StMM and check the efivar now equals the dual ESL.
apply_dual() {  # $1 var $2 signer.crt $3 signer-uri $4 T
  local v="$1" guid="$GUID_GLOBAL" got want
  [[ "$v" == db ]] && guid="$GUID_DB"
  sign-efi-sig-list -c "$2" -t "$4" -o "$v" "$v.dual.esl" "$v.dual.forsig"
  openssl smime -sign -binary -provider pkcs11 -provider default -in "$v.dual.forsig" -out "$v.dual.signed" \
    -signer "$2" -inkey "$3" -outform DER -md sha256
  sign-efi-sig-list -i "$v.dual.signed" -t "$4" "$v" "$v.dual.esl" "$v.auth.new"
  efivars_rw
  efi-updatevar -f "$v.auth.new" "$v"
  want="$(sha256sum "$v.dual.esl" | awk '{print $1}')"
  got="$(yubiOS_efivar_sha256 "$EFIVARS/$v-$guid" || true)"
  if [[ "$got" != "$want" ]]; then
    yubiOS_die "$v efivar does not hold the two-certificate ESL after the update (firmware rejected it?)."
  fi
  mv -f "$v.auth.new" "$v.auth"
  cp -f "$v.dual.esl" "$v.esl"
  rm -f "$v.dual.forsig" "$v.dual.signed"
}

esp_sb_dirs() {
  local c
  if [[ -n "${YUBIOS_ESP:-}" ]]; then
    printf '%s\n' "$YUBIOS_ESP/EFI/yubiOS/secureboot" "$YUBIOS_ESP/EFI/yubiOS/keys"
    return 0
  fi
  for c in /efi /boot/efi /boot; do
    [[ -d "$c/EFI/yubiOS" ]] && printf '%s\n' "$c/EFI/yubiOS/secureboot" "$c/EFI/yubiOS/keys"
  done
  return 0
}

mint_backup_cert() {  # $1 out.crt $2 CN suffix $3 backup uri
  if [[ -f "$1" && "$FORCE" != 1 ]] && slot9a_matches "$BACKUP_SERIAL_FOR_EXPORT" "$1"; then
    yubiOS_log "Reusing $1 (matches the backup slot 9a key)."
    return 0
  fi
  yubiOS_log "Minting $(basename "$1") on the BACKUP key slot 9a (PIN + touch)"
  openssl req -x509 -sha256 -provider pkcs11 -provider default -key "$3" \
    -subj "/CN=${CN_PREFIX} $2/" -out "$1" -nodes -days "$DAYS"
}

BACKUP_SERIAL_FOR_EXPORT=""
step_sb() {
  local sm buri puri pcert kcert t tstr d esp_ok=0 sel n
  want sb || return 0
  if [[ ! -f "$KEYDIR/db.crt" || ! -f "$KEYDIR/KEK.crt" ]]; then
    yubiOS_log "Secure Boot: owner keys are not enrolled ($KEYDIR/db.crt missing); skipping."
    RESULT[sb]=none
    return 0
  fi
  for t in ykman openssl cert-to-efi-sig-list sign-efi-sig-list efi-updatevar; do
    command -v "$t" >/dev/null 2>&1 || { yubiOS_warn "Secure Boot: missing tool $t; skipping."; RESULT[sb]=failed; return 0; }
  done
  sm="$(yubiOS_efivar_u8 "$EFIVARS/SetupMode-$GUID_GLOBAL" || true)"
  if [[ "$sm" == 1 ]]; then
    yubiOS_warn "Firmware is in Setup Mode (no PK): the owner PK is gone, so a dual db cannot be anchored."
    yubiOS_warn "With the primary lost, re-enroll the backup as the new owner key: sudo yubiOS-enroll-sb all"
    RESULT[sb]=setup-mode
    return 0
  fi
  if [[ -f "$KEYDIR/db-backup.crt" && "$FORCE" != 1 ]] \
     && yubiOS_cert_in_efivar "$KEYDIR/db-backup.crt" "$EFIVARS/db-$GUID_DB"; then
    esp_ok=1
    while IFS= read -r d; do
      [[ -f "$d/db.auth" ]] || continue
      yubiOS_cert_in_file "$KEYDIR/db-backup.crt" "$d/db.auth" || esp_ok=0
    done < <(esp_sb_dirs)
    if [[ "$esp_ok" == 1 ]]; then
      yubiOS_log "Secure Boot: db already holds the backup certificate (firmware and ESP); skipping."
      RESULT[sb]=primary+backup
      return 0
    fi
  fi

  # Backup slot 9a must hold an RSA-2048 key (UEFI needs RSA).
  n="$(yubiOS_yk_serials | grep -c . || true)"
  if [[ "$n" -gt 1 ]]; then
    [[ -n "$BACKUP_SERIAL" ]] || yubiOS_die "Two keys inserted but the backup serial is unknown; pass --backup-serial."
    BACKUP_SERIAL_FOR_EXPORT="$BACKUP_SERIAL"
    buri="$(_yubiOS_ykcs11_token_uri "$BACKUP_SERIAL")"
  else
    if is_primary_key ""; then
      yubiOS_die "Only the PRIMARY key is inserted; insert the BACKUP key to mint its certificate."
    fi
    BACKUP_SERIAL_FOR_EXPORT=""
    buri="$SB_KEY_URI"
  fi
  local pub
  pub="$(mktemp)"
  if ! yubiOS_export_slot9a "$BACKUP_SERIAL_FOR_EXPORT" "$pub" \
     || ! openssl pkey -pubin -in "$pub" -noout -text 2>/dev/null | grep '(2048 bit)' >/dev/null; then
    yubiOS_log "The BACKUP key has no RSA-2048 key in PIV slot 9a."
    if ask_yes "Generate one now (PIN-always, touch-always) on the backup key?"; then
      if [[ -n "$BACKUP_SERIAL_FOR_EXPORT" ]]; then
        ykman --device "$BACKUP_SERIAL_FOR_EXPORT" piv keys generate -a RSA2048 --pin-policy ALWAYS --touch-policy ALWAYS 9a "$pub"
      else
        ykman piv keys generate -a RSA2048 --pin-policy ALWAYS --touch-policy ALWAYS 9a "$pub"
      fi
    else
      rm -f "$pub"
      yubiOS_warn "Secure Boot backup skipped: no slot 9a key on the backup."
      RESULT[sb]=skipped
      return 0
    fi
  fi
  rm -f "$pub"

  mkdir -p "$KEYDIR"
  cd "$KEYDIR"
  mint_backup_cert "$KEYDIR/db-backup.crt" "db backup" "$buri"
  [[ "$WITH_KEK" == 1 ]] && mint_backup_cert "$KEYDIR/KEK-backup.crt" "KEK backup" "$buri"

  build_dual_esl db db.crt db-backup.crt
  [[ "$WITH_KEK" == 1 ]] && build_dual_esl KEK KEK.crt KEK-backup.crt

  # Signer: the key whose slot 9a matches KEK.crt (primary) or KEK-backup.crt (a
  # backup already enrolled in KEK). Swap the primary in when only the backup is present.
  if ! sel="$(yubiOS_select_signer_for "$KEYDIR" "$KEYDIR/KEK.crt")"; then
    if [[ "$RECOVERY" == 1 ]]; then
      sel="$(yubiOS_select_signer_for "$KEYDIR" "$KEYDIR/KEK-backup.crt" 2>/dev/null)" || true
    fi
    if [[ -z "${sel:-}" ]]; then
      echo ""
      yubiOS_log "The db update must be signed by the PRIMARY key (owner KEK)."
      if [[ -z "$PRIMARY_HID" ]]; then
        pause "Remove the BACKUP key, insert the PRIMARY key, then press Enter..."
      else
        pause "Make sure the PRIMARY key is inserted, then press Enter..."
      fi
      sel="$(yubiOS_select_signer_for "$KEYDIR" "$KEYDIR/KEK.crt")" || {
        yubiOS_warn "No inserted key matches KEK.crt; the backup certificate was minted but db was NOT updated."
        yubiOS_warn "Rerun later with the primary: sudo yubiOS-enroll-backup --only sb"
        RESULT[sb]=pending-primary
        return 0
      }
    fi
  fi
  kcert="$(printf '%s\n' "$sel" | cut -f1)"
  puri="$(printf '%s\n' "$sel" | cut -f2)"
  t="$(next_auth_time)"
  tstr="$(date -u -d "@$t" '+%Y-%m-%d %H:%M:%S')"
  yubiOS_log "Writing two-certificate db (full replace, T=$tstr) signed by $(basename "$kcert") (PIN + touch)"
  apply_dual db "$kcert" "$puri" "$tstr"
  if [[ "$WITH_KEK" == 1 ]]; then
    if slot9a_matches "$(printf '%s\n' "$sel" | cut -f4)" "$KEYDIR/PK.crt"; then
      pcert="$KEYDIR/PK.crt"
      yubiOS_log "Writing two-certificate KEK (full replace) signed by PK.crt (PIN + touch)"
      apply_dual KEK "$pcert" "$puri" "$tstr"
    else
      yubiOS_warn "The signing key does not match PK.crt; KEK keeps the primary only."
      WITH_KEK=0
    fi
  fi
  printf 'T_EPOCH=%s\nT=%s\n' "$t" "$tstr" > "$KEYDIR/.sb-auth-time"
  chmod 0644 "$KEYDIR/.sb-auth-time" db.auth db.esl db-backup.crt db.esl.primary db-backup.esl
  [[ "$WITH_KEK" == 1 ]] && chmod 0644 KEK.auth KEK.esl KEK-backup.crt KEK.esl.primary KEK-backup.esl

  # Volatile StMM: U-Boot reloads ESP EFI/yubiOS/secureboot/{db,KEK,PK}.auth on
  # every cold boot, so the ESP copies are what keeps both certificates.
  while IFS= read -r d; do
    mkdir -p "$d"
    cp -f db.auth db.esl db-backup.crt "$d/"
    [[ "$WITH_KEK" == 1 ]] && cp -f KEK.auth KEK.esl KEK-backup.crt "$d/"
    sync -f "$d" 2>/dev/null || sync
    cmp -s db.auth "$d/db.auth" || yubiOS_die "ESP copy $d/db.auth does not match; do not reboot."
  done < <(esp_sb_dirs)
  install -m 0644 /dev/null "${YUBIOS_STATE_DIR}/.sb-backup-enrolled"
  RESULT[sb]=primary+backup
  yubiOS_milestone "BACKUP_STEP step=sb db=primary+backup kek=$([[ "$WITH_KEK" == 1 ]] && echo primary+backup || echo primary)"
}

# ── main ───────────────────────────────────────────────────────────────────
yubiOS_log "Backup U2F/HSM enrollment (user: $TARGET_USER)"
yubiOS_milestone "BACKUP_START user=$TARGET_USER steps=$ONLY"
yubiOS_log "Insert your BACKUP U2F/HSM (alone, or next to the primary) and press Enter."
pause ""
wait_for_u2f_hsm

case "$(hid_count)" in
  1) identify_single ;;
  2) identify_dual ;;
  *) yubiOS_die "Found $(hid_count) FIDO2 devices; insert only the backup (and optionally the primary)." ;;
esac
yubiOS_log "Backup FIDO2 device: ${BACKUP_HID:-n/a}${BACKUP_SERIAL:+ (serial $BACKUP_SERIAL)}"

if [[ -n "$PRIMARY_HID" ]]; then
  # Both inserted: steps that can name a device run first, PAM last (pamu2fcfg
  # cannot pick a device, so the primary must be unplugged for it).
  step_luks
  step_homed
  step_sb
  step_ssh
  if want pam; then
    yubiOS_log "Unplug the PRIMARY key for the PAM U2F step (pamu2fcfg uses the only key present)."
    if ! { wait_hid_count 1 && [[ "$(hids | head -n1)" == "$BACKUP_HID" ]]; }; then
      yubiOS_die "Only the BACKUP key ($BACKUP_HID) must be inserted for PAM U2F."
    fi
    step_pam
  fi
else
  step_pam
  step_ssh
  offer_primary
  step_luks
  step_homed
  step_sb
fi

echo ""
summary=""
for k in luks homed ssh pam sb; do
  want "$k" && summary="$summary $k=${RESULT[$k]:-skipped}"
done
yubiOS_milestone "BACKUP_DONE user=$TARGET_USER${summary}"
echo "Backup U2F/HSM enrolled. Test sudo with the backup key."
echo "Verify all five boundaries: sudo yubiOS-verify-backup --user $TARGET_USER"
