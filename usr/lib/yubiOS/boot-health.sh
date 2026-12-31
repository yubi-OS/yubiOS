#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# /usr/lib/yubiOS/boot-health.sh (/usr/bin/yubiOS-boot-health), ADR-039.
# ExecStart= of yubiOS-boot-health.service (Before=boot-complete.target).
#
# Health checks:
#   1. / is composefs, overlay or erofs
#   2. systemd-homed.service is active (when the unit exists)
#   3. with /dev/mapper/crypt: yubiOS-lvm-usr-overlay.service is active and
#      /var/home is a mountpoint
#   4. graphical default + gdm.service enabled: gdm.service turns active within
#      YUBIOS_HEALTH_GDM_WAIT_SEC (default 60) seconds
#
# Healthy: systemd-bless-boot good (best effort), then a direct rename of the
# booted <stem>+<counter>.conf to <stem>.conf on the FAT ESP (U-Boot sets no
# LoaderBootCountPath), BOOT_HEALTH_OK.
# Unhealthy: reboot only for an unblessed trial entry that has a rollback entry
# next to it (the boot counter then falls back). A blessed or single-entry system
# logs BOOT_HEALTH_WARN and keeps running, so it never boot-loops.
#
# Test overrides: YUBIOS_ESP_DIR, YUBIOS_PROC_CMDLINE, YUBIOS_STATE_DIR,
# YUBIOS_HEALTH_GDM_WAIT_SEC, YUBIOS_HEALTH_POLL_SEC, YUBIOS_CRYPT_MAPPER,
# YUBIOS_HOME_MOUNT, YUBIOS_BLESS_BOOT_BIN, YUBIOS_BOOT_ENTRIES_DIR,
# YUBIOS_REBOOT_CMD.
set -euo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

PROC_CMDLINE="${YUBIOS_PROC_CMDLINE:-/proc/cmdline}"
GDM_WAIT="${YUBIOS_HEALTH_GDM_WAIT_SEC:-60}"
POLL="${YUBIOS_HEALTH_POLL_SEC:-2}"
CRYPT_MAPPER="${YUBIOS_CRYPT_MAPPER:-/dev/mapper/crypt}"
HOME_MOUNT="${YUBIOS_HOME_MOUNT:-/var/home}"
BLESS_BIN="${YUBIOS_BLESS_BOOT_BIN:-/usr/lib/systemd/systemd-bless-boot}"
BOOT_ENTRIES_DIR="${YUBIOS_BOOT_ENTRIES_DIR:-/boot/loader/entries}"
TAMPER_PREFIX="yubios-tamper"
[[ "$GDM_WAIT" =~ ^[0-9]+$ ]] || GDM_WAIT=60
[[ "$POLL" =~ ^[0-9]+$ && "$POLL" -gt 0 ]] || POLL=2

ESP="${YUBIOS_ESP_DIR:-${ESP_DIR:-}}"
if [[ -z "$ESP" ]]; then
  for c in /run/yubiOS/efi /efi /boot/efi /boot; do
    if [[ -d "$c/loader/entries" ]]; then ESP="$c"; break; fi
  done
fi
ESP="${ESP:-/run/yubiOS/efi}"
ENTRIES="$ESP/loader/entries"

booted_digest() {
  [[ -r "$PROC_CMDLINE" ]] || return 0
  tr ' ' '\n' < "$PROC_CMDLINE" | sed -nE 's/^composefs=\??([0-9a-fA-F]+)$/\1/p; s/^composefs\.digest=v[12]-sha(256|512)-[0-9]+:\??([0-9a-fA-F]+)$/\2/p' | head -n1
}

entry_digest() {
  local d
  d="$(grep -oE 'bootc_composefs-[0-9A-Za-z]+\.efi' "$1" | head -n1 | sed -e 's/^bootc_composefs-//' -e 's/\.efi$//' || true)"
  [[ -n "$d" ]] || d="$(grep -oE '(^|[[:space:]])composefs=\??[0-9A-Fa-f]+' "$1" | head -n1 | sed -E 's/.*composefs=\??//' || true)"
  printf '%s\n' "$d"
}

unit_loaded() { [[ "$(systemctl show -p LoadState --value "$1" 2>/dev/null || true)" == loaded ]]; }

REASONS=()
fail() { REASONS+=("$1"); }

check_health() {
  local fstype waited=0
  # A trial must authenticate the booted layer before either blessing path.
  # The previous deployment has neither this marker nor a receipt for its digest.
  if [[ -e "${YUBIOS_LAYER_MARKER:-/usr/lib/yubiOS/layered-rpms}" ||
        ( "$1" =~ ^[a-f0-9]{128}$ && -d "$YUBIOS_STATE_DIR/layers/$1" ) ]]; then
    "${YUBIOS_UPGRADE_SH:-/usr/bin/yubiOS-upgrade}" verify-layer || fail "rpm-layer-verification"
  elif [[ -r "$YUBIOS_STATE_DIR/upgrade.state" ]] &&
       grep -q '^layer_boot_id=' "$YUBIOS_STATE_DIR/upgrade.state" &&
       grep -Fxq "staged_digest=$1" "$YUBIOS_STATE_DIR/upgrade.state"; then
    # A deliberate rollback to the unlayered base also has a driver receipt.
    "${YUBIOS_UPGRADE_SH:-/usr/bin/yubiOS-upgrade}" --verify || fail "rpm-layer-verification"
  fi
  fstype="$(findmnt -n -o FSTYPE / 2>/dev/null || true)"
  case "$fstype" in
    composefs|overlay|erofs) ;;
    *) fail "rootfs=${fstype:-unknown}" ;;
  esac
  if unit_loaded systemd-homed.service && ! systemctl is-active --quiet systemd-homed.service; then
    fail "systemd-homed-inactive"
  fi
  if [[ -e "$CRYPT_MAPPER" ]]; then
    systemctl is-active --quiet yubiOS-lvm-usr-overlay.service || fail "lvm-usr-overlay-inactive"
    mountpoint -q "$HOME_MOUNT" || fail "home-not-mounted"
  fi
  if [[ "$(systemctl get-default 2>/dev/null || true)" == graphical.target ]] && systemctl is-enabled --quiet gdm.service 2>/dev/null; then
    until systemctl is-active --quiet gdm.service; do
      if [[ "$waited" -ge "$GDM_WAIT" ]]; then
        fail "gdm-inactive-after-${GDM_WAIT}s"
        break
      fi
      sleep "$POLL"
      waited=$((waited + POLL))
    done
  fi
  [[ "${#REASONS[@]}" -eq 0 ]]
}

# Strip the +L / +L-D counter from every entry in dir $1 that boots digest $2.
# Prints the number of entries renamed.
bless_dir() {
  local dir="$1" booted="$2" conf name stem n=0
  [[ -d "$dir" && -n "$booted" ]] || { echo 0; return 0; }
  for conf in "$dir"/*+*.conf; do
    [[ -f "$conf" ]] || continue
    [[ "$(entry_digest "$conf")" == "$booted" ]] || continue
    name="$(basename "$conf")"
    stem="${name%.conf}"
    stem="${stem%%+*}"
    mv -f "$conf" "$dir/$stem.conf"
    n=$((n + 1))
  done
  [[ "$n" -gt 0 ]] && { sync -f "$dir" 2>/dev/null || sync; }
  echo "$n"
}

on_healthy() {
  local booted="$1" blessed=already n conf name
  if [[ -x "$BLESS_BIN" ]]; then
    SYSTEMD_ESP_PATH="$ESP" "$BLESS_BIN" good >/dev/null 2>&1 || true
  fi
  n="$(bless_dir "$ENTRIES" "$booted")"
  [[ "$n" -gt 0 ]] && blessed=yes
  if [[ -d "$BOOT_ENTRIES_DIR" && "$(readlink -f "$BOOT_ENTRIES_DIR")" != "$(readlink -f "$ENTRIES")" ]]; then
    n="$(bless_dir "$BOOT_ENTRIES_DIR" "$booted")"
    [[ "$n" -gt 0 ]] && blessed=yes
  fi
  for conf in "$ENTRIES"/*+0.conf "$ENTRIES"/*+0-*.conf; do
    [[ -f "$conf" ]] || continue
    name="$(basename "$conf")"
    [[ -n "$booted" && "$(entry_digest "$conf")" != "$booted" ]] || continue
    yubiOS_milestone "UPGRADE_AUTO_FALLBACK booted=$booted exhausted_entry=$name"
  done
  yubiOS_milestone "BOOT_HEALTH_OK composefs=${booted:-unknown} blessed=$blessed"
  exit 0
}

on_unhealthy() {
  local booted="$1" reason="$2" trial_boot=0 has_rollback=0 conf name
  local -a reboot_cmd=()
  for conf in "$ENTRIES"/*.conf; do
    [[ -f "$conf" ]] || continue
    name="$(basename "$conf")"
    case "$name" in "$TAMPER_PREFIX"*) continue ;; esac
    if [[ -n "$booted" && "$(entry_digest "$conf")" == "$booted" ]]; then
      case "$name" in *+*.conf) trial_boot=1 ;; esac
    else
      has_rollback=1
    fi
  done
  if [[ "$trial_boot" == 1 && "$has_rollback" == 1 ]]; then
    yubiOS_milestone "BOOT_HEALTH_FAIL_REBOOT composefs=$booted reason=$reason -> rebooting into boot-counter fallback"
    sync
    read -r -a reboot_cmd <<< "${YUBIOS_REBOOT_CMD:-systemctl --no-block reboot}"
    "${reboot_cmd[@]}" || true
    exit 1
  fi
  yubiOS_milestone "BOOT_HEALTH_WARN composefs=${booted:-unknown} reason=$reason (steady-state or no rollback entry; skipping reboot)"
  # Keep systemd-bless-boot blocked even if we have no safe reboot target.
  [[ "$reason" != *rpm-layer-verification* ]] || exit 1
  exit 0
}

main() {
  local booted reason
  booted="$(booted_digest)"
  if check_health "$booted"; then
    on_healthy "$booted"
  fi
  reason="$(IFS=,; printf '%s' "${REASONS[*]}")"
  on_unhealthy "$booted" "$reason"
}

main "$@"
