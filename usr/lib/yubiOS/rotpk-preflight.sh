#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS hardware trust and storage preflight (OMN-45 / OMN-46). READ-ONLY.
#
# Reports, without changing any state:
#   - SoC (/proc/device-tree/compatible) and its OP-TEE HUK class
#   - ROTPK path (rk3588 OTP RSA hash capable; rk3399/rk3566 Path B only)
#   - eMMC RPMB devices and, if mmc-utils is installed, the RPMB write
#     counter state via `mmc rpmb read-counter` (a nonce read, never a write)
#   - the RPMB key policy (rpmb_policy=) those two imply for this board
#   - the eMMC host state (emmc_status=): a host that is enabled in the DT
#     but enumerates no card is reported as unreachable-or-unseated, never
#     as "no eMMC" (ROCK 5B fe2e0000 has a module fitted; OMN-46)
#   - the anti-rollback counter backend (counter_backend=) and its read-only
#     state (counter_state=): rk3588 secure OTP words 0x54..0x55 (unary,
#     64 steps), rk3399 eMMC RPMB write counter (blocked until a secret HUK)
#   - /dev/tpm0 and /dev/tpmrm0
#   - SecureBoot / SetupMode efivars
#   - /usr mount ro/rw flag and /run/yubiOS/usr-upper.sha256
#   - audit= on /proc/cmdline
#   - RPMB/fTPM fields of the firmware BUILD-MANIFEST.txt, when present
#
# It never programs an RPMB key, never issues an RPMB write, never opens the
# Rockchip secure-boot PTA, and never calls a fuse/burn SMC. The only external
# command it runs against hardware is `mmc rpmb read-counter`, through
# rpmb_read_counter() below, which refuses any other mmc sub-command.
#
# Usage:
#   rotpk-preflight.sh                 human-readable report
#   rotpk-preflight.sh --json          JSON report on stdout
#   rotpk-preflight.sh --boot-summary  one "[yubiOS] BETA_HW_PREFLIGHT ..." line
#                                      on stdout and /dev/kmsg (<5> notice)
#   rotpk-preflight.sh --counter-dry-run N [--counter-from M | --counter-raw W0,W1]
#                                      plan the rk3588 OTP unary bits for index
#                                      N and validate the step is monotonic;
#                                      prints the plan, programs nothing
#
# Test hooks (all optional):
#   YUBIOS_PREFLIGHT_SYSROOT      prefix for /proc, /sys, /dev, /run, /boot (default /)
#   YUBIOS_PREFLIGHT_MMC          mmc-utils binary (default: `command -v mmc`)
#   YUBIOS_PREFLIGHT_KMSG         kmsg sink for --boot-summary (default /dev/kmsg)
#   YUBIOS_PREFLIGHT_FW_MANIFEST  firmware BUILD-MANIFEST.txt to read
#
# Firmware-published markers (read-only here). yubiOS-rollback-check.service
# (rollback-counter.sh check) writes the /run ones from the OP-TEE PTAs
# before this unit runs (ADR-038):
#   /proc/device-tree/chosen/yubios,rollback-index  big-endian u32 OTP index
#   /run/yubiOS/rollback-counter                    "index=N capacity=64 sim=M
#                                                   mode=... backend=..."
#   /proc/device-tree/chosen/yubios,huk-status      provisioned-secure |
#   /run/yubiOS/huk-status                          unprovisioned | zero-stub
#   /run/yubiOS/sefuse-probe.json                   rk3399 SeFuse STATUS and
#                                                   PROBE_PUBLIC words ("efuse1")

set -euo pipefail

PREFLIGHT_SYSROOT="${YUBIOS_PREFLIGHT_SYSROOT:-/}"

pf_path() {
  local rel="${1#/}"
  if [[ "$PREFLIGHT_SYSROOT" == "/" ]]; then
    printf '/%s\n' "$rel"
  else
    printf '%s/%s\n' "${PREFLIGHT_SYSROOT%/}" "$rel"
  fi
}

# SoC from the NUL-separated DT compatible list. Prints rk3399, rk3588,
# rk3566, rk3568, other-dt (a DT without a known Rockchip SoC) or none.
pf_detect_soc() {
  local compat
  compat="$(pf_path /proc/device-tree/compatible)"
  if [[ ! -r "$compat" ]]; then
    printf 'none\n'
    return 0
  fi
  local entries
  entries="$(tr '\0' '\n' < "$compat" 2>/dev/null || true)"
  local soc
  for soc in rk3399 rk3588 rk3566 rk3568; do
    if grep -qx "rockchip,${soc}" <<<"$entries"; then
      printf '%s\n' "$soc"
      return 0
    fi
  done
  printf 'other-dt\n'
}

pf_dt_model() {
  local model text=""
  model="$(pf_path /proc/device-tree/model)"
  if [[ -r "$model" ]]; then
    text="$(tr -d '\0' < "$model" 2>/dev/null | tr -c '[:alnum:] ._/+()-' '_' || true)"
  fi
  text="${text:0:96}"
  printf '%s\n' "${text:-unknown}"
}

# OP-TEE HUK class at the pinned optee_os ref (matches huk_source in the
# ci_firmware-rk.yml firmware manifest):
#   rk3399          weak zero stub: no per-device secret, never program RPMB.
#                   The live SeFuse (EFUSE1) state comes from
#                   /run/yubiOS/huk-status and sefuse-probe.json.
#   rk3588          OTP HUK read from OTP words 0x104..0x107. Since optee_os
#                   632e997f a blank HUK is fused only by the attended
#                   huk_otp_ceremony build (otp_huk_autofuse=no).
#   rk3566/rk3568   OTP HUK, fused by OP-TEE on first boot when blank
#                   (otp_huk_autofuse=yes)
pf_huk_class() {
  case "$1" in
    rk3399) printf 'zero-stub-no-rpmb-write\n' ;;
    rk3588|rk3566|rk3568) printf 'otp-huk\n' ;;
    *) printf 'unknown\n' ;;
  esac
}

pf_rotpk_path() {
  case "$1" in
    rk3588) printf 'otp-rsa-hash-capable(path-a-unproven)\n' ;;
    rk3399|rk3566|rk3568) printf 'none(path-b-only)\n' ;;
    *) printf 'unknown\n' ;;
  esac
}

pf_efivar_byte() {
  local prefix="$1" efidir f byte_hex
  efidir="$(pf_path /sys/firmware/efi/efivars)"
  [[ -d "$efidir" ]] || return 1
  for f in "$efidir/${prefix}"*; do
    [[ -r "$f" ]] || continue
    byte_hex="$(od -An -tx1 -j4 -N1 "$f" 2>/dev/null | tr -d '[:space:]')"
    if [[ -n "$byte_hex" ]]; then
      printf '%d\n' "$((16#$byte_hex))"
      return 0
    fi
  done
  return 1
}

pf_tpm_state() {
  local t0 trm
  t0="$(pf_path /dev/tpm0)"
  trm="$(pf_path /dev/tpmrm0)"
  if [[ -e "$t0" && -e "$trm" ]]; then
    printf 'tpm0+tpmrm0\n'
  elif [[ -e "$trm" ]]; then
    printf 'tpmrm0\n'
  elif [[ -e "$t0" ]]; then
    printf 'tpm0\n'
  else
    printf 'none\n'
  fi
}

# RPMB key policy for this board, derived from the HUK class and the observed
# counter state. Explains *why* an RPMB key is (not) programmed; never acts.
#   emmc-unreachable  no /dev/mmcblk*rpmb, but the SoC eMMC host is enabled
#                     in the DT and enumerated no card: a fitted module that
#                     is unseated or has a bad board-to-board connection
#   no-rpmb-device    no /dev/mmcblk*rpmb and no enabled eMMC host evidence
#   refused-zero-huk  zero-stub HUK SoC: key programming is refused forever, so
#                     key-not-programmed is the intended state (ADR-019)
#   ceremony-pending  OTP-HUK SoC, key not programmed yet: only the attended
#                     CID-pinned ceremony (yubiOS-enroll-rpmb) may program it
#   provisioned       OTP-HUK SoC, every RPMB key programmed (counter readable)
#   unknown           anything else (unreadable state, mixed state, unknown SoC)
pf_rpmb_policy() {
  local huk="$1" devs="$2" counter="$3" emmc="${4:-unknown}" state all_prog=1 all_unprog=1
  local -a states=()
  if [[ "$devs" == "none" ]]; then
    case "$emmc" in
      unreachable-or-unseated|host-not-probed) printf 'emmc-unreachable\n' ;;
      *) printf 'no-rpmb-device\n' ;;
    esac
    return 0
  fi
  if [[ "$huk" == "zero-stub-no-rpmb-write" ]]; then
    printf 'refused-zero-huk\n'
    return 0
  fi
  IFS=, read -r -a states <<<"$counter"
  [[ "${#states[@]}" -gt 0 ]] || { printf 'unknown\n'; return 0; }
  for state in "${states[@]}"; do
    [[ "$state" == key-programmed* ]] || all_prog=0
    [[ "$state" == "key-not-programmed" ]] || all_unprog=0
  done
  if [[ "$huk" == "otp-huk" && "$all_prog" -eq 1 ]]; then
    printf 'provisioned\n'
  elif [[ "$huk" == "otp-huk" && "$all_unprog" -eq 1 ]]; then
    printf 'ceremony-pending\n'
  else
    printf 'unknown\n'
  fi
}

# Lists RPMB character devices, one path per line.
pf_rpmb_devices() {
  local devdir d
  devdir="$(pf_path /dev)"
  for d in "$devdir"/mmcblk*rpmb; do
    [[ -e "$d" ]] || continue
    printf '%s\n' "$d"
  done
}

pf_mmc_bin() {
  if [[ -n "${YUBIOS_PREFLIGHT_MMC:-}" ]]; then
    [[ -x "$YUBIOS_PREFLIGHT_MMC" ]] && printf '%s\n' "$YUBIOS_PREFLIGHT_MMC"
    return 0
  fi
  command -v mmc 2>/dev/null || true
}

# The ONLY hardware command this tool may run. Hard-codes the read-only
# sub-command; there is no code path that passes write-key, write-block or
# any other mmc verb.
rpmb_read_counter() {
  local mmc_bin="$1" dev="$2"
  local -a cmd=("$mmc_bin" rpmb read-counter "$dev")
  if command -v timeout >/dev/null 2>&1; then
    timeout 10 "${cmd[@]}" 2>&1
  else
    "${cmd[@]}" 2>&1
  fi
}

# Prints key-programmed:counter=N | key-not-programmed | error | mmc-utils-missing
pf_rpmb_counter_state() {
  local dev="$1" mmc_bin out rc counter_hex
  mmc_bin="$(pf_mmc_bin)"
  if [[ -z "$mmc_bin" ]]; then
    printf 'mmc-utils-missing\n'
    return 0
  fi
  rc=0
  out="$(rpmb_read_counter "$mmc_bin" "$dev")" || rc=$?
  counter_hex=""
  if [[ "$out" =~ [Cc]ounter\ value:[[:space:]]*(0x[0-9A-Fa-f]{1,8}) ]]; then
    counter_hex="${BASH_REMATCH[1]}"
  fi
  if [[ "$rc" -eq 0 && -n "$counter_hex" ]]; then
    printf 'key-programmed:counter=%d\n' "$((counter_hex))"
  elif grep -Eqi 'retcode 0x0*7\b|0x0007|key not programmed|authentication key not yet programmed' <<<"$out"; then
    printf 'key-not-programmed\n'
  else
    printf 'error\n'
  fi
}

# eMMC host controller per SoC (DT unit address of the SDHCI eMMC host).
pf_emmc_host_addr() {
  case "$1" in
    rk3588) printf 'fe2e0000\n' ;;
    rk3399) printf 'fe330000\n' ;;
    rk3566|rk3568) printf 'fe310000\n' ;;
    *) printf '\n' ;;
  esac
}

# eMMC host state, independent of RPMB:
#   present                 an RPMB character device exists
#   present-no-rpmb         a card enumerated on the eMMC host, no RPMB node
#   unreachable-or-unseated host enabled and probed, no card answered
#                           (U-Boot: "Card did not respond to voltage
#                           select! : -110"); check the module seating
#   host-not-probed         host enabled in the DT, no mmc_host in sysfs
#   host-disabled           DT node status is not "okay"
#   not-described           SoC known, no eMMC host node in the live DT
#   unknown                 SoC without an eMMC host entry
pf_emmc_status() {
  local soc="$1" devs="$2" addr node st h target card_found=0 host_found=0 c
  if [[ "$devs" != "none" ]]; then
    printf 'present\n'
    return 0
  fi
  addr="$(pf_emmc_host_addr "$soc")"
  if [[ -z "$addr" ]]; then
    printf 'unknown\n'
    return 0
  fi
  node=""
  for c in "$(pf_path "/proc/device-tree/mmc@${addr}")" "$(pf_path "/proc/device-tree/soc/mmc@${addr}")"; do
    [[ -d "$c" ]] && { node="$c"; break; }
  done
  if [[ -z "$node" ]]; then
    printf 'not-described\n'
    return 0
  fi
  if [[ -r "$node/status" ]]; then
    st="$(tr -d '\0' < "$node/status" 2>/dev/null || true)"
    if [[ "$st" != "okay" && "$st" != "ok" ]]; then
      printf 'host-disabled\n'
      return 0
    fi
  fi
  for h in "$(pf_path /sys/class/mmc_host)"/mmc*; do
    [[ -e "$h" ]] || continue
    target="$(readlink -f "$h" 2>/dev/null || true)"
    [[ "$target" == *"/${addr}.mmc/"* ]] || continue
    host_found=1
    for c in "$h"/"$(basename "$h")":*; do
      [[ -d "$c" ]] || continue
      card_found=1
    done
  done
  if [[ "$host_found" -eq 0 ]]; then
    printf 'host-not-probed\n'
  elif [[ "$card_found" -eq 1 ]]; then
    printf 'present-no-rpmb\n'
  else
    printf 'unreachable-or-unseated\n'
  fi
}

# Anti-rollback counter backend per SoC (ADR-038).
pf_counter_backend() {
  case "$1" in
    rk3588) printf 'rk3588-otp\n' ;;
    rk3399) printf 'rk3399-rpmb\n' ;;
    rk3566|rk3568) printf 'rk356x-rpmb\n' ;;
    *) printf 'none\n' ;;
  esac
}

# rk3588 secure OTP rollback words (Rockchip layout: OTP_UBOOT_ROLLBACK_OFFSET
# 0x150 bytes = OTP_S words 0x54..0x55, unary, 2 x 32 = 64 steps).
PF_OTP_ROLLBACK_WORD0=0x54
PF_OTP_ROLLBACK_WORDS=2
PF_OTP_ROLLBACK_CAPACITY=$((PF_OTP_ROLLBACK_WORDS * 32))

# Prints the unary (base-1) word value for N set bits, 0..32.
pf_unary_word() {
  local n="$1"
  if (( n <= 0 )); then
    printf '0\n'
  elif (( n >= 32 )); then
    printf '%d\n' $((0xffffffff))
  else
    printf '%d\n' $(((1 << n) - 1))
  fi
}

# Decodes raw rollback words (comma list, hex or decimal) into an index.
# Prints the index, or "corrupt" when a word is not of the form 2^k-1 or a
# later word has bits while an earlier word is not full.
pf_otp_decode() {
  local raw="$1" w v k total=0 open=1
  local -a words=()
  IFS=, read -r -a words <<<"$raw"
  [[ "${#words[@]}" -eq "$PF_OTP_ROLLBACK_WORDS" ]] || { printf 'corrupt\n'; return 0; }
  for w in "${words[@]}"; do
    [[ "$w" =~ ^(0[xX][0-9A-Fa-f]{1,8}|[0-9]{1,10})$ ]] || { printf 'corrupt\n'; return 0; }
    v=$((w))
    (( v <= 0xffffffff )) || { printf 'corrupt\n'; return 0; }
    (( (v & (v + 1)) == 0 )) || { printf 'corrupt\n'; return 0; }
    k=0
    while (( (v >> k) & 1 )); do k=$((k + 1)); done
    if (( open == 0 && k > 0 )); then
      printf 'corrupt\n'
      return 0
    fi
    (( k < 32 )) && open=0
    total=$((total + k))
  done
  printf '%d\n' "$total"
}

# Plans a monotonic step from index FROM to index TO. Writes nothing.
# Prints one "word 0xNN: 0xOLD -> 0xNEW (program 0xBITS)" line per word and
# returns 0, or prints "REFUSED: ..." and returns 3.
pf_otp_plan() {
  local from="$1" to="$2" i old new rem_from rem_to bits
  if ! [[ "$from" =~ ^[0-9]+$ && "$to" =~ ^[0-9]+$ ]]; then
    printf 'REFUSED: counter indexes must be non-negative integers\n'
    return 3
  fi
  if (( to > PF_OTP_ROLLBACK_CAPACITY )); then
    printf 'REFUSED: index %d exceeds the OTP capacity of %d steps\n' "$to" "$PF_OTP_ROLLBACK_CAPACITY"
    return 3
  fi
  if (( to < from )); then
    printf 'REFUSED: index %d is below the fused index %d; OTP bits only go 0->1, a counter never decreases\n' "$to" "$from"
    return 3
  fi
  rem_from="$from"
  rem_to="$to"
  for ((i = 0; i < PF_OTP_ROLLBACK_WORDS; i++)); do
    old="$(pf_unary_word "$((rem_from > 32 ? 32 : rem_from))")"
    new="$(pf_unary_word "$((rem_to > 32 ? 32 : rem_to))")"
    rem_from=$((rem_from > 32 ? rem_from - 32 : 0))
    rem_to=$((rem_to > 32 ? rem_to - 32 : 0))
    if (( (old & ~new) != 0 )); then
      printf 'REFUSED: word 0x%02x would clear fused bits\n' "$((PF_OTP_ROLLBACK_WORD0 + i))"
      return 3
    fi
    bits=$((new & ~old))
    printf 'word 0x%02x: 0x%08x -> 0x%08x (program 0x%08x)\n' "$((PF_OTP_ROLLBACK_WORD0 + i))" "$old" "$new" "$bits"
  done
  return 0
}

# Firmware-published rollback index, if any: "N" or empty.
pf_published_rollback_index() {
  local dt run hex line
  dt="$(pf_path /proc/device-tree/chosen/yubios,rollback-index)"
  run="$(pf_path /run/yubiOS/rollback-counter)"
  if [[ -r "$dt" ]]; then
    hex="$(od -An -tx1 -N4 "$dt" 2>/dev/null | tr -d '[:space:]')"
    if [[ "$hex" =~ ^[0-9a-f]{8}$ ]]; then
      printf '%d\n' "$((16#$hex))"
      return 0
    fi
  fi
  if [[ -r "$run" ]]; then
    line="$(grep -Eo 'index=[0-9]{1,3}' "$run" | head -n 1 || true)"
    if [[ -n "$line" ]]; then
      printf '%d\n' "$((10#${line#index=}))"
      return 0
    fi
  fi
  printf '\n'
}

# Firmware-published HUK status, defaulting to the SoC table.
pf_huk_status() {
  local soc="$1" f v
  for f in /proc/device-tree/chosen/yubios,huk-status /run/yubiOS/huk-status; do
    f="$(pf_path "$f")"
    [[ -r "$f" ]] || continue
    v="$(tr -d '\0' < "$f" 2>/dev/null | tr -cd '[:alnum:]-' | head -c 32)"
    case "$v" in
      provisioned-secure|unprovisioned|zero-stub)
        printf '%s\n' "$v"
        return 0
        ;;
    esac
  done
  case "$soc" in
    rk3399) printf 'zero-stub\n' ;;
    rk3588|rk3566|rk3568) printf 'otp-unverified\n' ;;
    *) printf 'unknown\n' ;;
  esac
}

# rk3399 SeFuse EFUSE1 state published by rollback-counter.sh from the
# yubios.rk3399.sefuse.pta STATUS command: efuse1-unprogrammed |
# efuse1-provisioned | efuse1-partial | ephemeral-sim, "unknown" when the
# marker is absent, "n/a" on other SoCs.
pf_sefuse_state() {
  local soc="$1" f v=""
  if [[ "$soc" != "rk3399" ]]; then
    printf 'n/a\n'
    return 0
  fi
  f="$(pf_path /run/yubiOS/sefuse-probe.json)"
  if [[ -r "$f" ]]; then
    v="$(grep -Eo '"efuse1": *"(efuse1-unprogrammed|efuse1-provisioned|efuse1-partial|ephemeral-sim)"' "$f" | head -n 1 | sed -E 's/.*"(e[a-z0-9-]+)"$/\1/' || true)"
  fi
  printf '%s\n' "${v:-unknown}"
}

# Counter mode published with the index (simulation | hardware-armed |
# read-only | legacy-readonly | blocked-huk | rpmb-no-key), or "unpublished".
pf_counter_mode() {
  local run v=""
  run="$(pf_path /run/yubiOS/rollback-counter)"
  if [[ -r "$run" ]]; then
    v="$(grep -Eo 'mode=[a-z-]{1,24}' "$run" | head -n 1 || true)"
    v="${v#mode=}"
  fi
  printf '%s\n' "${v:-unpublished}"
}

# Read-only counter state for the backend.
pf_counter_state() {
  local backend="$1" huk_status="$2" rpmb_counter="$3" idx nvmem
  case "$backend" in
    rk3588-otp)
      idx="$(pf_published_rollback_index)"
      if [[ -n "$idx" ]]; then
        if (( idx > PF_OTP_ROLLBACK_CAPACITY )); then
          printf 'corrupt\n'
        else
          printf 'otp-index=%d/%d\n' "$idx" "$PF_OTP_ROLLBACK_CAPACITY"
        fi
        return 0
      fi
      nvmem="$(pf_path /sys/bus/nvmem/devices/rockchip-otp0/nvmem)"
      if [[ -e "$nvmem" ]]; then
        # Linux maps only OTP words 0x300..0x3ff (read_offset 0xc00). The
        # rollback words sit in the secure range and need an OP-TEE reader.
        printf 'needs-secure-reader\n'
      else
        printf 'otp-not-visible\n'
      fi
      ;;
    rk3399-rpmb|rk356x-rpmb)
      case "$rpmb_counter" in
        no-rpmb-device) printf 'no-rpmb-device\n' ;;
        *)
          if [[ "$backend" == "rk3399-rpmb" && "$huk_status" != "provisioned-secure" ]]; then
            printf 'blocked-%s-huk\n' "$huk_status"
          elif [[ "$rpmb_counter" =~ ^key-programmed:counter=([0-9]+)$ ]]; then
            printf 'rpmb-counter=%s\n' "${BASH_REMATCH[1]}"
          else
            printf 'rpmb-%s\n' "${rpmb_counter%%,*}"
          fi
          ;;
      esac
      ;;
    *) printf 'none\n' ;;
  esac
}

pf_usr_mount() {
  local mounts line mp opts usr_opts="" root_opts=""
  mounts="$(pf_path /proc/self/mounts)"
  [[ -r "$mounts" ]] || mounts="$(pf_path /proc/mounts)"
  if [[ ! -r "$mounts" ]]; then
    printf 'unknown unknown\n'
    return 0
  fi
  while IFS= read -r line; do
    mp="$(awk '{print $2}' <<<"$line")"
    opts="$(awk '{print $4}' <<<"$line")"
    case "$mp" in
      /usr) usr_opts="$opts" ;;
      /) root_opts="$opts" ;;
    esac
  done < "$mounts"
  local src="/usr" chosen="$usr_opts"
  if [[ -z "$chosen" ]]; then
    src="/"
    chosen="$root_opts"
  fi
  if [[ -z "$chosen" ]]; then
    printf 'unknown unknown\n'
  elif [[ ",${chosen}," == *,ro,* ]]; then
    printf 'ro %s\n' "$src"
  elif [[ ",${chosen}," == *,rw,* ]]; then
    printf 'rw %s\n' "$src"
  else
    printf 'unknown %s\n' "$src"
  fi
}

pf_usr_upper() {
  local f tok
  f="$(pf_path /run/yubiOS/usr-upper.sha256)"
  if [[ -r "$f" ]]; then
    tok="$(grep -Eo '\b[0-9a-f]{64}\b' "$f" | head -n 1 || true)"
    if [[ -n "$tok" ]]; then
      printf '%s\n' "$tok"
    else
      printf 'unparsed\n'
    fi
  else
    printf 'absent\n'
  fi
}

pf_audit() {
  local cmdline tok val="unset"
  cmdline="$(pf_path /proc/cmdline)"
  if [[ -r "$cmdline" ]]; then
    local -a toks=()
    read -r -a toks < "$cmdline" || true
    for tok in "${toks[@]}"; do
      case "$tok" in
        audit=*) val="${tok#audit=}" ;;
      esac
    done
  else
    val="unknown"
  fi
  printf '%s\n' "$val"
}

pf_fw_manifest() {
  local m
  if [[ -n "${YUBIOS_PREFLIGHT_FW_MANIFEST:-}" ]]; then
    [[ -r "$YUBIOS_PREFLIGHT_FW_MANIFEST" ]] && printf '%s\n' "$YUBIOS_PREFLIGHT_FW_MANIFEST"
    return 0
  fi
  for m in /boot/EFI/yubiOS/firmware/BUILD-MANIFEST.txt /boot/efi/EFI/yubiOS/firmware/BUILD-MANIFEST.txt /efi/EFI/yubiOS/firmware/BUILD-MANIFEST.txt; do
    m="$(pf_path "$m")"
    if [[ -r "$m" ]]; then
      printf '%s\n' "$m"
      return 0
    fi
  done
}

pf_manifest_value() {
  local file="$1" key="$2" v
  [[ -n "$file" && -r "$file" ]] || { printf 'unknown\n'; return 0; }
  v="$(sed -n "s/^${key}=//p" "$file" | tail -n 1 | tr -cd '[:alnum:]._>:+-')"
  printf '%s\n' "${v:-unknown}"
}

json_str() {
  local s="$1"
  s="${s//\\/\\\\}"
  s="${s//\"/\\\"}"
  printf '"%s"' "$s"
}

pf_collect() {
  SOC="$(pf_detect_soc)"
  MODEL="$(pf_dt_model)"
  HUK="$(pf_huk_class "$SOC")"
  ROTPK="$(pf_rotpk_path "$SOC")"
  SB="$(pf_efivar_byte SecureBoot- || printf 'unknown')"
  SETUPMODE="$(pf_efivar_byte SetupMode- || printf 'unknown')"
  TPM="$(pf_tpm_state)"
  RPMB_PATHS=()
  RPMB_NAMES=()
  RPMB_STATES=()
  local d
  while IFS= read -r d; do
    [[ -n "$d" ]] || continue
    RPMB_PATHS+=("$d")
    RPMB_NAMES+=("$(basename "$d")")
    RPMB_STATES+=("$(pf_rpmb_counter_state "$d")")
  done < <(pf_rpmb_devices)
  if [[ "${#RPMB_NAMES[@]}" -eq 0 ]]; then
    RPMB_DEVS="none"
    RPMB_COUNTER="no-rpmb-device"
  else
    RPMB_DEVS="$(IFS=,; printf '%s' "${RPMB_NAMES[*]}")"
    RPMB_COUNTER="$(IFS=,; printf '%s' "${RPMB_STATES[*]}")"
  fi
  EMMC_STATUS="$(pf_emmc_status "$SOC" "$RPMB_DEVS")"
  RPMB_POLICY="$(pf_rpmb_policy "$HUK" "$RPMB_DEVS" "$RPMB_COUNTER" "$EMMC_STATUS")"
  HUK_STATUS="$(pf_huk_status "$SOC")"
  COUNTER_BACKEND="$(pf_counter_backend "$SOC")"
  COUNTER_STATE="$(pf_counter_state "$COUNTER_BACKEND" "$HUK_STATUS" "$RPMB_COUNTER")"
  COUNTER_MODE="$(pf_counter_mode)"
  SEFUSE_STATE="$(pf_sefuse_state "$SOC")"
  read -r USR_MOUNT USR_SOURCE <<<"$(pf_usr_mount)"
  USR_UPPER="$(pf_usr_upper)"
  AUDIT="$(pf_audit)"
  FW_MANIFEST="$(pf_fw_manifest || true)"
  FW_RPMB_WRITE_KEY="$(pf_manifest_value "$FW_MANIFEST" rpmb_write_key)"
  FW_FTPM_NV="$(pf_manifest_value "$FW_MANIFEST" ftpm_nv)"
  FW_HUK_SOURCE="$(pf_manifest_value "$FW_MANIFEST" huk_source)"
}

pf_summary_line() {
  local upper_short="$USR_UPPER"
  [[ "$USR_UPPER" =~ ^[0-9a-f]{64}$ ]] && upper_short="sha256:${USR_UPPER:0:16}"
  printf '[yubiOS] BETA_HW_PREFLIGHT soc=%s huk=%s sb=%s setupmode=%s tpm=%s rpmb_devs=%s rpmb_counter=%s rpmb_policy=%s emmc_status=%s counter_backend=%s counter_state=%s usr_mount=%s usr_upper=%s audit=%s\n' \
    "$SOC" "$HUK" "$SB" "$SETUPMODE" "$TPM" "$RPMB_DEVS" "$RPMB_COUNTER" "$RPMB_POLICY" "$EMMC_STATUS" "$COUNTER_BACKEND" "$COUNTER_STATE" "$USR_MOUNT" "$upper_short" "$AUDIT"
}

pf_emit_json() {
  local i
  printf '{\n'
  printf '  "schema": 1,\n'
  printf '  "tool": "yubiOS-rotpk-preflight",\n'
  printf '  "read_only": true,\n'
  printf '  "soc": %s,\n' "$(json_str "$SOC")"
  printf '  "model": %s,\n' "$(json_str "$MODEL")"
  printf '  "huk_class": %s,\n' "$(json_str "$HUK")"
  printf '  "rotpk_path": %s,\n' "$(json_str "$ROTPK")"
  printf '  "secure_boot": %s,\n' "$(json_str "$SB")"
  printf '  "setup_mode": %s,\n' "$(json_str "$SETUPMODE")"
  printf '  "tpm": %s,\n' "$(json_str "$TPM")"
  printf '  "rpmb": ['
  for i in "${!RPMB_NAMES[@]}"; do
    [[ "$i" -gt 0 ]] && printf ','
    printf '\n    {"device": %s, "counter_state": %s}' "$(json_str "${RPMB_NAMES[$i]}")" "$(json_str "${RPMB_STATES[$i]}")"
  done
  [[ "${#RPMB_NAMES[@]}" -gt 0 ]] && printf '\n  '
  printf '],\n'
  printf '  "rpmb_devs": %s,\n' "$(json_str "$RPMB_DEVS")"
  printf '  "rpmb_counter": %s,\n' "$(json_str "$RPMB_COUNTER")"
  printf '  "rpmb_policy": %s,\n' "$(json_str "$RPMB_POLICY")"
  printf '  "huk_class_source": "soc-table",\n'
  printf '  "rpmb_key_programming_allowed": %s,\n' "$([[ "$HUK" == "otp-huk" ]] && printf true || printf false)"
  printf '  "emmc_status": %s,\n' "$(json_str "$EMMC_STATUS")"
  printf '  "emmc_host": %s,\n' "$(json_str "$(pf_emmc_host_addr "$SOC")")"
  printf '  "huk_status": %s,\n' "$(json_str "$HUK_STATUS")"
  printf '  "counter_backend": %s,\n' "$(json_str "$COUNTER_BACKEND")"
  printf '  "counter_state": %s,\n' "$(json_str "$COUNTER_STATE")"
  printf '  "counter_capacity": %s,\n' "$([[ "$COUNTER_BACKEND" == "rk3588-otp" ]] && printf '%d' "$PF_OTP_ROLLBACK_CAPACITY" || printf null)"
  printf '  "counter_writes_allowed": false,\n'
  printf '  "counter_mode": %s,\n' "$(json_str "$COUNTER_MODE")"
  printf '  "sefuse_efuse1": %s,\n' "$(json_str "$SEFUSE_STATE")"
  printf '  "usr_mount": %s,\n' "$(json_str "$USR_MOUNT")"
  printf '  "usr_mount_source": %s,\n' "$(json_str "$USR_SOURCE")"
  printf '  "usr_upper_sha256": %s,\n' "$(json_str "$USR_UPPER")"
  printf '  "audit": %s,\n' "$(json_str "$AUDIT")"
  printf '  "firmware_manifest": {"path": %s, "rpmb_write_key": %s, "ftpm_nv": %s, "huk_source": %s}\n' \
    "$(json_str "${FW_MANIFEST:-}")" "$(json_str "$FW_RPMB_WRITE_KEY")" "$(json_str "$FW_FTPM_NV")" "$(json_str "$FW_HUK_SOURCE")"
  printf '}\n'
}

pf_emit_human() {
  local i
  printf 'yubiOS hardware trust preflight (read-only)\n'
  printf '  SoC                 %s (%s)\n' "$SOC" "$MODEL"
  printf '  OP-TEE HUK class    %s\n' "$HUK"
  printf '  ROTPK path          %s\n' "$ROTPK"
  printf '  SecureBoot          %s\n' "$SB"
  printf '  SetupMode           %s\n' "$SETUPMODE"
  printf '  TPM                 %s\n' "$TPM"
  if [[ "${#RPMB_NAMES[@]}" -eq 0 ]]; then
    printf '  RPMB                none (no RPMB character device)\n'
  else
    for i in "${!RPMB_NAMES[@]}"; do
      printf '  RPMB                %s %s\n' "${RPMB_NAMES[$i]}" "${RPMB_STATES[$i]}"
    done
  fi
  printf '  RPMB policy         %s\n' "$RPMB_POLICY"
  printf '  eMMC host           %s (%s)\n' "$EMMC_STATUS" "$(pf_emmc_host_addr "$SOC")"
  printf '  HUK status          %s\n' "$HUK_STATUS"
  printf '  Rollback counter    %s %s (mode %s)\n' "$COUNTER_BACKEND" "$COUNTER_STATE" "$COUNTER_MODE"
  if [[ "$SOC" == "rk3399" ]]; then
    printf '  SeFuse EFUSE1       %s\n' "$SEFUSE_STATE"
  fi
  printf '  /usr mount          %s (from %s)\n' "$USR_MOUNT" "$USR_SOURCE"
  printf '  /usr upper sha256   %s\n' "$USR_UPPER"
  printf '  audit=              %s\n' "$AUDIT"
  if [[ -n "${FW_MANIFEST:-}" ]]; then
    printf '  firmware manifest   %s (rpmb_write_key=%s ftpm_nv=%s huk_source=%s)\n' \
      "$FW_MANIFEST" "$FW_RPMB_WRITE_KEY" "$FW_FTPM_NV" "$FW_HUK_SOURCE"
  fi
  case "$HUK" in
    zero-stub-no-rpmb-write)
      printf '\nNOTE: OP-TEE on %s has no per-device HUK (zero stub). Its RPMB key would be\n' "$SOC"
      printf 'computable from the public eMMC CID, so RPMB key programming is refused on this\n'
      printf 'board. Secure Boot policy here is the threat-modelled ESP-file model (Path B).\n'
      ;;
    otp-huk)
      if [[ "$SOC" == "rk3588" ]]; then
        printf '\nNOTE: OP-TEE reads the rk3588 HUK from OTP words 0x104..0x107. Since optee_os\n'
        printf '632e997f it never fuses a blank HUK outside the attended huk_otp_ceremony build\n'
        printf '(otp_huk_autofuse=no; ADR-038). RPMB key programming is only done by the\n'
        printf 'attended, CID-pinned ceremony build (see yubiOS-enroll-rpmb).\n'
      else
        printf '\nNOTE: OP-TEE fuses a random HUK into blank OTP on the first boot of %s builds\n' "$SOC"
        printf 'that use secure storage (otp_huk_autofuse=yes). RPMB key programming is only\n'
        printf 'done by the attended, CID-pinned ceremony build (see yubiOS-enroll-rpmb).\n'
      fi
      ;;
  esac
  if [[ "$EMMC_STATUS" == "unreachable-or-unseated" ]]; then
    printf '\nNOTE: the eMMC host %s is enabled but no card answered. A fitted module with\n' "$(pf_emmc_host_addr "$SOC")"
    printf 'a loose board-to-board connection looks exactly like this; reseat it before\n'
    printf 'concluding there is no eMMC.\n'
  fi
  if [[ "$COUNTER_BACKEND" == "rk3588-otp" ]]; then
    printf '\nNOTE: the rk3588 rollback counter lives in secure OTP words 0x54..0x55 (64 unary\n'
    printf 'steps). Linux sees only OTP words 0x300..0x3ff, so the index is read by OP-TEE\n'
    printf 'and published to /run/yubiOS/rollback-counter by yubiOS-rollback-check.service\n'
    printf '(yubiOS-rollback-counter status refreshes it). This tool never programs OTP.\n'
  fi
}

# --counter-dry-run: resolve the current index (raw words, an explicit
# --counter-from, or the firmware-published index), then plan the step.
pf_counter_dry_run() {
  local to="$1" from="$2" raw="$3" soc
  soc="$(pf_detect_soc)"
  printf 'yubiOS rollback counter dry run (programs nothing)\n'
  printf '  SoC                 %s\n' "$soc"
  if [[ "$soc" != "rk3588" && -z "$raw" && -z "$from" ]]; then
    printf 'REFUSED: the OTP unary counter is the rk3588 backend; this board uses %s\n' "$(pf_counter_backend "$soc")"
    return 3
  fi
  if [[ -n "$raw" ]]; then
    from="$(pf_otp_decode "$raw")"
    if [[ "$from" == "corrupt" ]]; then
      printf 'REFUSED: raw words %s are not a valid unary counter\n' "$raw"
      return 3
    fi
    printf '  source              raw words %s\n' "$raw"
  elif [[ -n "$from" ]]; then
    printf '  source              --counter-from\n'
  else
    from="$(pf_published_rollback_index)"
    if [[ -z "$from" ]]; then
      printf 'REFUSED: the current OTP index is not published (needs-secure-reader); pass --counter-from or --counter-raw\n'
      return 4
    fi
    printf '  source              firmware-published index\n'
  fi
  printf '  current index       %s/%d\n' "$from" "$PF_OTP_ROLLBACK_CAPACITY"
  printf '  target index        %s/%d\n' "$to" "$PF_OTP_ROLLBACK_CAPACITY"
  pf_otp_plan "$from" "$to" || return $?
  printf 'DRY RUN ONLY. Fusing these bits is IRREVERSIBLE and happens only in the\n'
  printf 'attended OP-TEE rollback ceremony build (CFG_YUBIOS_RK_ROLLBACK_TARGET).\n'
  return 0
}

pf_main() {
  local mode="human" dry_to="" dry_from="" dry_raw=""
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --json) mode="json" ;;
      --boot-summary) mode="summary" ;;
      --counter-dry-run|--counter-from|--counter-raw)
        if [[ $# -lt 2 ]]; then
          printf 'rotpk-preflight: %s needs a value\n' "$1" >&2
          return 2
        fi
        case "$1" in
          --counter-dry-run) dry_to="$2"; mode="dry-run" ;;
          --counter-from) dry_from="$2" ;;
          --counter-raw) dry_raw="$2" ;;
        esac
        shift
        ;;
      -h|--help)
        sed -n '2,/^set -euo pipefail$/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'
        return 0
        ;;
      *)
        printf 'rotpk-preflight: unknown argument: %s\n' "$1" >&2
        return 2
        ;;
    esac
    shift
  done
  if [[ "$mode" == "dry-run" ]]; then
    pf_counter_dry_run "$dry_to" "$dry_from" "$dry_raw"
    return $?
  fi
  pf_collect
  case "$mode" in
    json) pf_emit_json ;;
    summary)
      local line kmsg
      line="$(pf_summary_line)"
      printf '%s\n' "$line"
      kmsg="${YUBIOS_PREFLIGHT_KMSG:-/dev/kmsg}"
      if [[ -w "$kmsg" ]]; then
        printf '<5>%s\n' "$line" >> "$kmsg" 2>/dev/null || true
      fi
      ;;
    *) pf_emit_human ;;
  esac
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  pf_main "$@"
fi
