#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS anti-rollback counter helper (OMN-46, ADR-038). READ-ONLY.
#
# Backends:
#   rk3588-otp   secure OTP words 0x54..0x55 (Rockchip OTP_UBOOT_ROLLBACK
#                layout), unary, 64 steps. Fusing a bit is irreversible.
#                Linux cannot read these words; OP-TEE publishes the index.
#   rk3399-rpmb  eMMC RPMB write counter. Blocked: the rk3399 OP-TEE HUK is
#                a zero stub, so an RPMB key would be public.
#   rk356x-rpmb  eMMC RPMB write counter behind the OTP HUK.
#
# This helper never fuses OTP, never writes RPMB and never opens a TEE
# session. Counter increments exist only in the attended OP-TEE ceremony
# build (CFG_YUBIOS_RK_ROLLBACK_TARGET, ADR-038), dispatched by the owner.
#
# Usage:
#   rollback-counter.sh status [--json]
#   rollback-counter.sh plan <N> [--from <M> | --raw <W0,W1>]
#   rollback-counter.sh ceremony <N>
#
# Exit codes:
#   0  report or plan printed (nothing was written)
#   2  usage error
#   3  refused (non-monotonic step, over capacity, wrong backend, or any
#      request to write)
#   4  the current index is not published and was not given
#
# Test hooks: YUBIOS_PREFLIGHT_SYSROOT, YUBIOS_PREFLIGHT_MMC,
# YUBIOS_PREFLIGHT_FW_MANIFEST (shared with rotpk-preflight.sh).

set -euo pipefail

SELF="$(readlink -f "${BASH_SOURCE[0]}")"
LIB="$(dirname "$SELF")/rotpk-preflight.sh"
if [[ ! -r "$LIB" ]]; then
  printf 'rollback-counter: missing %s\n' "$LIB" >&2
  exit 1
fi
# shellcheck source=usr/lib/yubiOS/rotpk-preflight.sh
source "$LIB"

usage() {
  sed -n '2,/^set -euo pipefail$/p' "$SELF" | sed '$d' | sed 's/^# \{0,1\}//'
}

rc_status() {
  local json="${1:-}"
  pf_collect
  if [[ "$json" == "--json" ]]; then
    printf '{"schema": 1, "tool": "yubiOS-rollback-counter", "read_only": true, "soc": %s, "counter_backend": %s, "counter_state": %s, "counter_capacity": %s, "huk_status": %s, "emmc_status": %s, "counter_writes_allowed": false}\n' \
      "$(json_str "$SOC")" "$(json_str "$COUNTER_BACKEND")" "$(json_str "$COUNTER_STATE")" \
      "$([[ "$COUNTER_BACKEND" == "rk3588-otp" ]] && printf '%d' "$PF_OTP_ROLLBACK_CAPACITY" || printf null)" \
      "$(json_str "$HUK_STATUS")" "$(json_str "$EMMC_STATUS")"
    return 0
  fi
  printf 'yubiOS rollback counter (read-only)\n'
  printf '  SoC                 %s\n' "$SOC"
  printf '  backend             %s\n' "$COUNTER_BACKEND"
  printf '  state               %s\n' "$COUNTER_STATE"
  if [[ "$COUNTER_BACKEND" == "rk3588-otp" ]]; then
    printf '  location            OTP_S words 0x%02x..0x%02x, unary, %d steps\n' \
      "$PF_OTP_ROLLBACK_WORD0" "$((PF_OTP_ROLLBACK_WORD0 + PF_OTP_ROLLBACK_WORDS - 1))" "$PF_OTP_ROLLBACK_CAPACITY"
  fi
  printf '  HUK status          %s\n' "$HUK_STATUS"
  printf '  eMMC host           %s\n' "$EMMC_STATUS"
}

rc_ceremony() {
  local to="$1" soc
  soc="$(pf_detect_soc)"
  if [[ "$soc" != "rk3588" ]]; then
    printf 'REFUSED: the OTP rollback ceremony is rk3588 only (this board: %s)\n' "$soc" >&2
    return 3
  fi
  if ! [[ "$to" =~ ^[0-9]+$ ]] || (( to < 1 || to > PF_OTP_ROLLBACK_CAPACITY )); then
    printf 'REFUSED: ceremony target must be 1..%d\n' "$PF_OTP_ROLLBACK_CAPACITY" >&2
    return 3
  fi
  cat <<TXT
The rk3588 OTP rollback ceremony (IRREVERSIBLE per chip; this helper wrote nothing):
  1. Read the current index from the OP-TEE boot log line
       YUBIOS_ROLLBACK otp_index=<M>/64 words=<W0>,<W1>
     and plan the step:  rollback-counter.sh plan ${to} --raw <W0>,<W1>
  2. Build the ceremony firmware with CFG_YUBIOS_RK_ROLLBACK_TARGET=${to}
     (ci_firmware-rk.yml input rollback_otp_target, proposed in ADR-038;
     publish and Docker push stay off for that artifact).
  3. Flash it attended, boot once, and check the log reports otp_index=${to}/64.
  4. Flash the normal firmware back. It reads the index and never fuses.
TXT
}

subcmd="${1:-}"
[[ $# -gt 0 ]] && shift
case "$subcmd" in
  status)
    case "${1:-}" in
      ''|--json) rc_status "${1:-}" ;;
      *) usage >&2; exit 2 ;;
    esac
    ;;
  plan)
    [[ $# -ge 1 ]] || { usage >&2; exit 2; }
    to="$1"; shift
    from=""; raw=""
    while [[ $# -gt 0 ]]; do
      case "$1" in
        --from) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; from="$2"; shift ;;
        --raw) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; raw="$2"; shift ;;
        *) usage >&2; exit 2 ;;
      esac
      shift
    done
    rc=0
    pf_counter_dry_run "$to" "$from" "$raw" || rc=$?
    exit "$rc"
    ;;
  ceremony)
    [[ $# -eq 1 ]] || { usage >&2; exit 2; }
    rc=0
    rc_ceremony "$1" || rc=$?
    exit "$rc"
    ;;
  write|burn|fuse|commit|increment|--commit|--write)
    printf 'REFUSED: rollback-counter never fuses OTP or writes RPMB. Increments happen only in the attended OP-TEE ceremony build (ADR-038).\n' >&2
    exit 3
    ;;
  -h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
