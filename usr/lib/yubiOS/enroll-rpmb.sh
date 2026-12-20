#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS attended eMMC RPMB key ceremony helper (OMN-46).
#
# This tool never writes an RPMB key and never issues an RPMB write. The key
# is programmed by OP-TEE in the secure world, and only by a one-time,
# CID-pinned firmware build from ci_firmware-rk.yml (input rpmb_write_key_cid).
# This helper:
#   1. refuses rk3399 until firmware publishes huk_status=provisioned-secure
#      (today OP-TEE has no per-device HUK there: the RPMB key HMAC(HUK, CID)
#      would be computable from the public CID; ADR-038 lists what a secret
#      rk3399 HUK needs) and refuses any SoC it does not recognise. On rk3399
#      the refusal names the live SeFuse (EFUSE1) state read through
#      tee-rollback-pta.py sefuse-status (efuse1-unprogrammed, or
#      efuse1-provisioned-awaiting-rom-sb once the HUK words are burned);
#   2. on rk3588 / rk3566 / rk3568 prints each fitted eMMC's 32-hex CID and
#      its read-only `mmc rpmb read-counter` state;
#   3. without --confirm-cid, explains the ceremony and stops;
#   4. with --confirm-cid <32hex>, checks the CID belongs to a fitted eMMC
#      whose RPMB key is not programmed yet, then prints the exact workflow
#      dispatch for the ceremony build.
#
# Usage:
#   enroll-rpmb.sh [--confirm-cid <32hex>]
#
# Exit codes:
#   0  explained or confirmed (nothing was written)
#   2  usage error
#   3  refused: SoC without a per-device HUK (rk3399) or unknown SoC
#   4  no eMMC card with an RPMB partition enumerated (the eMMC host may
#      still have a module fitted that did not answer: see emmc_status)
#   5  --confirm-cid does not match a fitted eMMC, or its key is already
#      programmed, or its RPMB state could not be read
#
# Test hooks: YUBIOS_PREFLIGHT_SYSROOT, YUBIOS_PREFLIGHT_MMC (shared with
# rotpk-preflight.sh), YUBIOS_TEE_MOCK_STATE, YUBIOS_TEE_PTA_HELPER.

set -euo pipefail

SELF="$(readlink -f "${BASH_SOURCE[0]}")"
LIB="$(dirname "$SELF")/rotpk-preflight.sh"
if [[ ! -r "$LIB" ]]; then
  printf 'enroll-rpmb: missing %s\n' "$LIB" >&2
  exit 1
fi
# shellcheck source=usr/lib/yubiOS/rotpk-preflight.sh
source "$LIB"

usage() {
  sed -n '2,/^set -euo pipefail$/p' "$SELF" | sed '$d' | sed 's/^# \{0,1\}//'
}

# Live rk3399 SeFuse EFUSE1 state from the yubios.rk3399.sefuse.pta STATUS
# command (read-only), or "unavailable" without a TEE or that PTA.
rpmb_sefuse_live() {
  local helper out rc=0 v=""
  helper="${YUBIOS_TEE_PTA_HELPER:-$(dirname "$SELF")/tee-rollback-pta.py}"
  if [[ -r "$helper" ]] && command -v python3 >/dev/null 2>&1; then
    out="$(python3 "$helper" sefuse-status --json 2>/dev/null)" || rc=$?
    if [[ "$rc" -eq 0 && "$out" =~ \"efuse1\":\ *\"([a-z0-9-]+)\" ]]; then
      v="${BASH_REMATCH[1]}"
    fi
  fi
  case "$v" in
    efuse1-provisioned) printf 'efuse1-provisioned-awaiting-rom-sb\n' ;;
    '') printf 'unavailable\n' ;;
    *) printf '%s\n' "$v" ;;
  esac
}

confirm_cid=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --confirm-cid)
      [[ $# -ge 2 ]] || { usage >&2; exit 2; }
      confirm_cid="$2"
      shift
      ;;
    --confirm-cid=*) confirm_cid="${1#--confirm-cid=}" ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'enroll-rpmb: unknown argument: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

if [[ -n "$confirm_cid" ]] && ! [[ "$confirm_cid" =~ ^[0-9A-Fa-f]{32}$ ]]; then
  printf 'enroll-rpmb: --confirm-cid must be exactly 32 hex digits\n' >&2
  exit 2
fi

soc="$(pf_detect_soc)"
huk="$(pf_huk_class "$soc")"

huk_status="$(pf_huk_status "$soc")"

case "$soc" in
  rk3399)
    sefuse_live="$(rpmb_sefuse_live)"
    printf 'RK3399 live SeFuse EFUSE1 state: %s (huk_status=%s)\n' "$sefuse_live" "$huk_status" >&2
    if [[ "$huk_status" == "provisioned-secure" || "$sefuse_live" == "efuse1-provisioned-awaiting-rom-sb" ]]; then
      cat >&2 <<'EOF'
REFUSED: firmware reports huk_status=provisioned-secure on RK3399, but the
RK3399 RPMB ceremony lane is not enabled in ci_firmware-rk.yml yet. A secret
RK3399 HUK is only meaningful behind ROM-verified boot (RK3399 SeFuse RSA hash
and enable flag); see ADR-038 step R5. Nothing was written.
EOF
      exit 3
    fi
    if [[ "$sefuse_live" == "efuse1-unprogrammed" ]]; then
      printf 'The EFUSE1 HUK words read blank: the SeFuse HUK burn ceremony has not run.\n' >&2
    fi
    cat >&2 <<'EOF'
REFUSED: RPMB key programming is not allowed on RK3399 (RockPro64).

OP-TEE's plat-rockchip port has no hardware unique key for rk3399: the weak
tee_otp_get_hw_unique_key() stub returns 16 zero bytes. OP-TEE derives the
RPMB key as HMAC(HUK subkey, eMMC CID), and the CID is public (sysfs, boot
logs). A key programmed from this firmware would be computable by anyone,
and an eMMC RPMB key can never be changed or erased afterwards. RPMB replay
protection on this chip would be worthless for its whole life.

The RockPro64 stays on volatile StMM and fTPM NV with the threat-modelled
ESP-file Secure Boot model (Path B). Run the RPMB ceremony on an OTP-HUK
board instead (PineTab2 rk3566, or ROCK 5B rk3588 once its fitted eMMC
module enumerates). ADR-038 tracks the RK3399 secret-HUK path.
EOF
    exit 3
    ;;
  rk3588|rk3566|rk3568) ;;
  *)
    printf 'REFUSED: unrecognised SoC (%s). RPMB key programming is only supported on rk3588, rk3566 and rk3568.\n' "$soc" >&2
    exit 3
    ;;
esac

# Fitted eMMC devices: mmcblkN whose device/type is MMC and that has an RPMB
# character device. Collect name, CID, product name and counter state.
names=()
cids=()
products=()
states=()
sysblock="$(pf_path /sys/block)"
for blk in "$sysblock"/mmcblk*; do
  [[ -d "$blk" ]] || continue
  name="$(basename "$blk")"
  [[ "$name" =~ ^mmcblk[0-9]+$ ]] || continue
  type="$(cat "$blk/device/type" 2>/dev/null || true)"
  [[ "$type" == "MMC" ]] || continue
  rpmb="$(pf_path "/dev/${name}rpmb")"
  [[ -e "$rpmb" ]] || continue
  cid="$(tr -d '[:space:]' < "$blk/device/cid" 2>/dev/null || true)"
  [[ "$cid" =~ ^[0-9A-Fa-f]{32}$ ]] || cid="unreadable"
  names+=("$name")
  cids+=("${cid^^}")
  products+=("$(tr -cd '[:alnum:] ._-' < "$blk/device/name" 2>/dev/null || true)")
  states+=("$(pf_rpmb_counter_state "$rpmb")")
done

printf 'yubiOS RPMB key ceremony helper (writes nothing)\n'
printf '  SoC               %s (OP-TEE HUK class %s)\n' "$soc" "$huk"

if [[ "${#names[@]}" -eq 0 ]]; then
  emmc_status="$(pf_emmc_status "$soc" none)"
  printf '  eMMC              no card with an RPMB partition enumerated (emmc_status=%s)\n' "$emmc_status"
  case "$emmc_status" in
    unreachable-or-unseated|host-not-probed)
      printf '\nNothing to program: the eMMC host %s is enabled but no card answered.\n' "$(pf_emmc_host_addr "$soc")"
      printf 'A fitted module with a loose board-to-board connection reports this way; reseat it\n'
      printf 'and re-run. StMM and fTPM NV stay volatile until then.\n'
      ;;
    *)
      printf '\nNothing to program: no eMMC card enumerated on this board. StMM and fTPM NV stay volatile.\n'
      ;;
  esac
  exit 4
fi

for i in "${!names[@]}"; do
  printf '  eMMC              %s %s\n' "${names[$i]}" "${products[$i]:-}"
  printf '    CID             %s\n' "${cids[$i]}"
  printf '    RPMB state      %s\n' "${states[$i]}"
done

ceremony_cmd() {
  printf 'gh workflow run ci_firmware-rk.yml -R yubi-OS/yubiOS -f rpmb_write_key_cid=%s -f Docker_push=false\n' "$1"
}

if [[ -z "$confirm_cid" ]]; then
  cat <<'EOF'

How the one-time RPMB key ceremony works (IRREVERSIBLE per eMMC chip):
  1. Confirm the CID above belongs to the board in front of you:
       yubiOS-enroll-rpmb --confirm-cid <32-hex CID>
  2. Dispatch the CID-pinned ceremony build. It builds OP-TEE with
     CFG_RPMB_WRITE_KEY=y and CFG_RPMB_WRITE_KEY_CID=<CID>, so it can only
     ever program that one chip. Publish and Docker push are disabled for it.
  3. Flash it attended (rockchip-sd-flash), boot once, and check that
     `mmc rpmb read-counter` now returns a counter.
  4. Flash the normal firmware (rpmb_write_key=n) back right away. It
     verifies the programmed key and never writes it.
EOF
  for i in "${!names[@]}"; do
    [[ "${cids[$i]}" == "unreadable" ]] && continue
    printf '\nCeremony dispatch for %s, only after --confirm-cid:\n  ' "${names[$i]}"
    ceremony_cmd "${cids[$i]}"
  done
  exit 0
fi

want="${confirm_cid^^}"
for i in "${!names[@]}"; do
  [[ "${cids[$i]}" == "$want" ]] || continue
  case "${states[$i]}" in
    key-not-programmed) ;;
    key-programmed:*)
      printf '\nREFUSED: %s already has an RPMB key (%s). It can never be reprogrammed.\n' "${names[$i]}" "${states[$i]}" >&2
      exit 5
      ;;
    *)
      printf '\nREFUSED: RPMB state of %s is %s; install mmc-utils and re-run as root before any ceremony.\n' "${names[$i]}" "${states[$i]}" >&2
      exit 5
      ;;
  esac
  printf '\nCID %s CONFIRMED on %s (RPMB key not programmed).\n' "$want" "${names[$i]}"
  printf 'IRREVERSIBLE: this eMMC RPMB key can never be changed or erased; replacing it means replacing the chip.\n'
  printf 'Dispatch the ceremony build (Docker push stays off):\n  '
  ceremony_cmd "$want"
  printf 'This helper wrote nothing. OP-TEE programs the key on the first boot of that build.\n'
  exit 0
done

printf '\nREFUSED: --confirm-cid %s does not match any fitted eMMC on this board.\n' "$want" >&2
exit 5
