#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# /usr/lib/yubiOS/yubios-upgrade.sh (/usr/bin/yubiOS-upgrade), OMN-212.
# Attended owner flow for bootc upgrade -> owner re-sign -> reboot -> rollback.
#
#   status        booted / staged / rollback digests and who signed each BLS UKI
#   check         bootc upgrade --check, then status
#   upgrade       bootc upgrade, re-sign the staged UKI with the inserted owner key
#                 (primary or backup, slot 9a, PIN + touch), sbverify staged AND
#                 rollback UKIs against db.crt / db-backup.crt, sync the ESP
#   resign        re-sign every BLS UKI that is not owner-signed yet (attended)
#   rollback      bootc rollback, make sure the rollback UKI is owner-signed
#   verify        after a reboot: compare the booted composefs digest with the
#                 last staged one (UPGRADE_BOOT_OK / UPGRADE_BOOT_ROLLED_BACK)
#   tamper-check  read-only: every UKI an entry references must verify against an
#                 owner cert; --stage-test also writes a one-shot entry with a
#                 byte-flipped copy of the booted UKI (firmware must refuse it and
#                 fall back), --cleanup removes it
#
# "Reboot is safe" is printed only when the staged AND the rollback UKI verify
# against an owner certificate. Every result is one [yubiOS] milestone line.
set -euo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

KEYDIR="${YUBIOS_SB_KEYDIR:-/var/lib/yubiOS/secureboot}"
SB_MARK="${YUBIOS_SB_ENROLLED_MARK:-/var/lib/yubiOS/.sb-enrolled}"
SYSTEM_KEYDIR="${YUBIOS_SYSTEM_SB_KEYDIR:-/usr/lib/yubiOS/secureboot}"
STATE="${YUBIOS_UPGRADE_STATE:-${YUBIOS_STATE_DIR}/upgrade.state}"
PROC_CMDLINE="${YUBIOS_PROC_CMDLINE:-/proc/cmdline}"
UKI_SYNC="${YUBIOS_UKI_SYNC_SH:-/usr/lib/yubiOS/uki/uki-sync-and-sign.sh}"
[[ -x "$UKI_SYNC" ]] || UKI_SYNC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/uki/uki-sync-and-sign.sh"
ESP="${YUBIOS_ESP:-}"
if [[ -z "$ESP" ]]; then
  for c in /efi /boot/efi /boot; do
    if [[ -d "$c/EFI" ]]; then ESP="$c"; break; fi
  done
fi
ESP="${ESP:-/efi}"
TAMPER_NAME="yubios-tamper"

usage() {
  echo "usage: yubiOS-upgrade {status|check|upgrade|resign|rollback|verify|tamper-check [--stage-test|--cleanup]}" >&2
  exit 2
}

need_root() {
  if [[ "$(id -u)" -ne 0 && "${YUBIOS_TEST_ALLOW_NONROOT:-0}" != 1 ]]; then
    yubiOS_die "Run as root: sudo yubiOS-upgrade $*"
  fi
}

# bootc status --json -> "booted staged rollback" composefs digests ("none" when absent).
bootc_digests() {
  local json
  json="$(bootc status --json 2>/dev/null || true)"
  printf '%s' "$json" | python3 -c '
import json, sys
try:
    st = (json.load(sys.stdin) or {}).get("status", {}) or {}
except Exception:
    st = {}
def dig(e):
    if not isinstance(e, dict):
        return "none"
    cfs = e.get("composefs") or {}
    for k in ("verity", "digest"):
        if isinstance(cfs, dict) and cfs.get(k):
            return str(cfs[k])
    img = e.get("image") or {}
    if isinstance(img, dict) and img.get("imageDigest"):
        return str(img["imageDigest"]).replace("sha256:", "")
    o = e.get("ostree") or {}
    if isinstance(o, dict) and o.get("checksum"):
        return str(o["checksum"])
    return "unknown"
print(" ".join(dig(st.get(k)) for k in ("booted", "staged", "rollback")))
' 2>/dev/null || echo "unknown none none"
}

booted_cmdline_digest() {
  [[ -r "$PROC_CMDLINE" ]] || return 0
  tr ' ' '\n' < "$PROC_CMDLINE" | sed -nE 's/^composefs=\??([0-9a-fA-F]+)$/\1/p; s/^composefs\.digest=v[12]-sha(256|512)-[0-9]+:\??([0-9a-fA-F]+)$/\2/p' | head -n1
}

# Who signed PE $1: db | db-backup | ci | unsigned.
pe_signer() {
  local f="$1" c
  [[ -f "$f" ]] || { echo missing; return 0; }
  for c in db db-backup; do
    [[ -f "$KEYDIR/$c.crt" ]] && sbverify --cert "$KEYDIR/$c.crt" "$f" >/dev/null 2>&1 && { echo "$c"; return 0; }
  done
  [[ -f "$SYSTEM_KEYDIR/db.crt" ]] && sbverify --cert "$SYSTEM_KEYDIR/db.crt" "$f" >/dev/null 2>&1 && { echo ci; return 0; }
  echo unsigned
}
owner_signed() { case "$(pe_signer "$1")" in db|db-backup) return 0 ;; esac; return 1; }

# "<conf>\t<uki path on ESP>" for every BLS entry.
entries() {
  local conf p
  for conf in "$ESP"/loader/entries/*.conf; do
    [[ -f "$conf" ]] || continue
    p="$(awk '$1 == "uki" || $1 == "efi" {print $2; exit}' "$conf")"
    [[ -n "$p" ]] && printf '%s\t%s\n' "$conf" "$ESP$p"
  done
  return 0
}

# UKI on the ESP for composefs digest $1 (empty when none).
uki_for_digest() {
  local d="$1" conf f
  [[ -n "$d" && "$d" != none && "$d" != unknown ]] || return 0
  while IFS=$'\t' read -r conf f; do
    case "$f" in *"$d"*) printf '%s\n' "$f"; return 0 ;; esac
  done < <(entries)
  [[ -f "$ESP/EFI/Linux/bootc/bootc_composefs-$d.efi" ]] && printf '%s\n' "$ESP/EFI/Linux/bootc/bootc_composefs-$d.efi"
  return 0
}

cmd_status() {
  local b s r signers="" conf f
  read -r b s r < <(bootc_digests)
  [[ "$b" == unknown || "$b" == none ]] && b="$(booted_cmdline_digest)"
  while IFS=$'\t' read -r conf f; do
    signers="${signers:+$signers,}$(basename "$conf" .conf)=$(pe_signer "$f")"
  done < <(entries)
  yubiOS_milestone "UPGRADE_STATUS booted=${b:-unknown} staged=${s:-none} rollback=${r:-none} signers=${signers:-none}"
}

cmd_check() {
  command -v bootc >/dev/null 2>&1 || yubiOS_die "bootc not found"
  bootc upgrade --check || true
  cmd_status
}

# Both the staged (or newly default) UKI and the rollback UKI must be owner-signed.
verify_pair() {
  local staged_uki="$1" rollback_uki="$2" ok=1 ss rs
  ss="$(pe_signer "$staged_uki")"
  rs="none"
  [[ -n "$rollback_uki" ]] && rs="$(pe_signer "$rollback_uki")"
  case "$ss" in db|db-backup) ;; *) ok=0 ;; esac
  case "$rs" in db|db-backup|none) ;; *) ok=0 ;; esac
  printf '%s %s %s\n' "$ok" "$ss" "$rs"
}

cmd_resign() {
  need_root resign
  [[ -f "$KEYDIR/db.crt" ]] || yubiOS_die "Owner Secure Boot keys are not enrolled ($KEYDIR/db.crt missing)."
  YUBIOS_ESP="$ESP" YUBIOS_SB_KEYDIR="$KEYDIR" "$UKI_SYNC" --resign-entries --esp "$ESP" --keydir "$KEYDIR" --reason yubios-upgrade-resign
  local conf f bad=0
  while IFS=$'\t' read -r conf f; do
    owner_signed "$f" || { bad=$((bad + 1)); yubiOS_warn "Still not owner-signed: $f ($(basename "$conf"))"; }
  done < <(entries)
  [[ "$bad" -eq 0 ]] || { yubiOS_milestone "UPGRADE_RESIGN_FAIL unsigned=$bad"; exit 1; }
  sync -f "$ESP" 2>/dev/null || sync
  yubiOS_milestone "UPGRADE_RESIGN_OK esp=$ESP"
}

cmd_upgrade() {
  need_root upgrade
  [[ -e "$SB_MARK" ]] || yubiOS_die "Owner Secure Boot is not enrolled ($SB_MARK missing). Run yubiOS-enroll first."
  command -v bootc >/dev/null 2>&1 || yubiOS_die "bootc not found"
  local b0 s r staged_uki rollback_uki ok ss rs
  read -r b0 _ _ < <(bootc_digests)
  bootc upgrade
  read -r _ s r < <(bootc_digests)
  if [[ -z "$s" || "$s" == none ]]; then
    yubiOS_milestone "UPGRADE_NONE booted=$b0 (no staged deployment; already up to date?)"
    return 0
  fi
  staged_uki="$(uki_for_digest "$s")"
  if [[ -n "$staged_uki" ]]; then
    # bootc wrote the staged UKI (CI-signed): re-sign it in place, keep bootc's entry.
    YUBIOS_ESP="$ESP" YUBIOS_SB_KEYDIR="$KEYDIR" "$UKI_SYNC" --resign-entries --esp "$ESP" --keydir "$KEYDIR" --reason yubios-upgrade
  else
    # No UKI on the ESP for the staged digest: build one (kargs.d cmdline,
    # --devicetree-auto) for that digest and sign it.
    YUBIOS_ESP="$ESP" YUBIOS_SB_KEYDIR="$KEYDIR" YUBIOS_COMPOSEFS_DIGEST="$s" \
      ${YUBIOS_ROOTFS_FOR_UKIFY:+YUBIOS_ROOTFS_FOR_UKIFY="$YUBIOS_ROOTFS_FOR_UKIFY"} \
      "$UKI_SYNC" --esp "$ESP" --keydir "$KEYDIR" --reason yubios-upgrade
    staged_uki="$(uki_for_digest "$s")"
  fi
  [[ -n "$staged_uki" ]] || yubiOS_die "No UKI for staged digest $s on $ESP after re-sign."
  rollback_uki="$(uki_for_digest "$b0")"
  read -r ok ss rs < <(verify_pair "$staged_uki" "$rollback_uki")
  sync -f "$ESP" 2>/dev/null || sync
  mkdir -p "$(dirname "$STATE")"
  printf 'STAGED=%s\nPREVIOUS=%s\nTIME=%s\n' "$s" "$b0" "$(date -u +%s)" > "$STATE"
  if [[ "$ok" != 1 ]]; then
    yubiOS_milestone "UPGRADE_NOT_SAFE staged=$s signer=$ss rollback=$b0 rollback_signer=$rs"
    echo "Do NOT reboot: the staged or the rollback UKI is not owner-signed. Run: sudo yubiOS-upgrade resign" >&2
    exit 1
  fi
  yubiOS_milestone "UPGRADE_STAGED digest=$s signer=piv-slot-9a:$ss rollback=$b0 rollback_signer=$rs"
  echo "Reboot is safe: staged and rollback UKIs verify against the owner db."
}

cmd_rollback() {
  need_root rollback
  command -v bootc >/dev/null 2>&1 || yubiOS_die "bootc not found"
  local b0 r uki
  read -r b0 _ r < <(bootc_digests)
  bootc rollback
  uki="$(uki_for_digest "$r")"
  if [[ -n "$uki" ]] && ! owner_signed "$uki"; then
    yubiOS_log "Rollback UKI is not owner-signed; re-signing (PIN + touch)."
    YUBIOS_ESP="$ESP" YUBIOS_SB_KEYDIR="$KEYDIR" "$UKI_SYNC" --resign-entries --esp "$ESP" --keydir "$KEYDIR" --reason yubios-rollback
  fi
  if [[ -n "$uki" ]] && ! owner_signed "$uki"; then
    yubiOS_milestone "ROLLBACK_NOT_SAFE target=$r signer=$(pe_signer "$uki")"
    exit 1
  fi
  sync -f "$ESP" 2>/dev/null || sync
  mkdir -p "$(dirname "$STATE")"
  printf 'STAGED=%s\nPREVIOUS=%s\nTIME=%s\n' "$r" "$b0" "$(date -u +%s)" > "$STATE"
  yubiOS_milestone "ROLLBACK_STAGED target=${r:-unknown} signer=$([[ -n "$uki" ]] && pe_signer "$uki" || echo unknown) from=$b0"
}

cmd_verify() {
  local booted staged prev
  booted="$(booted_cmdline_digest)"
  [[ -n "$booted" ]] || read -r booted _ _ < <(bootc_digests)
  if [[ -f "$ESP/loader/entries/$TAMPER_NAME.conf" ]]; then
    yubiOS_milestone "TAMPER_REJECTED booted=$booted (firmware refused the byte-flipped UKI and fell back)"
    rm -f "$ESP/loader/entries/$TAMPER_NAME.conf" "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"
    sync -f "$ESP" 2>/dev/null || sync
  fi
  [[ -r "$STATE" ]] || { yubiOS_milestone "UPGRADE_VERIFY booted=$booted state=none"; return 0; }
  staged="$(sed -n 's/^STAGED=//p' "$STATE")"
  prev="$(sed -n 's/^PREVIOUS=//p' "$STATE")"
  if [[ -n "$staged" && "$booted" == *"$staged"* || ( -n "$booted" && "$staged" == *"$booted"* ) ]]; then
    yubiOS_milestone "UPGRADE_BOOT_OK booted=$booted"
  elif [[ -n "$prev" && ( "$booted" == *"$prev"* || "$prev" == *"$booted"* ) ]]; then
    yubiOS_milestone "UPGRADE_BOOT_ROLLED_BACK booted=$booted expected=$staged"
    return 1
  else
    yubiOS_milestone "UPGRADE_BOOT_UNKNOWN booted=$booted expected=$staged previous=$prev"
    return 1
  fi
}

cmd_tamper_check() {
  local mode="${1:-}" conf f bad=0 total=0 booted src
  case "$mode" in
    --cleanup)
      rm -f "$ESP/loader/entries/$TAMPER_NAME.conf" "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"
      sync -f "$ESP" 2>/dev/null || sync
      yubiOS_milestone "TAMPER_TEST_CLEANED esp=$ESP"
      return 0 ;;
    --stage-test)
      need_root tamper-check --stage-test
      booted="$(booted_cmdline_digest)"
      src="$(uki_for_digest "$booted")"
      [[ -n "$src" && -f "$src" ]] || yubiOS_die "Cannot find the booted UKI on $ESP."
      mkdir -p "$ESP/EFI/Linux/bootc"
      cp -f "$src" "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"
      # Flip one byte well inside the image (past the PE headers) so the
      # Authenticode digest no longer matches the signature.
      python3 - "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi" <<'PY'
import sys
p = sys.argv[1]
b = bytearray(open(p, "rb").read())
i = max(4096, len(b) // 2)
if i >= len(b):
    i = len(b) - 1
b[i] ^= 0xFF
open(p, "wb").write(b)
PY
      printf 'title yubiOS tamper test (must be refused)\nuki /EFI/Linux/bootc/%s.efi\nsort-key zz-yubios-tamper\n' "$TAMPER_NAME" \
        > "$ESP/loader/entries/$TAMPER_NAME.conf"
      if owner_signed "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"; then
        rm -f "$ESP/loader/entries/$TAMPER_NAME.conf" "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"
        yubiOS_die "The tampered copy still verifies; refusing to stage the test."
      fi
      bootctl set-oneshot "$TAMPER_NAME.conf" 2>/dev/null || true
      sync -f "$ESP" 2>/dev/null || sync
      yubiOS_milestone "TAMPER_TEST_STAGED entry=$TAMPER_NAME.conf (reboot; then run: sudo yubiOS-upgrade verify)"
      return 0 ;;
    "") ;;
    *) usage ;;
  esac
  while IFS=$'\t' read -r conf f; do
    [[ "$(basename "$conf")" == "$TAMPER_NAME.conf" ]] && continue
    total=$((total + 1))
    if ! owner_signed "$f"; then
      bad=$((bad + 1))
      yubiOS_warn "Not owner-signed: $f ($(basename "$conf"), signer=$(pe_signer "$f"))"
    fi
  done < <(entries)
  if [[ "$bad" -eq 0 ]]; then
    yubiOS_milestone "TAMPER_CHECK_OK entries=$total esp=$ESP"
    return 0
  fi
  yubiOS_milestone "TAMPER_CHECK_FAIL entries=$total not_owner_signed=$bad"
  return 1
}

cmd="${1:-status}"
[[ $# -gt 0 ]] && shift
case "$cmd" in
  status) cmd_status ;;
  check) cmd_check ;;
  upgrade|--apply) cmd_upgrade ;;
  resign|--resign) cmd_resign ;;
  rollback|--rollback) cmd_rollback ;;
  verify|--verify) cmd_verify ;;
  tamper-check|--tamper-test) cmd_tamper_check "$@" ;;
  -h|--help|help) sed -n '2,22p' "$0" ;;
  *) usage ;;
esac
