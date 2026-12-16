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
#
# Test hooks (all optional):
#   YUBIOS_PREFLIGHT_SYSROOT      prefix for /proc, /sys, /dev, /run, /boot (default /)
#   YUBIOS_PREFLIGHT_MMC          mmc-utils binary (default: `command -v mmc`)
#   YUBIOS_PREFLIGHT_KMSG         kmsg sink for --boot-summary (default /dev/kmsg)
#   YUBIOS_PREFLIGHT_FW_MANIFEST  firmware BUILD-MANIFEST.txt to read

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
#   rk3399          weak zero stub: no per-device secret, never program RPMB
#   rk3588/rk3566/8 OTP HUK (auto-provisioned by OP-TEE on first boot)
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
#   no-emmc           no /dev/mmcblk*rpmb on this board
#   refused-zero-huk  zero-stub HUK SoC: key programming is refused forever, so
#                     key-not-programmed is the intended state (ADR-019)
#   ceremony-pending  OTP-HUK SoC, key not programmed yet: only the attended
#                     CID-pinned ceremony (yubiOS-enroll-rpmb) may program it
#   provisioned       OTP-HUK SoC, every RPMB key programmed (counter readable)
#   unknown           anything else (unreadable state, mixed state, unknown SoC)
pf_rpmb_policy() {
  local huk="$1" devs="$2" counter="$3" state all_prog=1 all_unprog=1
  local -a states=()
  if [[ "$devs" == "none" ]]; then
    printf 'no-emmc\n'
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
    RPMB_COUNTER="no-emmc"
  else
    RPMB_DEVS="$(IFS=,; printf '%s' "${RPMB_NAMES[*]}")"
    RPMB_COUNTER="$(IFS=,; printf '%s' "${RPMB_STATES[*]}")"
  fi
  RPMB_POLICY="$(pf_rpmb_policy "$HUK" "$RPMB_DEVS" "$RPMB_COUNTER")"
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
  printf '[yubiOS] BETA_HW_PREFLIGHT soc=%s huk=%s sb=%s setupmode=%s tpm=%s rpmb_devs=%s rpmb_counter=%s rpmb_policy=%s usr_mount=%s usr_upper=%s audit=%s\n' \
    "$SOC" "$HUK" "$SB" "$SETUPMODE" "$TPM" "$RPMB_DEVS" "$RPMB_COUNTER" "$RPMB_POLICY" "$USR_MOUNT" "$upper_short" "$AUDIT"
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
    printf '  RPMB                none (no eMMC RPMB device)\n'
  else
    for i in "${!RPMB_NAMES[@]}"; do
      printf '  RPMB                %s %s\n' "${RPMB_NAMES[$i]}" "${RPMB_STATES[$i]}"
    done
  fi
  printf '  RPMB policy         %s\n' "$RPMB_POLICY"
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
      printf '\nNOTE: OP-TEE fuses a random HUK into OTP on the first boot of %s builds\n' "$SOC"
      printf 'that use secure storage. RPMB key programming is only done by the attended,\n'
      printf 'CID-pinned ceremony build (see yubiOS-enroll-rpmb).\n'
      ;;
  esac
}

pf_main() {
  local mode="human"
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --json) mode="json" ;;
      --boot-summary) mode="summary" ;;
      -h|--help)
        sed -n '2,35p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
        return 0
        ;;
      *)
        printf 'rotpk-preflight: unknown argument: %s\n' "$1" >&2
        return 2
        ;;
    esac
    shift
  done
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
