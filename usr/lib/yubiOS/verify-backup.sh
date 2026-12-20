#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS backup U2F/HSM check (OMN-210). Read-only: counts the credentials on all
# five boundaries and reports whether a lost primary key would still leave the
# owner able to LUKS2 open the disk, log in, sudo, SSH and re-sign UKIs.
#
#   luks   systemd-fido2 tokens on the boot-disk yubiOS-luks partition (>= 2)
#   homed  fido2HmacCredential entries of the systemd-homed user (>= 2)
#   pam    credentials on the user's /etc/yubico/u2f_keys line (>= 2)
#   ssh    /var/lib/yubiOS/ssh/<user>/id_ed25519_sk_backup.pub present
#   sb_db  db-backup.crt DER in the firmware db efivar AND in every ESP db.auth
#   sb_kek KEK-backup.crt DER in the firmware KEK efivar (when minted)
#   resign the inserted key matches db.crt or db-backup.crt (only when a key is in)
#   slot9a PIV slot 9a state of each inserted key (yubiOS_slot9a_state: ok, no-key,
#          no-cert, bad-cert, mismatch, wrong-alg, unknown). Informational and
#          read-only (no PIN, no touch); it never fails the check.
#
# A boundary counts only when its primary is enrolled (marker present); one that
# was never set up reports n/a and does not fail the check.
# Output: [yubiOS] BACKUP_READY ... (exit 0) or [yubiOS] BACKUP_INCOMPLETE ... (exit 1).
# Usage: verify-backup.sh [--user U] [--live] [U]
#   --live : also run `homectl authenticate U` (insert ONLY the backup key; PIN + touch).
set -uo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

TARGET_USER=""
LIVE=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --user) TARGET_USER="${2:-}"; shift 2 ;;
    --live) LIVE=1; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    -*) echo "usage: verify-backup.sh [--user U] [--live] [U]" >&2; exit 2 ;;
    *) TARGET_USER="$1"; shift ;;
  esac
done
if [[ -z "$TARGET_USER" ]]; then
  TARGET_USER="$(grep -Em1 '^[^#[:space:]]+' "${YUBIOS_STATE_DIR}/.pam-u2f-enrolled" 2>/dev/null || true)"
  TARGET_USER="${TARGET_USER:-${SUDO_USER:-yubios}}"
fi

KEYDIR="${YUBIOS_SB_KEYDIR:-/var/lib/yubiOS/secureboot}"
EFIVARS="${YUBIOS_EFIVARS:-/sys/firmware/efi/efivars}"
SB_MARK="${YUBIOS_SB_ENROLLED_MARK:-${YUBIOS_STATE_DIR}/.sb-enrolled}"
GUID_GLOBAL=8be4df61-93ca-11d2-aa0d-00e098032b8c
GUID_DB=d719b2cb-3d3a-4596-a3bc-dad00e67656f

missing=()
fields=()

# ── luks ──
luks="n/a"
if [[ -e "${YUBIOS_STATE_DIR}/.luks-enrolled" ]]; then
  lp=""
  if bd="$(yubiOS_boot_disk 2>/dev/null)"; then lp="$(detect_luks2_partition "$bd" 2>/dev/null || true)"; fi
  if [[ -n "$lp" ]]; then
    json="$(cryptsetup luksDump --dump-json-metadata "$lp" 2>/dev/null || true)"
    luks="$(printf '%s' "$json" | python3 -c '
import json, sys
try:
    print(sum(1 for t in json.load(sys.stdin).get("tokens", {}).values() if t.get("type") == "systemd-fido2"))
except Exception:
    print(0)' 2>/dev/null || echo 0)"
  else
    luks=0
  fi
  [[ "$luks" -ge 2 ]] || missing+=("luks")
fi
fields+=("luks=$luks")

# ── homed ──
homed="n/a"
if [[ -e "${YUBIOS_STATE_DIR}/.homed-enrolled" ]] || { command -v homectl >/dev/null 2>&1 && homectl inspect "$TARGET_USER" >/dev/null 2>&1; }; then
  json="$(homectl inspect --json=short "$TARGET_USER" 2>/dev/null || true)"
  homed="$(printf '%s' "$json" | python3 -c '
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
    print(0)' 2>/dev/null || echo 0)"
  [[ "$homed" -ge 2 ]] || missing+=("homed")
fi
fields+=("homed=$homed")

# ── pam ──
pam="n/a"
if yubiOS_u2f_has_user "$TARGET_USER" 2>/dev/null; then
  pam="$(awk -F: -v u="$TARGET_USER" '$1 == u && !/^#/ {print NF - 1; exit}' "$YUBICOS_U2F_KEYS")"
  [[ "${pam:-0}" -ge 2 ]] || missing+=("pam")
elif [[ -r "${YUBIOS_STATE_DIR}/.pam-u2f-enrolled" ]] && grep -qxF -- "$TARGET_USER" "${YUBIOS_STATE_DIR}/.pam-u2f-enrolled"; then
  pam="unreadable"
  missing+=("pam(run as root)")
fi
fields+=("pam=$pam")

# ── ssh ──
ssh="n/a"
st="${YUBIOS_STATE_DIR}/ssh/$TARGET_USER"
if [[ -e "$st/id_ed25519_sk" || -e "$st/id_ed25519_sk.pub" ]]; then
  if [[ -s "$st/id_ed25519_sk_backup.pub" ]]; then ssh=1; else ssh=0; missing+=("ssh"); fi
elif [[ -s "$st/id_ed25519_sk_backup.pub" ]]; then
  ssh=1
fi
fields+=("ssh=$ssh")

# ESP directories holding the Secure Boot payloads U-Boot reloads.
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

# ── sb_db / sb_kek ──
sb_db="n/a"
sb_kek="n/a"
if [[ -e "$SB_MARK" || -f "$KEYDIR/db.crt" ]]; then
  sb_db=primary
  if [[ -f "$KEYDIR/db-backup.crt" ]]; then
    fw=0; esp=1; nesp=0
    yubiOS_cert_in_efivar "$KEYDIR/db-backup.crt" "$EFIVARS/db-$GUID_DB" && fw=1
    while IFS= read -r d; do
      [[ -f "$d/db.auth" ]] || continue
      nesp=$((nesp + 1))
      yubiOS_cert_in_file "$KEYDIR/db-backup.crt" "$d/db.auth" || esp=0
    done < <(esp_sb_dirs)
    [[ "$nesp" -gt 0 ]] || esp=0
    if [[ "$fw" == 1 && "$esp" == 1 ]]; then
      sb_db=primary+backup
    else
      sb_db="primary(backup:firmware=$fw,esp=$esp)"
      missing+=("sb_db")
    fi
  else
    missing+=("sb_db")
  fi
  sb_kek=primary
  if [[ -f "$KEYDIR/KEK-backup.crt" ]]; then
    if yubiOS_cert_in_efivar "$KEYDIR/KEK-backup.crt" "$EFIVARS/KEK-$GUID_GLOBAL"; then
      sb_kek=primary+backup
    else
      sb_kek="primary(backup:firmware=0)"
      missing+=("sb_kek")
    fi
  fi
fi
fields+=("sb_db=$sb_db" "sb_kek=$sb_kek")

# ── resign (informational) ──
resign="no-key"
if [[ -f "$KEYDIR/db.crt" ]] && [[ -n "$(yubiOS_yk_serials)" ]]; then
  if sel="$(yubiOS_select_db_signer "$KEYDIR" 2>/dev/null)"; then
    resign="$(printf '%s\n' "$sel" | cut -f3)"
  else
    resign=unknown-key
  fi
fi
fields+=("resign=$resign")

# ── slot9a (informational, read-only) ──
yk_list="$(yubiOS_yk_serials)"
if [[ -n "$yk_list" ]]; then
  n_yk="$(printf '%s\n' "$yk_list" | grep -c . || true)"
  if [[ "$n_yk" -eq 1 ]]; then
    slot9a="$(yubiOS_slot9a_state "" 2>/dev/null || echo unknown)"
  else
    slot9a=""
    for s9 in $yk_list; do
      slot9a="${slot9a:+$slot9a,}$s9:$(yubiOS_slot9a_state "$s9" 2>/dev/null || echo unknown)"
    done
  fi
  fields+=("slot9a=$slot9a")
fi

if [[ "$LIVE" == 1 ]]; then
  if command -v homectl >/dev/null 2>&1 && homectl authenticate "$TARGET_USER"; then
    fields+=("live=homed-ok")
  else
    fields+=("live=homed-failed")
    missing+=("live")
  fi
fi

line="user=$TARGET_USER ${fields[*]}"
if [[ "${#missing[@]}" -eq 0 ]]; then
  yubiOS_milestone "BACKUP_READY $line"
  exit 0
fi
yubiOS_milestone "BACKUP_INCOMPLETE $line missing=$(IFS=,; echo "${missing[*]}")"
echo "Fix with: sudo yubiOS-enroll-backup --user $TARGET_USER --only $(printf '%s\n' "${missing[@]}" | sed 's/[(].*//' | sed 's/^sb_.*/sb/' | sort -u | paste -sd, -)"
exit 1
