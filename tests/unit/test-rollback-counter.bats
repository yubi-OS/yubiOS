#!/usr/bin/env bats
# OMN-46 / ADR-038 (no hardware, no root):
#   - rotpk-preflight.sh emmc_status=, counter_backend=, counter_state=
#   - ROCK 5B fitted-but-unseated eMMC (fe2e0000, -110) is reported as
#     unreachable-or-unseated / rpmb_policy=emmc-unreachable
#   - rk3588 OTP unary counter decode, monotonic plan and refusals
#   - rollback-counter.sh status / plan / ceremony and its write refusal
#   - enroll-rpmb.sh keeps rk3399 refused even when firmware reports a HUK
# shellcheck disable=SC2016

setup() {
  REPO_ROOT="$(cd -- "$BATS_TEST_DIRNAME/../.." && pwd -P)"
  PRE="$REPO_ROOT/usr/lib/yubiOS/rotpk-preflight.sh"
  ENR="$REPO_ROOT/usr/lib/yubiOS/enroll-rpmb.sh"
  RBC="$REPO_ROOT/usr/lib/yubiOS/rollback-counter.sh"
  WRAP="$REPO_ROOT/usr/bin/yubiOS-rollback-counter"
  S="$BATS_TEST_TMPDIR/sysroot"
  MMC_CALLS="$BATS_TEST_TMPDIR/mmc.calls"
  mkdir -p "$S/proc/device-tree/chosen" "$S/sys/firmware/efi/efivars" "$S/sys/block" "$S/sys/class/mmc_host" "$S/dev" "$S/run/yubiOS"
  : > "$MMC_CALLS"
  cat > "$BATS_TEST_TMPDIR/mmc" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$MOCK_MMC_CALLS"
if [ "$1 $2" != "rpmb read-counter" ]; then
  echo "mock mmc: refused non read-counter call: $*" >&2
  exit 99
fi
case "${MOCK_MMC_MODE:-unprogrammed}" in
  unprogrammed) echo "RPMB operation failed, retcode 0x0007"; exit 1 ;;
  programmed) echo "Counter value: 0x00000005"; exit 0 ;;
  *) echo "ioctl: Operation not permitted" >&2; exit 1 ;;
esac
EOF
  chmod +x "$BATS_TEST_TMPDIR/mmc"
  export MOCK_MMC_CALLS="$MMC_CALLS"
  export YUBIOS_PREFLIGHT_SYSROOT="$S"
  export YUBIOS_PREFLIGHT_MMC="$BATS_TEST_TMPDIR/mmc"
  export YUBIOS_PREFLIGHT_KMSG="$BATS_TEST_TMPDIR/kmsg"
  export YUBIOS_PREFLIGHT_FW_MANIFEST="$BATS_TEST_TMPDIR/no-manifest"
}

refute() {
  if "$@"; then
    return 1
  fi
}

fake_soc() { # soc board-compatible model
  printf '%s\0%s\0' "$2" "rockchip,$1" > "$S/proc/device-tree/compatible"
  printf '%s\0' "$3" > "$S/proc/device-tree/model"
}

# eMMC host node + probed mmc_host, optionally with an enumerated card.
fake_emmc_host() { # addr hostname status [card]
  mkdir -p "$S/proc/device-tree/mmc@$1"
  printf '%s\0' "$3" > "$S/proc/device-tree/mmc@$1/status"
  if [ "$3" = "okay" ]; then
    mkdir -p "$S/sys/devices/platform/$1.mmc/mmc_host/$2"
    ln -sfn "$S/sys/devices/platform/$1.mmc/mmc_host/$2" "$S/sys/class/mmc_host/$2"
    if [ -n "${4:-}" ]; then
      mkdir -p "$S/sys/devices/platform/$1.mmc/mmc_host/$2/$2:0001"
    fi
  fi
}

fake_emmc() { # mmcblkN cid name
  mkdir -p "$S/sys/block/$1/device"
  echo MMC > "$S/sys/block/$1/device/type"
  echo "$2" > "$S/sys/block/$1/device/cid"
  echo "$3" > "$S/sys/block/$1/device/name"
  : > "$S/dev/$1rpmb"
}

fake_otp_nvmem() {
  mkdir -p "$S/sys/bus/nvmem/devices/rockchip-otp0"
  : > "$S/sys/bus/nvmem/devices/rockchip-otp0/nvmem"
}

rock5b_unseated_fixture() {
  fake_soc rk3588 radxa,rock-5b "Radxa ROCK 5B"
  fake_emmc_host fe2e0000 mmc0 okay
  fake_otp_nvmem
}

# ── syntax and write-free code ─────────────────────────────────────────────

@test "preflight, enroll-rpmb, rollback-counter are valid bash; /usr/bin/yubiOS-rollback-counter is a Containerfile symlink" {
  bash -n "$PRE"
  bash -n "$ENR"
  bash -n "$RBC"
  # Wired like yubiOS-upgrade and yubiOS-rotpk-preflight: ln -sf in the Containerfile,
  # no separate file under usr/bin in the repo.
  grep -qE '^[[:space:]]*ln -sf /usr/lib/yubiOS/rollback-counter\.sh[[:space:]]+/usr/bin/yubiOS-rollback-counter[[:space:]]' "$REPO_ROOT/Containerfile"
  grep -qE '^[[:space:]]*ln -sf /usr/lib/yubiOS/rotpk-preflight\.sh[[:space:]]+/usr/bin/yubiOS-rotpk-preflight[[:space:]]' "$REPO_ROOT/Containerfile"
  [ ! -e "$WRAP" ]
  [ -x "$RBC" ]
}

@test "rollback-counter and preflight contain no OTP, RPMB or TEE write path" {
  for f in "$PRE" "$RBC" "$ENR"; do
    code="$(grep -v '^[[:space:]]*#' "$f")"
    refute grep -Eq 'write-key|write-block|rpmb write|nvmem.*>|> *"?\$\{?nvmem|/dev/tee[0-9]|tee-supplicant|otp_write|rockchip_otp_write|dd if=|BURN_HASH|LOCKDOWN' <<<"$code"
  done
}

# ── emmc_status (ROCK 5B module fitted, connection suspect) ────────────────

@test "ROCK 5B with an enabled fe2e0000 host and no card is unreachable-or-unseated, not no-eMMC" {
  rock5b_unseated_fixture
  run "$PRE" --boot-summary
  [ "$status" -eq 0 ]
  [[ "$output" == *" rpmb_devs=none rpmb_counter=no-rpmb-device rpmb_policy=emmc-unreachable emmc_status=unreachable-or-unseated counter_backend=rk3588-otp counter_state=needs-secure-reader "* ]]
  refute grep -q 'no-emmc' <<<"$output"
  run "$PRE"
  [[ "$output" == *"eMMC host           unreachable-or-unseated (fe2e0000)"* ]]
  [[ "$output" == *"reseat it before"* ]]
  [ ! -s "$MMC_CALLS" ]
}

@test "emmc_status distinguishes host-disabled, host-not-probed and present-no-rpmb" {
  fake_soc rk3588 radxa,rock-5b "Radxa ROCK 5B"
  fake_emmc_host fe2e0000 mmc0 disabled
  run "$PRE" --boot-summary
  [[ "$output" == *" emmc_status=host-disabled "* ]]
  [[ "$output" == *" rpmb_policy=no-rpmb-device "* ]]
  printf 'okay\0' > "$S/proc/device-tree/mmc@fe2e0000/status"
  run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_policy=emmc-unreachable emmc_status=host-not-probed "* ]]
  fake_emmc_host fe2e0000 mmc0 okay card
  run "$PRE" --boot-summary
  [[ "$output" == *" emmc_status=present-no-rpmb "* ]]
}

@test "a seated ROCK 5B eMMC reports present and the OTP-HUK ceremony policy" {
  rock5b_unseated_fixture
  fake_emmc mmcblk0 15010042474e443452059b1cf4d4c400 BJTD4R
  MOCK_MMC_MODE=unprogrammed run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_devs=mmcblk0rpmb rpmb_counter=key-not-programmed rpmb_policy=ceremony-pending emmc_status=present "* ]]
}

# ── counter_backend / counter_state ────────────────────────────────────────

@test "rk3588 counter_state reads a firmware-published index from the DT or /run" {
  rock5b_unseated_fixture
  printf '\x00\x00\x00\x07' > "$S/proc/device-tree/chosen/yubios,rollback-index"
  run "$PRE" --boot-summary
  [[ "$output" == *" counter_backend=rk3588-otp counter_state=otp-index=7/64 "* ]]
  rm -f "$S/proc/device-tree/chosen/yubios,rollback-index"
  echo "index=12 capacity=64 source=optee" > "$S/run/yubiOS/rollback-counter"
  run "$PRE" --boot-summary
  [[ "$output" == *" counter_state=otp-index=12/64 "* ]]
  echo "index=99 capacity=64" > "$S/run/yubiOS/rollback-counter"
  run "$PRE" --boot-summary
  [[ "$output" == *" counter_state=corrupt "* ]]
}

@test "rk3399 counter_backend=rk3399-rpmb stays blocked on the zero-stub HUK" {
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  fake_emmc_host fe330000 mmc1 okay card
  fake_emmc mmcblk2 45010044413430333201a60e5043c700 DA4032
  MOCK_MMC_MODE=unprogrammed run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_policy=refused-zero-huk emmc_status=present counter_backend=rk3399-rpmb counter_state=blocked-zero-stub-huk "* ]]
  echo unprovisioned > "$S/run/yubiOS/huk-status"
  MOCK_MMC_MODE=unprogrammed run "$PRE" --boot-summary
  [[ "$output" == *" counter_state=blocked-unprovisioned-huk "* ]]
  # a garbage marker falls back to the SoC table
  echo 'provisioned; rm -rf /' > "$S/run/yubiOS/huk-status"
  MOCK_MMC_MODE=unprogrammed run "$PRE" --boot-summary
  [[ "$output" == *" counter_state=blocked-zero-stub-huk "* ]]
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  MOCK_MMC_MODE=unprogrammed run "$PRE" --json
  run python3 -c '
import json, sys
d = json.loads(sys.stdin.read())
assert d["counter_backend"] == "rk3399-rpmb", d
assert d["huk_status"] == "zero-stub", d
assert d["counter_capacity"] is None, d
assert d["rpmb_key_programming_allowed"] is False, d
' <<<"$output"
  [ "$status" -eq 0 ]
}

@test "enroll-rpmb keeps rk3399 refused even when firmware reports provisioned-secure" {
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  fake_emmc mmcblk2 45010044413430333201a60e5043c700 DA4032
  echo provisioned-secure > "$S/run/yubiOS/huk-status"
  run "$ENR" --confirm-cid 45010044413430333201A60E5043C700
  [ "$status" -eq 3 ]
  [[ "$output" == *"ceremony lane is not enabled"* ]]
  [ ! -s "$MMC_CALLS" ]
}

@test "enroll-rpmb on ROCK 5B with an unseated module asks for a reseat" {
  rock5b_unseated_fixture
  run "$ENR"
  [ "$status" -eq 4 ]
  [[ "$output" == *"emmc_status=unreachable-or-unseated"* ]]
  [[ "$output" == *"reseat it"* ]]
}

# ── dry-run planning (programs nothing) ────────────────────────────────────

@test "--counter-dry-run plans unary 0->1 bits across both rollback words" {
  rock5b_unseated_fixture
  run "$PRE" --counter-dry-run 5 --counter-raw 0x7,0
  [ "$status" -eq 0 ]
  [[ "$output" == *"current index       3/64"* ]]
  [[ "$output" == *"word 0x54: 0x00000007 -> 0x0000001f (program 0x00000018)"* ]]
  [[ "$output" == *"word 0x55: 0x00000000 -> 0x00000000 (program 0x00000000)"* ]]
  run "$PRE" --counter-dry-run 40 --counter-from 33
  [ "$status" -eq 0 ]
  [[ "$output" == *"word 0x54: 0xffffffff -> 0xffffffff (program 0x00000000)"* ]]
  [[ "$output" == *"word 0x55: 0x00000001 -> 0x000000ff (program 0x000000fe)"* ]]
  run "$PRE" --counter-dry-run 64 --counter-from 0
  [ "$status" -eq 0 ]
  [[ "$output" == *"word 0x55: 0x00000000 -> 0xffffffff (program 0xffffffff)"* ]]
  [[ "$output" == *"DRY RUN ONLY"* ]]
}

@test "--counter-dry-run refuses a decrease, overflow, corrupt words and an unknown start" {
  rock5b_unseated_fixture
  run "$PRE" --counter-dry-run 3 --counter-raw 0xf,0
  [ "$status" -eq 3 ]
  [[ "$output" == *"never decreases"* ]]
  run "$PRE" --counter-dry-run 65 --counter-from 0
  [ "$status" -eq 3 ]
  [[ "$output" == *"exceeds the OTP capacity of 64"* ]]
  run "$PRE" --counter-dry-run 9 --counter-raw 0x5,0
  [ "$status" -eq 3 ]
  run "$PRE" --counter-dry-run 9 --counter-raw 0xff,0x1
  [ "$status" -eq 3 ]
  [[ "$output" == *"not a valid unary counter"* ]]
  run "$PRE" --counter-dry-run 2
  [ "$status" -eq 4 ]
  [[ "$output" == *"needs-secure-reader"* ]]
  echo "index=2 capacity=64" > "$S/run/yubiOS/rollback-counter"
  run "$PRE" --counter-dry-run 2
  [ "$status" -eq 0 ]
  [[ "$output" == *"word 0x54: 0x00000003 -> 0x00000003 (program 0x00000000)"* ]]
  run "$PRE" --counter-dry-run
  [ "$status" -eq 2 ]
}

@test "--counter-dry-run on rk3399 without explicit words is refused as the wrong backend" {
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  run "$PRE" --counter-dry-run 1
  [ "$status" -eq 3 ]
  [[ "$output" == *"rk3399-rpmb"* ]]
}

# ── rollback-counter.sh ────────────────────────────────────────────────────

@test "rollback-counter status, plan and ceremony are read-only" {
  rock5b_unseated_fixture
  run "$RBC" status
  [ "$status" -eq 0 ]
  [[ "$output" == *"backend             rk3588-otp"* ]]
  [[ "$output" == *"OTP_S words 0x54..0x55, unary, 64 steps"* ]]
  command -v python3 >/dev/null 2>&1 && {
    run "$RBC" status --json
    python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); assert d["counter_writes_allowed"] is False and d["counter_capacity"] == 64, d' <<<"$output"
  }
  run "$RBC" plan 4 --raw 0x3,0x0
  [ "$status" -eq 0 ]
  [[ "$output" == *"program 0x0000000c"* ]]
  run "$RBC" plan 1 --raw 0x3,0x0
  [ "$status" -eq 3 ]
  run "$RBC" ceremony 4
  [ "$status" -eq 0 ]
  [[ "$output" == *"CFG_YUBIOS_RK_ROLLBACK_TARGET=4"* ]]
  [[ "$output" == *"this helper wrote nothing"* ]]
  run "$RBC" ceremony 65
  [ "$status" -eq 3 ]
  [ ! -s "$MMC_CALLS" ]
}

@test "rollback-counter refuses every write verb and rk3399 ceremonies" {
  rock5b_unseated_fixture
  for verb in write burn fuse commit increment --commit --write; do
    run "$RBC" "$verb" 5
    [ "$status" -eq 3 ]
    [[ "$output" == *"never fuses OTP"* ]]
  done
  run "$RBC" bogus
  [ "$status" -eq 2 ]
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  run "$RBC" ceremony 3
  [ "$status" -eq 3 ]
}
