#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS anti-rollback counter helper (OMN-46, OMN-212, ADR-037, ADR-038).
#
# Backends:
#   rk3588-otp   secure OTP words 0x54..0x55 (Rockchip OTP_UBOOT_ROLLBACK
#                layout), unary, 64 steps. Fusing a bit is irreversible.
#                Linux cannot read these words; the OP-TEE rollback PTA does.
#   rk3399-rpmb  eMMC RPMB record behind the SeFuse (EFUSE1) HUK. Blocked
#                while the HUK is unprovisioned or a zero stub, because an
#                RPMB key derived from it would be public.
#   rk356x-rpmb  eMMC RPMB write counter behind the OTP HUK.
#
# All TEE access goes through tee-rollback-pta.py (next to this file); this
# script holds no TEE device code. Read-only by default. The only verbs that
# change hardware state are the attended ceremonies below, and each needs an
# interactive terminal, a fuse-arm firmware build and a typed challenge.
#
# Usage:
#   rollback-counter.sh status [--json]
#   rollback-counter.sh plan <N> [--from <M> | --raw <W0,W1>]
#   rollback-counter.sh ceremony <N>
#   rollback-counter.sh check [--image-svn <N>] [--sim]
#   rollback-counter.sh test-sim [--to <N>]
#   rollback-counter.sh advance --confirm-otp-fuse --to <N> [--allow-jump]
#   rollback-counter.sh advance --confirm-rpmb-counter --to <N>
#
#   status    live counter (PTA GET_STATE when present) plus the preflight
#             view; as root also refreshes /run/yubiOS/rollback-counter and,
#             on rk3399, /run/yubiOS/huk-status and sefuse-probe.json
#   check     image SVN (default YUBIOS_SVN from /usr/lib/os-release, else 0)
#             against the hardware floor; logs YUBIOS_ROLLBACK_CHECK_OK,
#             YUBIOS_ROLLBACK_REFUSED or YUBIOS_ROLLBACK_CHECK_SKIP
#   test-sim  zero-burn walk through the PTA simulation state machine
#             (SIM_ADVANCE, compare-and-swap replay, decrease, capacity,
#             CHECK_SVN, SIM_RESET); the hardware counter never moves
#   advance   attended ceremony: rk3588 OTP fuse (fuse-arm firmware build
#             only) or rk3399 RPMB record (refused while the HUK or the RPMB
#             key is unprovisioned)
#
# Exit codes:
#   0  report, plan or check passed (check also exits 0 when there is no PTA)
#   1  PTA or helper error
#   2  usage error
#   3  refused (downgrade, non-monotonic step, over capacity, wrong backend,
#      a bare write verb, or a ceremony gate that is not met)
#   4  the current index is not published and was not given
#
# Test hooks: YUBIOS_PREFLIGHT_SYSROOT, YUBIOS_PREFLIGHT_MMC,
# YUBIOS_PREFLIGHT_FW_MANIFEST (shared with rotpk-preflight.sh),
# YUBIOS_TEE_MOCK_STATE and YUBIOS_TEE_DEV (tee-rollback-pta.py),
# YUBIOS_TEE_PTA_HELPER, YUBIOS_RUN_DIR, YUBIOS_OS_RELEASE.

set -euo pipefail

SELF="$(readlink -f "${BASH_SOURCE[0]}")"
LIB="$(dirname "$SELF")/rotpk-preflight.sh"
if [[ ! -r "$LIB" ]]; then
  printf 'rollback-counter: missing %s\n' "$LIB" >&2
  exit 1
fi
# shellcheck source=usr/lib/yubiOS/rotpk-preflight.sh
source "$LIB"

PTA_HELPER="${YUBIOS_TEE_PTA_HELPER:-$(dirname "$SELF")/tee-rollback-pta.py}"

usage() {
  sed -n '2,/^set -euo pipefail$/p' "$SELF" | sed '$d' | sed 's/^# \{0,1\}//'
}

# ── PTA helper plumbing ─────────────────────────────────────────────────────

# Runs the PTA helper; stdout to stdout, stderr to stderr, returns its exit.
rc_pta() {
  if [[ ! -r "$PTA_HELPER" ]]; then
    printf 'rollback-counter: PTA helper %s missing\n' "$PTA_HELPER" >&2
    return 5
  fi
  python3 "$PTA_HELPER" "$@"
}

# Live PTA state into PTA_* globals. Returns the helper exit code
# (0 ok, 5 no PTA, other = error).
PTA_AVAILABLE=false
PTA_HW=""
PTA_CAP=""
PTA_SIM=""
PTA_MODE=""
PTA_BACKEND=""
PTA_WORDS=""
rc_read_state() {
  local out rc=0 re
  out="$(rc_pta state 2>/dev/null)" || rc=$?
  PTA_AVAILABLE=false
  [[ "$rc" -eq 0 ]] || return "$rc"
  re='^hw=([0-9]+) capacity=([0-9]+) sim=([0-9]+) mode=([a-z-]+) backend=([a-z0-9-]+) flags=0x[0-9a-f]+ words=(0x[0-9a-f]{8},0x[0-9a-f]{8})$'
  if ! [[ "$out" =~ $re ]]; then
    printf 'rollback-counter: unparsable PTA state: %s\n' "$out" >&2
    return 1
  fi
  PTA_HW="${BASH_REMATCH[1]}"
  PTA_CAP="${BASH_REMATCH[2]}"
  PTA_SIM="${BASH_REMATCH[3]}"
  PTA_MODE="${BASH_REMATCH[4]}"
  PTA_BACKEND="${BASH_REMATCH[5]}"
  PTA_WORDS="${BASH_REMATCH[6]}"
  PTA_AVAILABLE=true
  return 0
}

# Live SeFuse STATUS into SEFUSE_* globals (rk3399 only).
SEFUSE_EFUSE1=""
SEFUSE_HUK_STATUS=""
rc_read_sefuse() {
  local out rc=0 re
  out="$(rc_pta sefuse-status 2>/dev/null)" || rc=$?
  SEFUSE_EFUSE1=""
  SEFUSE_HUK_STATUS=""
  [[ "$rc" -eq 0 ]] || return "$rc"
  re='^huk_state=[0-9]+ efuse1=([a-z0-9-]+) huk_status=(provisioned-secure|unprovisioned|zero-stub) '
  [[ "$out" =~ $re ]] || return 1
  SEFUSE_EFUSE1="${BASH_REMATCH[1]}"
  SEFUSE_HUK_STATUS="${BASH_REMATCH[2]}"
  return 0
}

rc_run_dir() {
  if [[ -n "${YUBIOS_RUN_DIR:-}" ]]; then
    printf '%s\n' "$YUBIOS_RUN_DIR"
  else
    pf_path /run/yubiOS
  fi
}

# Only root (or a test run dir) refreshes the /run markers.
rc_may_publish() {
  [[ -n "${YUBIOS_RUN_DIR:-}" || "$(id -u)" -eq 0 ]]
}

# Publishes /run/yubiOS/rollback-counter (and, on rk3399, huk-status plus
# sefuse-probe.json) from the live PTA. Never fails the caller.
rc_publish() {
  local soc="$1" dir tmp
  rc_may_publish || return 0
  dir="$(rc_run_dir)"
  mkdir -p "$dir" 2>/dev/null || return 0
  if [[ "$PTA_AVAILABLE" == true ]]; then
    tmp="$dir/.rollback-counter.$$"
    if printf 'index=%s capacity=%s sim=%s mode=%s backend=%s\n' \
      "$PTA_HW" "$PTA_CAP" "$PTA_SIM" "$PTA_MODE" "$PTA_BACKEND" > "$tmp" 2>/dev/null; then
      mv -f "$tmp" "$dir/rollback-counter" 2>/dev/null || rm -f "$tmp"
    fi
  fi
  if [[ "$soc" == "rk3399" && -n "$SEFUSE_HUK_STATUS" ]]; then
    printf '%s\n' "$SEFUSE_HUK_STATUS" > "$dir/huk-status" 2>/dev/null || true
    tmp="$dir/.sefuse-probe.json.$$"
    if rc_pta sefuse-probe --json > "$tmp" 2>/dev/null; then
      mv -f "$tmp" "$dir/sefuse-probe.json" 2>/dev/null || rm -f "$tmp"
    else
      rm -f "$tmp"
    fi
  fi
  return 0
}

# Queries the PTA (and SeFuse on rk3399) and publishes the markers.
rc_refresh() {
  local soc="$1"
  rc_read_state || true
  if [[ "$soc" == "rk3399" ]]; then
    rc_read_sefuse || true
  fi
  rc_publish "$soc"
}

# YUBIOS_SVN from the booted image's os-release (0 when absent).
rc_image_svn() {
  local f v
  f="${YUBIOS_OS_RELEASE:-$(pf_path /usr/lib/os-release)}"
  v=""
  if [[ -r "$f" ]]; then
    v="$(sed -n "s/^YUBIOS_SVN=[\"']\{0,1\}\([0-9]\{1,9\}\)[\"']\{0,1\}\$/\1/p" "$f" | tail -n 1)"
  fi
  printf '%s\n' "${v:-0}"
}

# ── status ──────────────────────────────────────────────────────────────────

rc_status() {
  local json="${1:-}" soc writes=false svn sim_svn mode sefuse
  soc="$(pf_detect_soc)"
  rc_refresh "$soc"
  pf_collect
  [[ "$PTA_MODE" == "hardware-armed" ]] && writes=true
  if [[ "$PTA_AVAILABLE" == true ]]; then
    svn="$PTA_HW"
    sim_svn="$PTA_SIM"
    mode="$(json_str "$PTA_MODE")"
  else
    svn=null
    sim_svn=null
    mode=null
  fi
  if [[ -n "$SEFUSE_EFUSE1" ]]; then
    sefuse="$(json_str "$SEFUSE_EFUSE1")"
  else
    sefuse=null
  fi
  if [[ "$json" == "--json" ]]; then
    printf '{"schema": 1, "tool": "yubiOS-rollback-counter", "read_only": true, "soc": %s, "counter_backend": %s, "counter_state": %s, "counter_capacity": %s, "huk_status": %s, "emmc_status": %s, "counter_writes_allowed": %s, "pta_available": %s, "svn": %s, "sim_svn": %s, "mode": %s, "sefuse_huk_state": %s}\n' \
      "$(json_str "$SOC")" "$(json_str "$COUNTER_BACKEND")" "$(json_str "$COUNTER_STATE")" \
      "$([[ "$COUNTER_BACKEND" == "rk3588-otp" ]] && printf '%d' "$PF_OTP_ROLLBACK_CAPACITY" || printf null)" \
      "$(json_str "$HUK_STATUS")" "$(json_str "$EMMC_STATUS")" "$writes" \
      "$PTA_AVAILABLE" "$svn" "$sim_svn" "$mode" "$sefuse"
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
  if [[ "$PTA_AVAILABLE" == true ]]; then
    printf '  PTA                 svn=%s sim_svn=%s capacity=%s mode=%s backend=%s words=%s\n' \
      "$PTA_HW" "$PTA_SIM" "$PTA_CAP" "$PTA_MODE" "$PTA_BACKEND" "$PTA_WORDS"
  else
    printf '  PTA                 not available (no TEE device or no yubios.rollback.pta)\n'
  fi
  printf '  HUK status          %s\n' "$HUK_STATUS"
  if [[ -n "$SEFUSE_EFUSE1" ]]; then
    printf '  SeFuse EFUSE1       %s\n' "$SEFUSE_EFUSE1"
  fi
  printf '  eMMC host           %s\n' "$EMMC_STATUS"
}

# ── ceremony (build-time path) ──────────────────────────────────────────────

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
  1. Read the current index:  yubiOS-rollback-counter status
     (or the OP-TEE boot log line YUBIOS_ROLLBACK otp_index=<M>/64 words=<W0>,<W1>)
     and plan the step:  rollback-counter.sh plan ${to} --raw <W0>,<W1>
  2. Build the ceremony firmware with CFG_YUBIOS_RK_ROLLBACK_TARGET=${to}
     (ci_firmware-rk.yml input rollback_otp_target; publish and Docker push
     stay off for that artifact), or a fuse-arm build (ci_firmware-rk.yml
     fuse-arm input) and run: advance --confirm-otp-fuse --to ${to}
  3. Flash it attended, boot once, and check the log reports otp_index=${to}/64.
  4. Flash the normal firmware back. It reads the index and never fuses.
TXT
}

# ── check ───────────────────────────────────────────────────────────────────

rc_check() {
  local image_svn="" use_sim=0 soc out rc=0 floor
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --image-svn)
        [[ $# -ge 2 ]] || { usage >&2; return 2; }
        image_svn="$2"
        shift
        ;;
      --sim) use_sim=1 ;;
      *) usage >&2; return 2 ;;
    esac
    shift
  done
  [[ -n "$image_svn" ]] || image_svn="$(rc_image_svn)"
  if ! [[ "$image_svn" =~ ^[0-9]{1,9}$ ]]; then
    printf 'rollback-counter: --image-svn must be a non-negative integer\n' >&2
    return 2
  fi
  image_svn="$((10#$image_svn))"
  soc="$(pf_detect_soc)"
  rc=0
  rc_read_state || rc=$?
  if [[ "$soc" == "rk3399" ]]; then
    rc_read_sefuse || true
  fi
  case "$rc" in
    0) ;;
    5)
      printf '[yubiOS] YUBIOS_ROLLBACK_CHECK_SKIP reason=no-pta image_svn=%s\n' "$image_svn"
      return 0
      ;;
    *)
      printf '[yubiOS] YUBIOS_ROLLBACK_CHECK_ERR reason=state-unreadable rc=%s image_svn=%s\n' "$rc" "$image_svn"
      return 1
      ;;
  esac
  rc_publish "$soc"
  case "$PTA_MODE" in
    blocked-huk)
      printf '[yubiOS] YUBIOS_ROLLBACK_CHECK_SKIP reason=huk-unprovisioned backend=%s image_svn=%s\n' "$PTA_BACKEND" "$image_svn"
      return 0
      ;;
    rpmb-no-key)
      printf '[yubiOS] YUBIOS_ROLLBACK_CHECK_SKIP reason=rpmb-key-unprogrammed backend=%s image_svn=%s\n' "$PTA_BACKEND" "$image_svn"
      return 0
      ;;
  esac
  rc=0
  if [[ "$use_sim" -eq 1 ]]; then
    out="$(rc_pta check-svn "$image_svn" --sim)" || rc=$?
  else
    out="$(rc_pta check-svn "$image_svn")" || rc=$?
  fi
  floor="$PTA_HW"
  [[ "$out" =~ floor=([0-9]+) ]] && floor="${BASH_REMATCH[1]}"
  case "$rc" in
    0)
      printf '[yubiOS] YUBIOS_ROLLBACK_CHECK_OK svn=%s image_svn=%s backend=%s\n' "$floor" "$image_svn" "$PTA_BACKEND"
      return 0
      ;;
    3)
      printf '[yubiOS] YUBIOS_ROLLBACK_REFUSED svn=%s image_svn=%s backend=%s\n' "$floor" "$image_svn" "$PTA_BACKEND"
      return 3
      ;;
    5)
      printf '[yubiOS] YUBIOS_ROLLBACK_CHECK_SKIP reason=no-pta image_svn=%s\n' "$image_svn"
      return 0
      ;;
    7)
      printf '[yubiOS] YUBIOS_ROLLBACK_CHECK_SKIP reason=unprovisioned backend=%s image_svn=%s\n' "$PTA_BACKEND" "$image_svn"
      return 0
      ;;
    *)
      printf '[yubiOS] YUBIOS_ROLLBACK_CHECK_ERR reason=check-svn rc=%s image_svn=%s backend=%s\n' "$rc" "$image_svn" "$PTA_BACKEND"
      return 1
      ;;
  esac
}

# ── test-sim (zero burn) ────────────────────────────────────────────────────

rc_sim_expect() { # step expected-exit helper-args...
  local step="$1" want="$2" rc=0
  shift 2
  rc_pta "$@" >/dev/null 2>&1 || rc=$?
  if [[ "$rc" -ne "$want" ]]; then
    printf '[yubiOS] YUBIOS_ROLLBACK_SIM_FAIL step=%s want_exit=%s got_exit=%s\n' "$step" "$want" "$rc"
    rc_pta sim-reset >/dev/null 2>&1 || true
    return 1
  fi
  printf '  %-26s exit %s (expected)\n' "$step" "$rc"
}

rc_test_sim() {
  local to="" rc=0 hw0 words0 target cap backend
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --to)
        [[ $# -ge 2 ]] || { usage >&2; return 2; }
        to="$2"
        shift
        ;;
      *) usage >&2; return 2 ;;
    esac
    shift
  done
  if [[ -n "$to" ]] && ! [[ "$to" =~ ^[0-9]{1,3}$ ]]; then
    printf 'rollback-counter: --to must be an integer\n' >&2
    return 2
  fi
  rc_read_state || rc=$?
  if [[ "$rc" -eq 5 ]]; then
    printf 'REFUSED: no TEE device or no yubios.rollback.pta on this firmware; nothing to simulate\n' >&2
    return 3
  elif [[ "$rc" -ne 0 ]]; then
    printf 'rollback-counter: PTA state unreadable (exit %s)\n' "$rc" >&2
    return 1
  fi
  if [[ "$PTA_MODE" == "legacy-readonly" ]]; then
    printf 'REFUSED: this firmware predates the PTA simulation commands (mode=legacy-readonly)\n' >&2
    return 3
  fi
  hw0="$PTA_HW"
  words0="$PTA_WORDS"
  cap="$PTA_CAP"
  backend="$PTA_BACKEND"
  target="${to:-$((hw0 + 1))}"
  target="$((10#$target))"
  if (( target <= hw0 || target > cap )); then
    printf 'REFUSED: simulation target %s must be above the hardware index %s and at most %s\n' "$target" "$hw0" "$cap" >&2
    return 3
  fi
  printf 'yubiOS rollback PTA simulation (zero burn) backend=%s hw=%s target=%s\n' "$backend" "$hw0" "$target"
  rc_sim_expect sim-reset 0 sim-reset || return 1
  rc_sim_expect sim-advance 0 sim-advance "$target" "$hw0" || return 1
  rc_sim_expect replay-cas 4 sim-advance "$target" "$hw0" || return 1
  rc_sim_expect decrease 3 sim-advance "$hw0" "$target" || return 1
  rc_sim_expect over-capacity 1 sim-advance "$((cap + 1))" "$target" || return 1
  rc_sim_expect check-svn-below-floor 3 check-svn "$hw0" --sim || return 1
  rc_sim_expect check-svn-at-floor 0 check-svn "$target" --sim || return 1
  rc_sim_expect sim-reset-final 0 sim-reset || return 1
  rc_read_state || { printf '[yubiOS] YUBIOS_ROLLBACK_SIM_FAIL step=reread\n'; return 1; }
  if [[ "$PTA_HW" != "$hw0" || "$PTA_WORDS" != "$words0" || "$PTA_SIM" != "$hw0" ]]; then
    printf '[yubiOS] YUBIOS_ROLLBACK_SIM_FAIL step=hw-unchanged hw=%s->%s words=%s->%s sim=%s\n' \
      "$hw0" "$PTA_HW" "$words0" "$PTA_WORDS" "$PTA_SIM"
    return 1
  fi
  printf '[yubiOS] YUBIOS_ROLLBACK_SIM_OK backend=%s hw=%s tested_to=%s\n' "$backend" "$hw0" "$target"
}

# ── advance (attended ceremonies) ───────────────────────────────────────────

rc_attended_gate() {
  if [[ -n "${CI:-}" || -n "${GITHUB_ACTIONS:-}" || -n "${INVOCATION_ID:-}" ]]; then
    printf 'REFUSED: the counter ceremony is attended only (CI, GITHUB_ACTIONS or a systemd INVOCATION_ID is set)\n' >&2
    return 3
  fi
  if ! [[ -t 0 && -t 1 ]]; then
    printf 'REFUSED: the counter ceremony needs an interactive terminal on stdin and stdout\n' >&2
    return 3
  fi
}

rc_chip_id() {
  local nv
  nv="$(pf_path /sys/bus/nvmem/devices/rockchip-otp0/nvmem)"
  if [[ -r "$nv" ]]; then
    od -An -tx1 -N16 "$nv" 2>/dev/null | tr -d ' \n' || true
  fi
}

rc_advance_otp() {
  local to="$1" allow_jump="$2" soc plan out rc=0 challenge ttl reply want chip
  soc="$(pf_detect_soc)"
  if [[ "$soc" != "rk3588" ]]; then
    printf 'REFUSED: the OTP counter ceremony is rk3588 only (this board: %s)\n' "$soc" >&2
    return 3
  fi
  rc_attended_gate || return $?
  rc_read_state || rc=$?
  if [[ "$rc" -ne 0 ]]; then
    printf 'REFUSED: the rollback PTA is not readable (exit %s); nothing was fused\n' "$rc" >&2
    return 3
  fi
  if [[ "$PTA_MODE" != "hardware-armed" ]]; then
    printf 'REFUSED: firmware mode is %s; OTP fusing needs a fuse-arm firmware build (ci_firmware-rk.yml fuse-arm input). Nothing was fused.\n' "$PTA_MODE" >&2
    return 3
  fi
  if (( to <= PTA_HW || to > PTA_CAP )); then
    printf 'REFUSED: target %s must be above the fused index %s and at most %s\n' "$to" "$PTA_HW" "$PTA_CAP" >&2
    return 3
  fi
  if [[ "$allow_jump" -eq 0 ]] && (( to != PTA_HW + 1 )); then
    printf 'REFUSED: target %s skips steps above %s; pass --allow-jump to fuse more than one step\n' "$to" "$PTA_HW" >&2
    return 3
  fi
  rc=0
  plan="$(pf_otp_plan "$PTA_HW" "$to")" || rc=$?
  if [[ "$rc" -ne 0 ]]; then
    printf '%s\n' "$plan" >&2
    return 3
  fi
  chip="$(rc_chip_id)"
  printf 'yubiOS rk3588 OTP rollback ceremony (IRREVERSIBLE per chip)\n'
  printf '  chip-id (rockchip-otp0 nvmem bytes 0..15)  %s\n' "${chip:-unavailable}"
  printf '  fused index                                %s/%s (words %s)\n' "$PTA_HW" "$PTA_CAP" "$PTA_WORDS"
  printf '  target index                               %s/%s\n' "$to" "$PTA_CAP"
  printf '%s\n' "$plan" | sed 's/^/  /'
  rc=0
  out="$(rc_pta fuse-arm "$to" "$PTA_HW")" || rc=$?
  if [[ "$rc" -ne 0 ]] || ! [[ "$out" =~ challenge=(0x[0-9a-f]{8})\ ttl=([0-9]+) ]]; then
    printf 'REFUSED: FUSE_ARM failed (exit %s); nothing was fused\n' "$rc" >&2
    return 3
  fi
  challenge="${BASH_REMATCH[1]}"
  ttl="${BASH_REMATCH[2]}"
  want="${challenge} BURN OTP STEP ${to}"
  printf '\nArmed for %s seconds. To fuse, type exactly:\n  %s\n> ' "$ttl" "$want"
  reply=""
  IFS= read -r reply || true
  reply="${reply%$'\r'}"
  if [[ "$reply" != "$want" ]]; then
    printf '\nREFUSED: the typed confirmation did not match; nothing was fused\n' >&2
    rc_pta sim-reset >/dev/null 2>&1 || true
    return 3
  fi
  rc=0
  out="$(rc_pta fuse-commit "$to" "$PTA_HW" "$challenge")" || rc=$?
  if [[ "$rc" -ne 0 ]]; then
    printf '[yubiOS] YUBIOS_ROLLBACK_FUSE_FAIL target=%s exit=%s\n' "$to" "$rc" >&2
    [[ "$rc" -eq 3 ]] && return 3
    return 1
  fi
  rc_read_state || true
  if [[ "$PTA_HW" != "$to" ]]; then
    printf '[yubiOS] YUBIOS_ROLLBACK_FUSE_FAIL target=%s reread=%s\n' "$to" "$PTA_HW" >&2
    return 1
  fi
  rc_publish "$soc"
  printf '[yubiOS] YUBIOS_ROLLBACK_FUSED hw=%s\n' "$PTA_HW"
}

rc_advance_rpmb() {
  local to="$1" soc rc=0 reply want out
  soc="$(pf_detect_soc)"
  if [[ "$soc" != "rk3399" ]]; then
    printf 'REFUSED: the RPMB counter ceremony is rk3399 only (this board: %s)\n' "$soc" >&2
    return 3
  fi
  rc_read_sefuse || true
  rc_read_state || rc=$?
  if [[ "$rc" -ne 0 ]]; then
    printf 'REFUSED: the rollback PTA is not readable (exit %s); live HUK state %s. Nothing was written.\n' \
      "$rc" "${SEFUSE_EFUSE1:-unknown}" >&2
    return 3
  fi
  case "$PTA_MODE" in
    blocked-huk)
      printf 'REFUSED: RPMB counter blocked: SeFuse EFUSE1 HUK is %s (huk_status=%s). An RPMB key derived from it would be public. Nothing was written.\n' \
        "${SEFUSE_EFUSE1:-unknown}" "${SEFUSE_HUK_STATUS:-unknown}" >&2
      return 3
      ;;
    rpmb-no-key)
      printf 'REFUSED: RPMB counter blocked: the eMMC RPMB key is not programmed (live HUK state %s). Nothing was written.\n' \
        "${SEFUSE_EFUSE1:-unknown}" >&2
      return 3
      ;;
  esac
  if [[ "$PTA_BACKEND" != "rk3399-rpmb" ]]; then
    printf 'REFUSED: PTA backend is %s, not rk3399-rpmb\n' "$PTA_BACKEND" >&2
    return 3
  fi
  rc_attended_gate || return $?
  if (( to <= PTA_HW || to > PTA_CAP )); then
    printf 'REFUSED: target %s must be above %s and at most %s\n' "$to" "$PTA_HW" "$PTA_CAP" >&2
    return 3
  fi
  want="ADVANCE RPMB STEP ${to}"
  printf 'yubiOS rk3399 RPMB rollback record %s -> %s. Type exactly:\n  %s\n> ' "$PTA_HW" "$to" "$want"
  reply=""
  IFS= read -r reply || true
  reply="${reply%$'\r'}"
  if [[ "$reply" != "$want" ]]; then
    printf '\nREFUSED: the typed confirmation did not match; nothing was written\n' >&2
    return 3
  fi
  rc=0
  out="$(rc_pta rpmb-advance "$to" "$PTA_HW")" || rc=$?
  if [[ "$rc" -ne 0 ]]; then
    printf '[yubiOS] YUBIOS_ROLLBACK_RPMB_FAIL target=%s exit=%s %s\n' "$to" "$rc" "$out" >&2
    return 1
  fi
  rc_read_state || true
  rc_publish "$soc"
  printf '[yubiOS] YUBIOS_ROLLBACK_RPMB_ADVANCED hw=%s\n' "$PTA_HW"
}

rc_advance() {
  local mode="" to="" allow_jump=0
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --confirm-otp-fuse) [[ -z "$mode" ]] || { usage >&2; return 2; }; mode=otp ;;
      --confirm-rpmb-counter) [[ -z "$mode" ]] || { usage >&2; return 2; }; mode=rpmb ;;
      --to)
        [[ $# -ge 2 ]] || { usage >&2; return 2; }
        to="$2"
        shift
        ;;
      --allow-jump) allow_jump=1 ;;
      *) usage >&2; return 2 ;;
    esac
    shift
  done
  if [[ -z "$mode" || -z "$to" ]] || ! [[ "$to" =~ ^[0-9]{1,3}$ ]]; then
    printf 'rollback-counter: advance needs --confirm-otp-fuse or --confirm-rpmb-counter and --to <N>\n' >&2
    return 2
  fi
  to="$((10#$to))"
  if [[ "$mode" == "otp" ]]; then
    rc_advance_otp "$to" "$allow_jump"
  else
    if [[ "$allow_jump" -ne 0 ]]; then
      usage >&2
      return 2
    fi
    rc_advance_rpmb "$to"
  fi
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
  check)
    rc=0
    rc_check "$@" || rc=$?
    exit "$rc"
    ;;
  test-sim)
    rc=0
    rc_test_sim "$@" || rc=$?
    exit "$rc"
    ;;
  advance)
    rc=0
    rc_advance "$@" || rc=$?
    exit "$rc"
    ;;
  write|burn|fuse|commit|increment|--commit|--write)
    printf 'REFUSED: rollback-counter never fuses OTP or writes RPMB from a bare verb. Use the attended ceremony: advance --confirm-otp-fuse --to <N> (rk3588 fuse-arm firmware) or advance --confirm-rpmb-counter --to <N> (rk3399), or the OP-TEE ceremony build (ADR-038).\n' >&2
    exit 3
    ;;
  -h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
