#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# /usr/lib/yubiOS/bootcount-finalize.sh (ADR-039)
# ExecStop= of yubiOS-bootcount-finalize.service. The unit is ordered
# Before=bootc-finalize-staged.service, so at shutdown systemd stops
# bootc-finalize-staged.service first (loader/entries.staged/ is swapped into
# loader/entries/) and runs this script after it.
#
# 1. Find the new primary BLS entry: a live entry whose composefs digest differs
#    from the booted one and that sorts first (sort-key ...-0, or a *-1.conf /
#    *-1+*.conf file name).
# 2. Owner-signature guard: on an owner-enrolled system (.sb-enrolled), a primary
#    entry whose UKI verifies against neither db.crt nor db-backup.crt (a bare
#    `bootc upgrade` that skipped `yubiOS-upgrade`) is demoted below the
#    owner-signed rollback entry, so UEFI Secure Boot never refuses the default.
# 3. Otherwise arm the entry with +$YUBIOS_BOOT_TRIES (default 3) boot tries when
#    it carries no counter yet.
#
# Test overrides: YUBIOS_ESP_DIR, YUBIOS_PROC_CMDLINE, YUBIOS_STATE_DIR,
# YUBIOS_SB_KEYDIR, YUBIOS_SB_ENROLLED_MARK, YUBIOS_BOOT_TRIES.
set -euo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

STATE_DIR="${YUBIOS_STATE_DIR:-/var/lib/yubiOS}"
KEYDIR="${YUBIOS_SB_KEYDIR:-$STATE_DIR/secureboot}"
SB_MARK="${YUBIOS_SB_ENROLLED_MARK:-$STATE_DIR/.sb-enrolled}"
PROC_CMDLINE="${YUBIOS_PROC_CMDLINE:-/proc/cmdline}"
BOOT_TRIES="${YUBIOS_BOOT_TRIES:-3}"
[[ "$BOOT_TRIES" =~ ^[1-9][0-9]*$ ]] || BOOT_TRIES=3
TAMPER_PREFIX="yubios-tamper"

ESP="${YUBIOS_ESP_DIR:-${ESP_DIR:-}}"
if [[ -z "$ESP" ]]; then
  for c in /run/yubiOS/efi /efi /boot/efi /boot; do
    if [[ -d "$c/loader/entries" ]]; then ESP="$c"; break; fi
  done
fi
ENTRIES="${ESP:+$ESP/loader/entries}"

booted_digest() {
  [[ -r "$PROC_CMDLINE" ]] || return 0
  tr ' ' '\n' < "$PROC_CMDLINE" | sed -nE 's/^composefs=\??([0-9a-fA-F]+)$/\1/p; s/^composefs\.digest=v[12]-sha(256|512)-[0-9]+:\??([0-9a-fA-F]+)$/\2/p' | head -n1
}

# Composefs digest a BLS entry boots (UKI file name, else composefs= option).
entry_digest() {
  local d
  d="$(grep -oE 'bootc_composefs-[0-9A-Za-z]+\.efi' "$1" | head -n1 | sed -e 's/^bootc_composefs-//' -e 's/\.efi$//' || true)"
  [[ -n "$d" ]] || d="$(grep -oE '(^|[[:space:]])composefs=\??[0-9A-Fa-f]+' "$1" | head -n1 | sed -E 's/.*composefs=\??//' || true)"
  printf '%s\n' "$d"
}

entry_uki() { awk '$1 == "uki" || $1 == "efi" {print $2; exit}' "$1"; }

# Primary sort order: sort-key ending in -0, or a *-1.conf / *-1+*.conf name.
is_primary() {
  local name sk
  name="$(basename "$1")"
  sk="$(awk '$1 == "sort-key" {print $2; exit}' "$1")"
  [[ "$sk" == *-0 ]] && return 0
  case "$name" in *-1.conf|*-1+*.conf) return 0 ;; esac
  return 1
}

owner_verifies() {
  local c
  for c in "$KEYDIR/db.crt" "$KEYDIR/db-backup.crt"; do
    [[ -f "$c" ]] || continue
    sbverify --cert "$c" "$1" >/dev/null 2>&1 && return 0
  done
  return 1
}

set_sort_key() {
  local conf="$1" key="$2" tmp="$1.yubios-tmp"
  if grep -q '^sort-key[[:space:]]' "$conf"; then
    sed "s/^sort-key[[:space:]].*/sort-key $key/" "$conf" > "$tmp"
  else
    { cat "$conf"; printf 'sort-key %s\n' "$key"; } > "$tmp"
  fi
  mv -f "$tmp" "$conf"
}

sync_esp() { sync -f "$ENTRIES" 2>/dev/null || sync; }

main() {
  local conf n=0 booted primary="" d name uki stem rollback=""
  [[ -n "$ENTRIES" && -d "$ENTRIES" ]] || exit 0
  for conf in "$ENTRIES"/*.conf; do
    [[ -f "$conf" ]] || continue
    case "$(basename "$conf")" in "$TAMPER_PREFIX"*) continue ;; esac
    n=$((n + 1))
  done
  [[ "$n" -ge 2 ]] || exit 0
  booted="$(booted_digest)"
  [[ -n "$booted" ]] || exit 0

  for conf in "$ENTRIES"/*.conf; do
    [[ -f "$conf" ]] || continue
    case "$(basename "$conf")" in "$TAMPER_PREFIX"*) continue ;; esac
    d="$(entry_digest "$conf")"
    [[ -n "$d" ]] || continue
    if [[ "$d" == "$booted" ]]; then
      [[ -z "$rollback" ]] && rollback="$conf"
      continue
    fi
    if [[ -z "$primary" ]] && is_primary "$conf"; then primary="$conf"; fi
  done
  [[ -n "$primary" ]] || exit 0
  name="$(basename "$primary")"
  uki="$ESP$(entry_uki "$primary")"

  if [[ -e "$SB_MARK" ]]; then
    if ! command -v sbverify >/dev/null 2>&1; then
      yubiOS_warn "sbverify not found; skipping the owner-signature guard for $name"
    elif ! owner_verifies "$uki"; then
      set_sort_key "$primary" zzz-unsigned-staged
      [[ -n "$rollback" ]] && set_sort_key "$rollback" bootc-fedora-0
      sync_esp
      yubiOS_milestone "BOOTCOUNT_GUARD_UNSIGNED_STAGED uki=$uki (kept owner-signed rollback as default; run yubiOS-upgrade resign)"
      exit 0
    fi
  fi

  case "$name" in
    *+*.conf) exit 0 ;;
  esac
  stem="${name%.conf}"
  mv -f "$primary" "$ENTRIES/${stem}+${BOOT_TRIES}.conf"
  sync_esp
  yubiOS_milestone "BOOTCOUNT_ARMED entry=${stem}+${BOOT_TRIES}.conf"
}

main "$@"
