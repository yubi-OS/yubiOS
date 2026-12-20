#!/usr/bin/env bats
# OMN-46 / ADR-038 (no hardware, no root):
#   - rotpk-preflight.sh emmc_status=, counter_backend=, counter_state=
#   - ROCK 5B fitted-but-unseated eMMC (fe2e0000, -110) is reported as
#     unreachable-or-unseated / rpmb_policy=emmc-unreachable
#   - rk3588 OTP unary counter decode, monotonic plan and refusals
#   - rollback-counter.sh status / plan / ceremony and its write refusal
#   - enroll-rpmb.sh keeps rk3399 refused even when firmware reports a HUK
#   - Wave 3 (OMN-46 / OMN-212): tee-rollback-pta.py against a JSON mock of the
#     locked PTA ABI (YUBIOS_TEE_MOCK_STATE), rollback-counter.sh status/check/
#     test-sim/advance, /run marker publishing, yubiOS-rollback-check.service,
#     YUBIOS_SVN + org.yubios.svn, U-Boot 0004 and its ci_firmware-rk.yml wiring
# shellcheck disable=SC2016

setup() {
  REPO_ROOT="$(cd -- "$BATS_TEST_DIRNAME/../.." && pwd -P)"
  PRE="$REPO_ROOT/usr/lib/yubiOS/rotpk-preflight.sh"
  ENR="$REPO_ROOT/usr/lib/yubiOS/enroll-rpmb.sh"
  RBC="$REPO_ROOT/usr/lib/yubiOS/rollback-counter.sh"
  PTA="$REPO_ROOT/usr/lib/yubiOS/tee-rollback-pta.py"
  UNITF="$REPO_ROOT/usr/lib/systemd/system/yubiOS-rollback-check.service"
  WF="$REPO_ROOT/.github/workflows/ci_firmware-rk.yml"
  UB4="$REPO_ROOT/firmware/u-boot/0004-cmd-yubios-rollback-pta-check.patch"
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
  unset YUBIOS_TEE_MOCK_STATE YUBIOS_TEE_DEV YUBIOS_RUN_DIR YUBIOS_OS_RELEASE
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

# ── Wave 3: PTA client, live status, check, test-sim, advance ──────────────

# JSON mock of yubios.rollback.pta (+ optional SeFuse PTA). Flags: 0x01 SIM,
# 0x02 `FUSE_UNLOCK` (fuse-arm build), 0x10 `BLOCKED_HUK`, 0x20 `RPMB_NO_KEY`.
mock_pta() { # backend hw flags [get_state]
  M="$BATS_TEST_TMPDIR/tee.json"
  printf '{"rollback": {"backend": "%s", "capacity": 64, "hw_index": %s, "sim_index": %s, "flags": %s, "get_state": %s, "next_challenge": 305441741, "ttl": 120}}\n' \
    "$1" "$2" "$2" "$(($3))" "${4:-true}" > "$M"
  export YUBIOS_TEE_MOCK_STATE="$M" YUBIOS_RUN_DIR="$S/run/yubiOS"
}

mock_sefuse() { # huk_state sefuse_flags
  python3 -c '
import json, sys
p, huk, flags = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0)
d = json.load(open(p))
d["sefuse"] = {"huk_state": huk, "flags": flags, "words": {"0": 0, "31": 0, "16": 0, "17": 0}, "huk_word_base": 24}
json.dump(d, open(p, "w"))
' "$M" "$1" "$2"
}

mock_fail() { # pta cmd ERROR_NAME
  python3 -c '
import json, sys
p, pta, cmd, err = sys.argv[1:5]
d = json.load(open(p))
d[pta]["fail"] = {cmd: err}
json.dump(d, open(p, "w"))
' "$M" "$1" "$2" "$3"
}

mock_get() { # python expression over the mock state d
  python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))' "$M" "$1"
}

extract_step() { # workflow step-name-prefix -> its run: block, dedented
  python3 -c '
import sys
lines = open(sys.argv[1]).read().splitlines()
for i, line in enumerate(lines):
    if line.strip().startswith("- name: " + sys.argv[2]):
        j = i + 1
        while lines[j].strip() != "run: |":
            j += 1
        ind = len(lines[j]) - len(lines[j].lstrip()) + 2
        out = []
        for l in lines[j + 1:]:
            if l.strip() and len(l) - len(l.lstrip()) < ind:
                break
            out.append(l[ind:] if l.strip() else "")
        print("\n".join(out))
        sys.exit(0)
sys.exit("step not found")
' "$WF" "$1"
}

@test "tee-rollback-pta.py: 0755 stdlib python3, locked UUIDs and ioctls, no TEE code in the shell tools" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  [ -x "$PTA" ]
  head -n1 "$PTA" | grep -qx '#!/usr/bin/env python3'
  python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' "$PTA"
  run python3 -c '
import ast, sys
tree = ast.parse(open(sys.argv[1]).read())
mods = set()
for n in ast.walk(tree):
    if isinstance(n, ast.Import):
        mods |= {a.name.split(".")[0] for a in n.names}
    elif isinstance(n, ast.ImportFrom):
        mods.add(n.module.split(".")[0])
allowed = {"ctypes", "errno", "fcntl", "json", "os", "struct", "sys", "time"}
assert mods <= allowed, mods - allowed
' "$PTA"
  [ "$status" -eq 0 ]
  grep -q '8f3c1e2a4b6d4c1e9a510e7b2d46c388' "$PTA"
  grep -q '7a4e2b915c384d0f8e621b9c3d57e399' "$PTA"
  grep -q 'TEE_IOC_OPEN_SESSION = 0x8010A402' "$PTA"
  grep -q 'TEE_IOC_INVOKE = 0x8010A403' "$PTA"
  grep -q 'TEE_IOC_CLOSE_SESSION = 0x8004A405' "$PTA"
  grep -q 'FUSE_MAGIC = 0x46555345' "$PTA"
  for f in "$PRE" "$RBC" "$ENR" "$REPO_ROOT/usr/lib/yubiOS/yubios-upgrade.sh"; do
    code="$(grep -v '^[[:space:]]*#' "$f")"
    refute grep -Eq '/dev/tee|ioctl|0x8010a40|TEE_IOC' <<<"$code"
  done
}

@test "tee-rollback-pta.py: no TEE device or no PTA exits 5; usage errors exit 2" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  YUBIOS_TEE_DEV="$BATS_TEST_TMPDIR/no-tee0" run python3 "$PTA" state
  [ "$status" -eq 5 ]
  [[ "$output" == *"ITEM_NOT_FOUND"* ]]
  # The default device follows the preflight sysroot (no tee0 in the fixture).
  run python3 "$PTA" sefuse-status --json
  [ "$status" -eq 5 ]
  mock_pta rk3588-otp 0 1
  printf '{"tee_present": false}\n' > "$M"
  run python3 "$PTA" get
  [ "$status" -eq 5 ]
  printf '{"rollback": {"present": false}}\n' > "$M"
  run python3 "$PTA" state --json
  [ "$status" -eq 5 ]
  run python3 "$PTA" sefuse-probe
  [ "$status" -eq 5 ]
  run python3 "$PTA" bogus
  [ "$status" -eq 2 ]
  run python3 "$PTA" sim-advance 1
  [ "$status" -eq 2 ]
  run python3 "$PTA" check-svn x
  [ "$status" -eq 2 ]
}

@test "tee-rollback-pta.py: GET_STATE falls back to GET (legacy-readonly) and CHECK_SVN to a userspace compare" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  mock_pta rk3588-otp 5 0 false
  run python3 "$PTA" state
  [ "$status" -eq 0 ]
  [ "$output" = "hw=5 capacity=64 sim=5 mode=legacy-readonly backend=rk3588-otp flags=0x00 words=0x0000001f,0x00000000" ]
  run python3 "$PTA" get
  [ "$output" = "index=5 capacity=64 words=0x0000001f,0x00000000" ]
  run python3 "$PTA" check-svn 5
  [ "$status" -eq 0 ]
  [[ "$output" == *"floor=5 source=legacy-get verdict=allow"* ]]
  run python3 "$PTA" check-svn 4
  [ "$status" -eq 3 ]
  run python3 "$PTA" check-svn 4 --sim
  [ "$status" -eq 6 ]
  run python3 "$PTA" sim-advance 6 5
  [ "$status" -eq 6 ]
  [[ "$output" == *"NOT_IMPLEMENTED"* ]]
}

@test "tee-rollback-pta.py: verdict, compare-and-swap, SECURITY, capacity and NO_DATA exit codes" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  mock_pta rk3588-otp 3 1
  run python3 "$PTA" state --json
  [ "$status" -eq 0 ]
  python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d["mode"]=="simulation" and d["hw_index"]==3 and d["backend"]=="rk3588-otp" and d["flags"]["sim_supported"] is True, d' "$output"
  run python3 "$PTA" check-svn 2
  [ "$status" -eq 3 ]
  [[ "$output" == *"verdict=refused"* ]]
  run python3 "$PTA" sim-advance 4 3
  [ "$status" -eq 0 ]
  [ "$output" = "sim=4 capacity=64 delta=0x00000008,0x00000000" ]
  run python3 "$PTA" sim-advance 4 3
  [ "$status" -eq 4 ]
  run python3 "$PTA" sim-advance 3 4
  [ "$status" -eq 3 ]
  run python3 "$PTA" sim-advance 65 4
  [ "$status" -eq 1 ]
  [[ "$output" == *"BAD_PARAMETERS"* ]]
  run python3 "$PTA" fuse-arm 4 3
  [ "$status" -eq 6 ]
  run python3 "$PTA" rpmb-advance 4 3
  [ "$status" -eq 6 ]
  run python3 "$PTA" sim-reset
  [ "$status" -eq 0 ]
  [ "$(mock_get 'd["rollback"]["sim_index"]')" = 3 ]
  [ "$(mock_get 'd["rollback"]["hw_index"]')" = 3 ]
  mock_fail rollback 1 NO_DATA
  run python3 "$PTA" state
  [ "$status" -eq 7 ]
}

@test "tee-rollback-pta.py: FUSE_ARM/FUSE_COMMIT need the armed challenge, the magic and a matching CAS" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  mock_pta rk3588-otp 3 3
  run python3 "$PTA" fuse-commit 4 3 0x1234abcd
  [ "$status" -eq 4 ]
  run python3 "$PTA" fuse-arm 3 3
  [ "$status" -eq 3 ]
  run python3 "$PTA" fuse-arm 4 2
  [ "$status" -eq 4 ]
  run python3 "$PTA" fuse-arm 4 3
  [ "$status" -eq 0 ]
  [ "$output" = "challenge=0x1234abcd ttl=120 target=4" ]
  run python3 "$PTA" state
  [[ "$output" == *"mode=hardware-armed"* ]]
  # a wrong challenge disarms (single shot) and fuses nothing
  run python3 "$PTA" fuse-commit 4 3 0x1
  [ "$status" -eq 4 ]
  run python3 "$PTA" fuse-commit 4 3 0x1234abcd
  [ "$status" -eq 4 ]
  [ "$(mock_get 'd["rollback"]["hw_index"]')" = 3 ]
  run python3 "$PTA" fuse-arm 4 3
  run python3 "$PTA" fuse-commit 4 3 0x1234abcd
  [ "$status" -eq 0 ]
  [ "$output" = "hw=4 capacity=64" ]
  [ "$(mock_get 'd["rollback"]["hw_index"]')" = 4 ]
}

@test "status --json publishes /run/yubiOS/rollback-counter from the live rk3588 PTA" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  rock5b_unseated_fixture
  mock_pta rk3588-otp 3 1
  run "$RBC" status --json
  [ "$status" -eq 0 ]
  python3 -c '
import json, sys
d = json.loads(sys.argv[1])
assert d["pta_available"] is True and d["svn"] == 3 and d["sim_svn"] == 3, d
assert d["mode"] == "simulation" and d["counter_writes_allowed"] is False, d
assert d["counter_state"] == "otp-index=3/64" and d["counter_capacity"] == 64, d
assert d["sefuse_huk_state"] is None and d["read_only"] is True, d
' "$output"
  [ "$(cat "$S/run/yubiOS/rollback-counter")" = "index=3 capacity=64 sim=3 mode=simulation backend=rk3588-otp" ]
  run "$PRE" --boot-summary
  [[ "$output" == *" counter_backend=rk3588-otp counter_state=otp-index=3/64 "* ]]
  run "$PRE" --json
  python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d["counter_mode"]=="simulation" and d["sefuse_efuse1"]=="n/a", d' "$output"
  run "$RBC" status
  [[ "$output" == *"PTA                 svn=3 sim_svn=3 capacity=64 mode=simulation backend=rk3588-otp"* ]]
  # without a PTA the original keys stay and nothing is published
  rm -f "$S/run/yubiOS/rollback-counter"
  unset YUBIOS_TEE_MOCK_STATE
  run "$RBC" status --json
  python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d["pta_available"] is False and d["svn"] is None and d["counter_state"]=="needs-secure-reader", d' "$output"
  [ ! -e "$S/run/yubiOS/rollback-counter" ]
}

@test "rk3399 status writes huk-status and sefuse-probe.json from the live SeFuse STATUS" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  fake_emmc_host fe330000 mmc1 okay card
  fake_emmc mmcblk2 45010044413430333201a60e5043c700 DA4032
  mock_pta rk3399-rpmb 0 0x31
  mock_sefuse 0 0x20
  MOCK_MMC_MODE=unprogrammed run "$RBC" status --json
  [ "$status" -eq 0 ]
  python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d["mode"]=="blocked-huk" and d["sefuse_huk_state"]=="efuse1-unprogrammed" and d["huk_status"]=="zero-stub", d' "$output"
  [ "$(cat "$S/run/yubiOS/huk-status")" = zero-stub ]
  grep -q '"efuse1": "efuse1-unprogrammed"' "$S/run/yubiOS/sefuse-probe.json"
  MOCK_MMC_MODE=unprogrammed run "$PRE" --json
  python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d["sefuse_efuse1"]=="efuse1-unprogrammed" and d["counter_mode"]=="blocked-huk", d' "$output"
  # efuse1 blank on a CFG_INSECURE=n build -> unprovisioned
  mock_sefuse 0 0x08
  MOCK_MMC_MODE=unprogrammed run "$RBC" status
  [ "$(cat "$S/run/yubiOS/huk-status")" = unprovisioned ]
  MOCK_MMC_MODE=unprogrammed run "$PRE" --boot-summary
  [[ "$output" == *" counter_state=blocked-unprovisioned-huk "* ]]
  # partial words stay unprovisioned; a burned HUK on a secure build is provisioned-secure
  mock_sefuse 2 0x08
  MOCK_MMC_MODE=unprogrammed run "$RBC" status
  [ "$(cat "$S/run/yubiOS/huk-status")" = unprovisioned ]
  mock_sefuse 1 0x0f
  MOCK_MMC_MODE=unprogrammed run "$RBC" status
  [ "$(cat "$S/run/yubiOS/huk-status")" = provisioned-secure ]
  [[ "$output" == *"SeFuse EFUSE1       efuse1-provisioned"* ]]
  # provisioned-secure still never lets enroll-rpmb program a key
  : > "$MMC_CALLS"
  run "$ENR" --confirm-cid 45010044413430333201A60E5043C700
  [ "$status" -eq 3 ]
  [[ "$output" == *"efuse1-provisioned-awaiting-rom-sb"* ]]
  [[ "$output" == *"ceremony lane is not enabled"* ]]
  [ ! -s "$MMC_CALLS" ]
}

@test "enroll-rpmb names the live RK3399 SeFuse state (efuse1-unprogrammed) and still refuses" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  fake_emmc mmcblk2 45010044413430333201a60e5043c700 DA4032
  run "$ENR"
  [ "$status" -eq 3 ]
  [[ "$output" == *"live SeFuse EFUSE1 state: unavailable"* ]]
  [[ "$output" == *"16 zero bytes"* ]]
  mock_pta rk3399-rpmb 0 0x31
  mock_sefuse 0 0x20
  run "$ENR"
  [ "$status" -eq 3 ]
  [[ "$output" == *"live SeFuse EFUSE1 state: efuse1-unprogrammed"* ]]
  [[ "$output" == *"burn ceremony has not run"* ]]
  [[ "$output" == *"REFUSED: RPMB key programming is not allowed on RK3399"* ]]
  [ ! -s "$MMC_CALLS" ]
}

@test "check: no PTA skips (exit 0), allow is CHECK_OK, a downgrade is REFUSED (exit 3), default SVN from os-release" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  rock5b_unseated_fixture
  run "$RBC" check --image-svn 1
  [ "$status" -eq 0 ]
  [ "$output" = "[yubiOS] YUBIOS_ROLLBACK_CHECK_SKIP reason=no-pta image_svn=1" ]
  mock_pta rk3588-otp 2 1
  run "$RBC" check --image-svn 2
  [ "$status" -eq 0 ]
  [ "$output" = "[yubiOS] YUBIOS_ROLLBACK_CHECK_OK svn=2 image_svn=2 backend=rk3588-otp" ]
  [ "$(cat "$S/run/yubiOS/rollback-counter")" = "index=2 capacity=64 sim=2 mode=simulation backend=rk3588-otp" ]
  run "$RBC" check --image-svn 1
  [ "$status" -eq 3 ]
  [ "$output" = "[yubiOS] YUBIOS_ROLLBACK_REFUSED svn=2 image_svn=1 backend=rk3588-otp" ]
  printf 'NAME="yubiOS"\nYUBIOS_SVN=5\n' > "$BATS_TEST_TMPDIR/os-release"
  YUBIOS_OS_RELEASE="$BATS_TEST_TMPDIR/os-release" run "$RBC" check
  [ "$status" -eq 0 ]
  [[ "$output" == *"image_svn=5 "* ]]
  YUBIOS_OS_RELEASE="$BATS_TEST_TMPDIR/absent" run "$RBC" check
  [ "$status" -eq 3 ]
  [[ "$output" == *"YUBIOS_ROLLBACK_REFUSED svn=2 image_svn=0 "* ]]
  run "$RBC" check --image-svn x
  [ "$status" -eq 2 ]
  # simulation floor: after sim-advance 4 the sim check refuses 3, hardware still allows it
  python3 "$PTA" sim-advance 4 2 >/dev/null
  run "$RBC" check --image-svn 3 --sim
  [ "$status" -eq 3 ]
  run "$RBC" check --image-svn 3
  [ "$status" -eq 0 ]
  # a PTA error is reported, exit 1 (the unit's SuccessExitStatus=1 keeps booting)
  mock_fail rollback 1 CORRUPT_OBJECT
  run "$RBC" check --image-svn 3
  [ "$status" -eq 1 ]
  [[ "$output" == *"YUBIOS_ROLLBACK_CHECK_ERR"* ]]
}

@test "check on rk3399 skips with the live HUK or RPMB-key reason instead of hanging" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  mock_pta rk3399-rpmb 0 0x11
  mock_sefuse 0 0x20
  run "$RBC" check --image-svn 0
  [ "$status" -eq 0 ]
  [ "$output" = "[yubiOS] YUBIOS_ROLLBACK_CHECK_SKIP reason=huk-unprovisioned backend=rk3399-rpmb image_svn=0" ]
  [ "$(cat "$S/run/yubiOS/huk-status")" = zero-stub ]
  mock_pta rk3399-rpmb 0 0x21
  mock_sefuse 1 0x08
  run "$RBC" check --image-svn 0
  [ "$status" -eq 0 ]
  [[ "$output" == *"reason=rpmb-key-unprogrammed backend=rk3399-rpmb"* ]]
}

@test "test-sim walks the zero-burn PTA state machine and leaves the hardware index untouched" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  rock5b_unseated_fixture
  run "$RBC" test-sim
  [ "$status" -eq 3 ]
  [[ "$output" == *"nothing to simulate"* ]]
  mock_pta rk3588-otp 3 1
  run "$RBC" test-sim
  [ "$status" -eq 0 ]
  [[ "$output" == *"replay-cas"*"exit 4 (expected)"* ]]
  [[ "$output" == *"decrease"*"exit 3 (expected)"* ]]
  [[ "$output" == *"over-capacity"*"exit 1 (expected)"* ]]
  [[ "$output" == *"[yubiOS] YUBIOS_ROLLBACK_SIM_OK backend=rk3588-otp hw=3 tested_to=4"* ]]
  [ "$(mock_get 'd["rollback"]["hw_index"]')" = 3 ]
  [ "$(mock_get 'd["rollback"]["sim_index"]')" = 3 ]
  [ "$(mock_get '"fused" in d["rollback"]')" = False ]
  [ "$(mock_get 'sorted(set(d["calls"]))')" = "['rollback:1', 'rollback:2', 'rollback:3', 'rollback:4']" ]
  run "$RBC" test-sim --to 10
  [ "$status" -eq 0 ]
  [[ "$output" == *"tested_to=10"* ]]
  run "$RBC" test-sim --to 3
  [ "$status" -eq 3 ]
  run "$RBC" test-sim --to 65
  [ "$status" -eq 3 ]
  mock_pta rk3588-otp 64 1
  run "$RBC" test-sim
  [ "$status" -eq 3 ]
  mock_pta rk3588-otp 3 0 false
  run "$RBC" test-sim
  [ "$status" -eq 3 ]
  [[ "$output" == *"legacy-readonly"* ]]
}

@test "advance: refused without a TTY, under CI or systemd, on bad syntax and on the wrong SoC" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  rock5b_unseated_fixture
  mock_pta rk3588-otp 3 3
  run env -u CI -u GITHUB_ACTIONS -u INVOCATION_ID "$RBC" advance --confirm-otp-fuse --to 4 </dev/null
  [ "$status" -eq 3 ]
  [[ "$output" == *"interactive terminal"* ]]
  run env CI=1 "$RBC" advance --confirm-otp-fuse --to 4
  [ "$status" -eq 3 ]
  [[ "$output" == *"attended only"* ]]
  run env -u CI -u GITHUB_ACTIONS INVOCATION_ID=abc "$RBC" advance --confirm-otp-fuse --to 4
  [ "$status" -eq 3 ]
  run "$RBC" advance --to 4
  [ "$status" -eq 2 ]
  run "$RBC" advance --confirm-otp-fuse
  [ "$status" -eq 2 ]
  run "$RBC" advance --confirm-otp-fuse --confirm-rpmb-counter --to 4
  [ "$status" -eq 2 ]
  refute grep -Eq 'rollback:(5|6|7)' "$M"
  [ "$(mock_get 'd["rollback"]["hw_index"]')" = 3 ]
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  run env -u CI -u GITHUB_ACTIONS -u INVOCATION_ID "$RBC" advance --confirm-otp-fuse --to 4
  [ "$status" -eq 3 ]
  [[ "$output" == *"rk3588 only"* ]]
}

@test "advance --confirm-rpmb-counter on rk3399 refuses with the live HUK and RPMB-key reason" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  mock_pta rk3399-rpmb 0 0x11
  mock_sefuse 0 0x20
  run "$RBC" advance --confirm-rpmb-counter --to 1
  [ "$status" -eq 3 ]
  [[ "$output" == *"SeFuse EFUSE1 HUK is efuse1-unprogrammed (huk_status=zero-stub)"* ]]
  mock_pta rk3399-rpmb 0 0x21
  mock_sefuse 1 0x08
  run "$RBC" advance --confirm-rpmb-counter --to 1
  [ "$status" -eq 3 ]
  [[ "$output" == *"eMMC RPMB key is not programmed (live HUK state efuse1-provisioned)"* ]]
  refute grep -q 'rollback:7' "$M"
  rock5b_unseated_fixture
  run "$RBC" advance --confirm-rpmb-counter --to 1
  [ "$status" -eq 3 ]
  [[ "$output" == *"rk3399 only"* ]]
}

@test "advance --confirm-otp-fuse fuses only after the typed challenge at a real terminal" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  command -v script >/dev/null 2>&1 || skip "util-linux script not installed"
  rock5b_unseated_fixture
  mock_pta rk3588-otp 3 1
  run bash -c 'printf "x\n" | env -u CI -u GITHUB_ACTIONS -u INVOCATION_ID script -qec "$1 advance --confirm-otp-fuse --to 4" /dev/null' _ "$RBC"
  [[ "$output" == *"fuse-arm firmware build"* ]]
  [ "$(mock_get 'd["rollback"]["hw_index"]')" = 3 ]
  mock_pta rk3588-otp 3 3
  run bash -c 'printf "x\n" | env -u CI -u GITHUB_ACTIONS -u INVOCATION_ID script -qec "$1 advance --confirm-otp-fuse --to 6" /dev/null' _ "$RBC"
  [[ "$output" == *"--allow-jump"* ]]
  run bash -c 'printf "0x1234abcd BURN OTP STEP 5\n" | env -u CI -u GITHUB_ACTIONS -u INVOCATION_ID script -qec "$1 advance --confirm-otp-fuse --to 4" /dev/null' _ "$RBC"
  [[ "$output" == *"0x1234abcd BURN OTP STEP 4"* ]]
  [[ "$output" == *"did not match; nothing was fused"* ]]
  [ "$(mock_get 'd["rollback"]["hw_index"]')" = 3 ]
  run bash -c 'printf "0x1234abcd BURN OTP STEP 4\n" | env -u CI -u GITHUB_ACTIONS -u INVOCATION_ID script -qec "$1 advance --confirm-otp-fuse --to 4" /dev/null' _ "$RBC"
  [[ "$output" == *"word 0x54: 0x00000007 -> 0x0000000f (program 0x00000008)"* ]]
  [[ "$output" == *"[yubiOS] YUBIOS_ROLLBACK_FUSED hw=4"* ]]
  [ "$(mock_get 'd["rollback"]["hw_index"]')" = 4 ]
  [ "$(mock_get 'd["rollback"]["fused"]')" = "[4]" ]
  grep -q '^index=4 capacity=64 ' "$S/run/yubiOS/rollback-counter"
}

# ── Wave 3: unit, image SVN, U-Boot 0004, ci_firmware-rk.yml ───────────────

@test "yubiOS-rollback-check.service: early oneshot check that gates boot-health, never the display manager" {
  [ -f "$UNITF" ]
  mode="$(stat -c '%a' "$UNITF")"
  [ $(( 8#$mode & 8#022 )) -eq 0 ]
  grep -qx 'Type=oneshot' "$UNITF"
  grep -qx 'RemainAfterExit=yes' "$UNITF"
  grep -qx 'ExecStart=/usr/lib/yubiOS/rollback-counter.sh check' "$UNITF"
  grep -qx 'After=systemd-modules-load.service local-fs.target systemd-udevd.service' "$UNITF"
  grep -qx 'Before=yubiOS-rotpk-preflight.service yubiOS-boot-health.service boot-complete.target' "$UNITF"
  grep -qx 'SuccessExitStatus=1' "$UNITF"
  grep -qx 'FailureAction=none' "$UNITF"
  grep -qx 'RequiredBy=yubiOS-boot-health.service boot-complete.target' "$UNITF"
  grep -qx 'WantedBy=multi-user.target' "$UNITF"
  refute grep -Eq '^(Before|After|Requires|Wants|RequiredBy|WantedBy)=.*(gdm|display-manager)' "$UNITF"
  refute grep -Eq '^PrivateDevices=yes' "$UNITF"
  grep -qx 'enable yubiOS-rollback-check.service' "$REPO_ROOT/usr/lib/systemd/system-preset/85-yubiOS.preset"
}

@test "Containerfile: YUBIOS_SVN=1 in os-release equals LABEL org.yubios.svn; helper and unit wired; no --quiet" {
  CF="$REPO_ROOT/Containerfile"
  [ -f "$CF" ] || skip "repo checkout not available"
  grep -qF "printf 'YUBIOS_SVN=1\\n' >> /usr/lib/os-release" "$CF"
  grep -qF "test \"\$(grep -c '^YUBIOS_SVN=' /usr/lib/os-release)\" -eq 1" "$CF"
  label="$(sed -n 's/^LABEL org\.yubios\.svn="\([0-9]*\)"$/\1/p' "$CF")"
  [ "$label" = 1 ]
  for f in "$REPO_ROOT/Containerfile.dev" "$REPO_ROOT/Containerfile.assured"; do
    grep -qx "LABEL org.yubios.svn=\"$label\"" "$f"
  done
  grep -qF 'chmod 0755 /usr/lib/yubiOS/tee-rollback-pta.py' "$CF"
  grep -qF 'PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 /usr/lib/yubiOS/tee-rollback-pta.py --help' "$CF"
  grep -qF 'ln -sf ../yubiOS-rollback-check.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-rollback-check.service' "$CF"
  grep -qF 'ln -sf ../yubiOS-rollback-check.service /usr/lib/systemd/system/yubiOS-boot-health.service.requires/yubiOS-rollback-check.service' "$CF"
  grep -qF 'ln -sf ../yubiOS-rollback-check.service /usr/lib/systemd/system/boot-complete.target.requires/yubiOS-rollback-check.service' "$CF"
  for f in "$CF" "$REPO_ROOT/Containerfile.dev" "$REPO_ROOT/Containerfile.assured"; do
    refute grep -q -- '--quiet' "$f"
  done
}

@test "0004 U-Boot patch: pinned sha256, locked UUID, GET_STATE->GET fallback, SKIP never hangs, REFUSED hangs" {
  [ -f "$UB4" ]
  pinned="$(sed -n 's/^ *UBOOT_ROLLBACK_PATCH_SHA256: *\([0-9a-f]\{64\}\) *$/\1/p' "$WF")"
  [ -n "$pinned" ]
  [ "$(sha256sum "$UB4" | cut -d' ' -f1)" = "$pinned" ]
  grep -q 'UBOOT_ROLLBACK_PATCH_SRC: firmware/u-boot/0004-cmd-yubios-rollback-pta-check.patch' "$WF"
  grep -q '^From: yubiOS CI <ci@yubi-os.invalid>$' "$UB4"
  [ "$(grep -c '^diff --git' "$UB4")" -eq 3 ]
  grep -q '^diff --git a/cmd/yubios_rollback.c b/cmd/yubios_rollback.c$' "$UB4"
  grep -qF '+#define PTA_YUBIOS_ROLLBACK_UUID { 0x8f3c1e2a, 0x4b6d, 0x4c1e, \' "$UB4"
  grep -q '0x9a, 0x51, 0x0e, 0x7b, 0x2d, 0x46, 0xc3, 0x88' "$UB4"
  grep -qP '^\+#define YUBIOS_ROLLBACK_FLAG_BLOCKED_HUK\t0x10$' "$UB4"
  grep -qP '^\+#define YUBIOS_ROLLBACK_FLAG_RPMB_NO_KEY\t0x20$' "$UB4"
  grep -q 'ret == TEE_ERROR_NOT_IMPLEMENTED ||' "$UB4"
  grep -q 'YUBIOS_ROLLBACK_SKIP backend=none reason=no-pta' "$UB4"
  grep -q 'YUBIOS_ROLLBACK_SKIP backend=%s reason=huk-unprovisioned' "$UB4"
  grep -q 'YUBIOS_ROLLBACK_SKIP backend=%s reason=rpmb-key-unprogrammed' "$UB4"
  grep -q 'YUBIOS_ROLLBACK_REFUSED backend=%s svn=%u image_svn=%u' "$UB4"
  grep -q 'YUBIOS_ROLLBACK_OK backend=%s svn=%u image_svn=%u capacity=%u' "$UB4"
  grep -qF 'env_set_ulong("yubios_rollback_svn", st.hw_index);' "$UB4"
  # hang() only on REFUSED and on an unreadable PTA; every SKIP returns success
  [ "$(grep -cP '^\+\t\thang\(\);$' "$UB4")" -eq 2 ]
  skip_blocks="$(grep -A3 '^+.*printf("\[yubiOS\] YUBIOS_ROLLBACK_SKIP' "$UB4")"
  [ "$(grep -c 'return CMD_RET_SUCCESS' <<<"$skip_blocks")" -eq 3 ]
  refute grep -q 'hang' <<<"$skip_blocks"
  grep -q '^+config CMD_YUBIOS_ROLLBACK$' "$UB4"
  grep -q '^+config YUBIOS_FW_SVN$' "$UB4"
  grep -qF '+obj-$(CONFIG_CMD_YUBIOS_ROLLBACK) += yubios_rollback.o' "$UB4"
  # read-only: no OTP / RPMB write command ids on the U-Boot side
  refute grep -Eq 'FUSE_COMMIT|RPMB_ADVANCE|SIM_ADVANCE' "$UB4"
}

@test "ci_firmware-rk.yml: 0004 applied with git am, rollback check after the TPM marker, fuse-arm input off by default" {
  run grep -A1 -- '- name: Apply pinned yubios_rollback PTA check patch' "$WF"
  [[ "$output" == *"if: matrix.build_kind == 'rockchip'"* ]]
  grep -qF 'git -C u-boot am "$GITHUB_WORKSPACE/$UBOOT_ROLLBACK_PATCH_SRC"' "$WF"
  grep -qF 'git -C u-boot apply --check "$GITHUB_WORKSPACE/$UBOOT_ROLLBACK_PATCH_SRC"' "$WF"
  grep -q '^          CONFIG_CMD_YUBIOS_ROLLBACK=y$' "$WF"
  grep -q '^          CONFIG_YUBIOS_FW_SVN=0$' "$WF"
  grep -qF 'echo YUBIOS_TPM_OK; yubios_rollback check; setenv yubios_esp none;' "$WF"
  # QEMU keeps the plain command (0004 is applied on Rockchip boards only)
  grep -qF 'CONFIG_BOOTCOMMAND="tpm2 init && tpm2 startup TPM2_SU_CLEAR && tpm2 self_test full && echo YUBIOS_TPM_OK; bootefi bootmgr"' "$WF"
  grep -qF "grep -qx 'CONFIG_CMD_YUBIOS_ROLLBACK=y' u-boot/.config" "$WF"
  grep -qF 'do_yubios_rollback$' "$WF"
  grep -q '^      rollback_otp_fuse_unlock:$' "$WF"
  grep -A4 '^      rollback_otp_fuse_unlock:$' "$WF" | grep -qx '        default: false'
  [ "$(grep -c 'CFG_YUBIOS_RK_ROLLBACK_FUSE_UNLOCK="${ROLLBACK_FUSE_UNLOCK_CFG:-n}"' "$WF")" -eq 2 ]
  [ "$(grep -c '^              CFG_YUBIOS_RK3399_SEFUSE_PTA=y$' "$WF")" -eq 2 ]
  [ "$(grep -c '^              CFG_YUBIOS_RK3399_ROLLBACK_RPMB=y$' "$WF")" -eq 2 ]
  grep -qF "grep -Eq '^#define CFG_YUBIOS_RK_ROLLBACK 1'" "$WF"
  grep -qF "' [tT] yubios_rollback'" "$WF"
  grep -qF "!inputs.rollback_otp_fuse_unlock" "$WF"
  refute grep -q 'OP-TEE fuses a random HUK into OTP on the first boot of rk3588' "$WF"
  # nothing turns an OTP or RPMB key write on by default
  refute grep -Eq '^ +CFG_(RPMB_WRITE_KEY|RPMB_TESTKEY|YUBIOS_RK_ROLLBACK_FUSE_UNLOCK)=y' "$WF"
  grep -A4 '^      burn_otp_fuses:$' "$WF" | grep -qx '        default: false'
  if python3 -c 'import yaml' 2>/dev/null; then
    python3 -c 'import sys, yaml; yaml.safe_load(open(sys.argv[1]))' "$WF"
  fi
}

@test "policy step: rollback_otp_fuse_unlock arms only rk3588 and marks the build ceremony-only" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  script="$BATS_TEST_TMPDIR/policy.sh"
  extract_step "Resolve RPMB key and fTPM NV policy" > "$script"
  envf="$BATS_TEST_TMPDIR/github_env"
  for flavor in rk3588 rk3399; do
    : > "$envf"
    run env OPTEE_FLAVOR="$flavor" BUILD_KIND=rockchip FTPM_NV_INPUT=volatile RPMB_WRITE_KEY_CID_INPUT="" \
      ROLLBACK_OTP_TARGET_INPUT=0 GITHUB_ENV="$envf" bash "$script"
    [ "$status" -eq 0 ]
    grep -qx 'ROLLBACK_FUSE_UNLOCK_CFG=n' "$envf"
    grep -qx 'RPMB_CEREMONY_ONLY=false' "$envf"
  done
  : > "$envf"
  run env OPTEE_FLAVOR=rk3588 BUILD_KIND=rockchip FTPM_NV_INPUT=volatile RPMB_WRITE_KEY_CID_INPUT="" \
    ROLLBACK_OTP_TARGET_INPUT=0 ROLLBACK_OTP_FUSE_UNLOCK_INPUT=true GITHUB_ENV="$envf" bash "$script"
  [ "$status" -eq 0 ]
  grep -qx 'ROLLBACK_FUSE_UNLOCK_CFG=y' "$envf"
  grep -qx 'RPMB_CEREMONY_ONLY=true' "$envf"
  grep -qx 'ROLLBACK_OTP_SIMULATION=y' "$envf"
  [[ "$output" == *"Nothing is fused by the build"* ]]
  : > "$envf"
  run env OPTEE_FLAVOR=rk3399 BUILD_KIND=rockchip FTPM_NV_INPUT=volatile RPMB_WRITE_KEY_CID_INPUT="" \
    ROLLBACK_OTP_TARGET_INPUT=0 ROLLBACK_OTP_FUSE_UNLOCK_INPUT=true GITHUB_ENV="$envf" bash "$script"
  [ "$status" -eq 0 ]
  grep -qx 'ROLLBACK_FUSE_UNLOCK_CFG=n' "$envf"
}

@test "conf.h guard: fuse-arm define outside its build fails; rk3588 needs the rollback PTA linked" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  script="$BATS_TEST_TMPDIR/confh.sh"
  out="$BATS_TEST_TMPDIR/optee_os/out/arm-plat-rockchip"
  extract_step "Assert OP-TEE RPMB key policy in generated conf.h" > "$script"
  mkdir -p "$out/core" "$out/include/generated" "$BATS_TEST_TMPDIR/bin"
  : > "$out/core/tee.elf"
  printf '%s\n' '/* CFG_RPMB_TESTKEY is not set */' '/* CFG_RPMB_WRITE_KEY is not set */' '#define CFG_YUBIOS_RK_ROLLBACK_FUSE_UNLOCK 1' > "$out/include/generated/conf.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3399 GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -ne 0 ]
  [[ "$output" == *"outside the attended fuse-arm build"* ]]
  # OPTEE_OS_REF 54fbb77d carries the SeFuse PTA: an rk3399 tree without its ABI header fails closed
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3399 ROLLBACK_FUSE_UNLOCK_CFG=y GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -ne 0 ]
  [[ "$output" == *"predates Wave 3"* ]]
  refute grep -qF 'RK3399 SeFuse PTA pending' "$WF"
  # rk3588 without CFG_YUBIOS_RK_ROLLBACK 1 is refused
  printf '%s\n' '/* CFG_RPMB_TESTKEY is not set */' '/* CFG_RPMB_WRITE_KEY is not set */' '#define CFG_YUBIOS_RK_ROLLBACK_SIMULATION 1' '#define CFG_YUBIOS_RK_ROLLBACK_TARGET 0' > "$out/include/generated/conf.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3588 GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -ne 0 ]
  [[ "$output" == *"CFG_YUBIOS_RK_ROLLBACK is off"* ]]
  # with the define and a linked PTA (stub nm + PTA name string) it passes
  echo '#define CFG_YUBIOS_RK_ROLLBACK 1' >> "$out/include/generated/conf.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3588 GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -ne 0 ]
  [[ "$output" == *"CFG_YUBIOS_ROLLBACK_PTA is off"* ]]
  echo '#define CFG_YUBIOS_ROLLBACK_PTA 1' >> "$out/include/generated/conf.h"
  printf '#!/bin/sh\necho "0000000000001234 t yubios_rollback_init"\n' > "$BATS_TEST_TMPDIR/bin/stubnm"
  chmod +x "$BATS_TEST_TMPDIR/bin/stubnm"
  printf 'xx yubios.rollback.pta xx' > "$out/core/tee.elf"
  run env PATH="$BATS_TEST_TMPDIR/bin:$PATH" AARCH64_PREFIX=stub TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3588 GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -eq 0 ]
  [[ "$output" == *"OP-TEE RPMB policy OK"* ]]
  # the UUID only in plat-rockchip (the pre-54fbb77d arming spot) does not count
  mkdir -p "$BATS_TEST_TMPDIR/optee_os/core/arch/arm/plat-rockchip" "$BATS_TEST_TMPDIR/optee_os/lib/libutee/include"
  echo '#define PTA_YUBIOS_RK3399_SEFUSE_UUID { 0x7a4e2b91, 0x5c38 }' > "$BATS_TEST_TMPDIR/optee_os/core/arch/arm/plat-rockchip/rk3399_sefuse_pta.c"
  printf '%s\n' '/* CFG_RPMB_TESTKEY is not set */' '/* CFG_RPMB_WRITE_KEY is not set */' > "$out/include/generated/conf.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3399 GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -ne 0 ]
  [[ "$output" == *"predates Wave 3"* ]]
  # optee_os@54fbb77d layout: the UUID sits in lib/libutee/include/pta_yubios_rk3399_sefuse.h
  echo '#define PTA_YUBIOS_RK3399_SEFUSE_UUID { 0x7a4e2b91, 0x5c38 }' > "$BATS_TEST_TMPDIR/optee_os/lib/libutee/include/pta_yubios_rk3399_sefuse.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3399 GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -ne 0 ]
  [[ "$output" == *"CFG_YUBIOS_RK3399_SEFUSE_PTA is off"* ]]
  printf '%s\n' '/* CFG_RPMB_TESTKEY is not set */' '/* CFG_RPMB_WRITE_KEY is not set */' '#define CFG_YUBIOS_RK3399_SEFUSE_PTA 1' '#define CFG_YUBIOS_RK3399_ROLLBACK_RPMB 1' > "$out/include/generated/conf.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3399 GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -ne 0 ]
  [[ "$output" == *"CFG_YUBIOS_ROLLBACK_PTA is off"* ]]
  echo '#define CFG_YUBIOS_ROLLBACK_PTA 1' >> "$out/include/generated/conf.h"
  # SeFuse symbol only: the RPMB rollback PTA must be linked too
  printf '#!/bin/sh\necho "0000000000005678 T rk3399_sefuse_read"\n' > "$BATS_TEST_TMPDIR/bin/stubnm"
  printf 'xx yubios.rk3399.sefuse.pta yubios.rollback.pta xx' > "$out/core/tee.elf"
  run env PATH="$BATS_TEST_TMPDIR/bin:$PATH" AARCH64_PREFIX=stub TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3399 GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -ne 0 ]
  [[ "$output" == *"no yubios_rollback symbol"* ]]
  printf '#!/bin/sh\necho "0000000000005678 T rk3399_sefuse_read"\necho "0000000000001234 t yubios_rollback_init"\n' > "$BATS_TEST_TMPDIR/bin/stubnm"
  run env PATH="$BATS_TEST_TMPDIR/bin:$PATH" AARCH64_PREFIX=stub TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3399 GITHUB_WORKSPACE="$BATS_TEST_TMPDIR" bash "$script"
  [ "$status" -eq 0 ]
  [[ "$output" == *"OP-TEE RPMB policy OK"* ]]
}
