#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# /usr/lib/yubiOS/verify-sb-lockdown.sh (OMN-208)
#
# Proves the owner Secure Boot lockdown after enroll-sb.sh wrote PK, KEK, db:
#   1. SetupMode=0 (User Mode). SecureBoot=1 is required in the boot context.
#      Only enroll-pending accepts x86_64 SetupMode=1/SecureBoot=0 after a
#      vendor Setup Mode enrollment. It proves key readback, never lockdown.
#   2. Firmware PK, KEK, db data (efivar minus the 4-byte header) are byte-identical
#      to the owner ESLs in KEYDIR. When db-backup.crt exists (OMN-210), its DER
#      must also be inside the db efivar.
#   3. No PK_null.auth / null.esl left in KEYDIR or on any ESP candidate. The CI
#      copy under /usr (immutable composefs) is reported as inert.
#   4. No private key (*.key) under the image or owner Secure Boot key dirs.
#   5. Three safe negative replays, judged by the re-read SetupMode and PK sha256:
#        ci_pk_null     : CI-signed PK_null.auth (Boot-1 key-clear payload)
#        owner_pk_stale : the owner PK.auth again (same timestamp; firmware rejects)
#        unauth_delete  : attribute-only write to PK (unauthenticated delete)
#      If firmware accepted one and dropped to Setup Mode, the owner db, KEK, PK
#      are written back (self-heal) and the run still reports SB_LOCKDOWN_FAIL.
#
# Scope note: StMM is volatile on the Rockchip boards (CFG_STMM_VOLATILE_STORAGE).
# U-Boot re-applies ESP EFI/yubiOS/secureboot/*.auth on every cold boot, so this
# proves rejection within one power cycle; across power loss the anchor is ESP
# integrity until StMM moves to RPMB (OMN-46).
#
# Usage: verify-sb-lockdown.sh [--context boot|enroll|enroll-pending|manual] [--no-replay] [--no-heal]
# Exit: 0 SB_LOCKDOWN_OK or SB_LOCKDOWN_PENDING, 1 SB_LOCKDOWN_FAIL, 2 usage.
# Needs no PIN and no touch. Prints exactly one milestone line.

set -uo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

CTX=manual
REPLAY=1
HEAL=1
usage() { echo "usage: verify-sb-lockdown.sh [--context boot|enroll|enroll-pending|manual] [--no-replay] [--no-heal]" >&2; exit 2; }
while [ $# -gt 0 ]; do
  case "$1" in
    --context)
      [ $# -ge 2 ] || usage
      case "$2" in boot|enroll|enroll-pending|manual) CTX="$2" ;; *) usage ;; esac
      shift 2 ;;
    --no-replay) REPLAY=0; shift ;;
    --no-heal) HEAL=0; shift ;;
    -h|--help) usage ;;
    *) usage ;;
  esac
done

E="${YUBIOS_EFIVARS:-/sys/firmware/efi/efivars}"
G=8be4df61-93ca-11d2-aa0d-00e098032b8c
GD=d719b2cb-3d3a-4596-a3bc-dad00e67656f
K="${YUBIOS_SB_KEYDIR:-/var/lib/yubiOS/secureboot}"
SK="${YUBIOS_SYSTEM_SB_KEYDIR:-/usr/lib/yubiOS/secureboot}"

fail=()
notes=()
rej=()

ensure_rw() {
  [ "$E" = /sys/firmware/efi/efivars ] || return 0
  mount -o remount,rw "$E" 2>/dev/null || true
  chattr -i "$E"/PK-* "$E"/KEK-* "$E"/db-* 2>/dev/null || true
}

# ESP directories that may carry Secure Boot payloads. With YUBIOS_ESP set (tests,
# explicit runs) only that ESP is inspected.
esp_dirs() {
  local c
  if [ -n "${YUBIOS_ESP:-}" ]; then
    printf '%s\n' "$YUBIOS_ESP/EFI/yubiOS/secureboot" "$YUBIOS_ESP/EFI/yubiOS/keys"
    return 0
  fi
  for c in /efi /boot /boot/efi; do
    [ -d "$c/EFI/yubiOS" ] && printf '%s\n' "$c/EFI/yubiOS/secureboot" "$c/EFI/yubiOS/keys"
  done
  return 0
}

sm="$(yubiOS_efivar_u8 "$E/SetupMode-$G" || true)"
sb="$(yubiOS_efivar_u8 "$E/SecureBoot-$G" || true)"
if [ "$CTX" = enroll-pending ]; then
  [ "$(uname -m)" = x86_64 ] || fail+=("unsupported-architecture")
  [ "$sm" = 1 ] || fail+=("setupmode=${sm:-unreadable}")
  [ "$sb" = 0 ] || fail+=("secureboot=${sb:-unreadable}")
else
  [ "$sm" = 0 ] || fail+=("setupmode=${sm:-unreadable}")
  if [ "$CTX" = boot ] && [ "$sb" != 1 ]; then
    fail+=("secureboot=${sb:-unreadable}")
  fi
fi

match_esl() {
  local name="$1" guid="$2" esl="$3" want got
  if [ ! -s "$esl" ]; then
    fail+=("${name}-esl-missing")
    return 0
  fi
  want="$(sha256sum "$esl" | awk '{print $1}')"
  got="$(yubiOS_efivar_sha256 "$E/$name-$guid" || true)"
  [ -n "$got" ] && [ "$got" = "$want" ] || fail+=("${name}=not-owner")
}
match_esl PK "$G" "$K/PK.esl"
match_esl KEK "$G" "$K/KEK.esl"
match_esl db "$GD" "$K/db.esl"

dbt=owner
if [ -f "$K/db-backup.crt" ]; then
  if yubiOS_cert_in_efivar "$K/db-backup.crt" "$E/db-$GD"; then dbt=owner+backup; else fail+=("db-backup-missing"); fi
fi
kekt=owner
if [ -f "$K/KEK-backup.crt" ]; then
  if yubiOS_cert_in_efivar "$K/KEK-backup.crt" "$E/KEK-$G"; then kekt=owner+backup; else fail+=("kek-backup-missing"); fi
fi

lo=0
leftover_scan() {
  local d f
  lo=0
  for d in "$K" $(esp_dirs); do
    for f in PK_null.auth null.esl; do
      if [ -e "$d/$f" ]; then
        lo=$((lo + 1))
        printf '%s\n' "$d/$f"
      fi
    done
  done
}
mapfile -t leftovers < <(leftover_scan)
lo="${#leftovers[@]}"
if [ "$lo" -gt 0 ] && [ "$HEAL" = 1 ]; then
  for f in "${leftovers[@]}"; do rm -f "$f" 2>/dev/null || true; sync -f "$(dirname "$f")" 2>/dev/null || sync; done
  mapfile -t leftovers < <(leftover_scan)
  [ "${#leftovers[@]}" -lt "$lo" ] && notes+=("pk_null_purged=$((lo - ${#leftovers[@]}))")
  lo="${#leftovers[@]}"
fi
# A copy on a read-only, non-vfat mount (the composefs image's own /boot tree, not
# an ESP) is never read by firmware: report it as inert instead of failing.
ro_image_copy() {
  local d fst opts
  d="$(dirname "$1")"
  fst="$(findmnt -n -o FSTYPE -T "$d" 2>/dev/null | head -n1 || true)"
  opts="$(findmnt -n -o OPTIONS -T "$d" 2>/dev/null | head -n1 || true)"
  [ -n "$fst" ] && [ "$fst" != vfat ] && case ",$opts," in *,ro,*) return 0 ;; esac
  return 1
}
inert=0
for f in ${leftovers[@]+"${leftovers[@]}"}; do
  if [ -z "${YUBIOS_ESP:-}" ] && [ "$(dirname "$f")" != "$K" ] && ro_image_copy "$f"; then
    inert=$((inert + 1))
  else
    fail+=("leftover=$f")
  fi
done
if [ "$inert" -gt 0 ]; then
  notes+=("ro_image_copies=$inert(inert)")
  lo=$((lo - inert))
fi
[ -e "$SK/PK_null.auth" ] && notes+=("ci_pk_null=/usr(inert)")

keys=0
for d in "$SK" "$K"; do
  for f in "$d"/*.key; do
    [ -e "$f" ] || continue
    keys=$((keys + 1))
    fail+=("private-key=$f")
  done
done

heal() {
  [ "$HEAL" = 1 ] || return 0
  [ "$(yubiOS_efivar_u8 "$E/SetupMode-$G" || true)" = 1 ] || return 0
  ensure_rw
  if efi-updatevar -f "$K/db.auth" db && efi-updatevar -f "$K/KEK.auth" KEK && efi-updatevar -f "$K/PK.auth" PK; then
    notes+=("healed")
  else
    fail+=("heal-failed")
  fi
}

try_replay() {
  local label="$1" before after s rc
  shift
  before="$(yubiOS_efivar_sha256 "$E/PK-$G" || true)"
  ensure_rw
  "$@" >/dev/null 2>&1
  rc=$?
  after="$(yubiOS_efivar_sha256 "$E/PK-$G" || true)"
  s="$(yubiOS_efivar_u8 "$E/SetupMode-$G" || true)"
  if [ "$rc" -eq 0 ] || [ "$after" != "$before" ] || [ "$s" != 0 ]; then
    fail+=("replay_${label}_accepted(rc=$rc,setupmode=${s:-?})")
    heal
  else
    rej+=("$label")
  fi
}

# shellcheck disable=SC2317  # invoked indirectly: try_replay unauth_delete raw_delete
raw_delete() {
  if [ -n "${YUBIOS_SB_RAWDEL_CMD:-}" ]; then
    "$YUBIOS_SB_RAWDEL_CMD" "$E/PK-$G"
    return
  fi
  printf '\007\000\000\000' | dd of="$E/PK-$G" bs=4 count=1 conv=notrunc status=none
}
is_efivarfs() { [ "$(stat -f -c %T "$E" 2>/dev/null || true)" = efivarfs ]; }

if [ "$CTX" = enroll-pending ]; then
  # In Setup Mode a negative replay can actually replace or delete the PK.
  rej_s=deferred
elif [ "$REPLAY" = 1 ] && [ "$sm" = 0 ]; then
  if command -v efi-updatevar >/dev/null 2>&1; then
    [ -s "$SK/PK_null.auth" ] && try_replay ci_pk_null efi-updatevar -f "$SK/PK_null.auth" PK
    [ -s "$K/PK.auth" ] && try_replay owner_pk_stale efi-updatevar -f "$K/PK.auth" PK
  else
    notes+=("efi-updatevar-missing")
  fi
  if [ -n "${YUBIOS_SB_RAWDEL_CMD:-}" ] || is_efivarfs; then
    try_replay unauth_delete raw_delete
  else
    notes+=("unauth_delete=skipped(not-efivarfs)")
  fi
elif [ "$REPLAY" = 0 ]; then
  notes+=("replay=disabled")
fi

pk_state=owner kek_state=owner
for r in "${fail[@]+"${fail[@]}"}"; do
  case "$r" in PK=not-owner) pk_state=not-owner ;; KEK=not-owner) kek_state=not-owner ;; db=not-owner) dbt=not-owner ;; esac
done
if [ "$CTX" != enroll-pending ]; then
  rej_s="$(IFS=,; echo "${rej[*]+"${rej[*]}"}")"
  rej_s="rejected:${rej_s:-none}"
fi
[ "$kek_state" = owner ] && kek_state="$kekt"
S="context=$CTX setupmode=${sm:-?} secureboot=${sb:-?} pk=$pk_state kek=$kek_state db=$dbt"
S="$S pk_null_leftovers=$lo private_keys=$keys replay=$rej_s"
if [ "${#notes[@]}" -gt 0 ]; then S="$S notes=$(IFS=,; echo "${notes[*]}")"; fi

if [ "${#fail[@]}" -eq 0 ]; then
  if [ "$CTX" = enroll-pending ]; then
    yubiOS_milestone "SB_LOCKDOWN_PENDING $S"
  else
    yubiOS_milestone "SB_LOCKDOWN_OK $S"
  fi
  exit 0
fi
yubiOS_milestone "SB_LOCKDOWN_FAIL $S reasons=$(IFS=,; echo "${fail[*]}")"
exit 1
