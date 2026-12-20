#!/usr/bin/env bats
# OMN-45 / OMN-46 Lane 1 (no hardware, no root):
#   - firmware/u-boot/0003 rockchip_sdhci RK3399 divider patch and its pin in
#     ci_firmware-rk.yml
#   - ci_firmware-rk.yml RPMB key / fTPM NV policy (rk3399 refusals, explicit
#     CFG_RPMB_TESTKEY=n CFG_RPMB_WRITE_KEY=n, conf.h guard, manifest fields,
#     publish gate) and the SD-first yubiOS ESP BOOTCOMMAND
#   - usr/lib/yubiOS/rotpk-preflight.sh and enroll-rpmb.sh against mocked
#     sysfs/proc/dev fixtures and a recording mmc-utils stub
#   - yubiOS-rotpk-preflight.service shape
# shellcheck disable=SC2016

setup() {
  REPO_ROOT="$(cd -- "$BATS_TEST_DIRNAME/../.." && pwd -P)"
  WF="$REPO_ROOT/.github/workflows/ci_firmware-rk.yml"
  PATCH_REL="firmware/u-boot/0003-mmc-rockchip_sdhci-keep-sdhci-divider-on-rk3399.patch"
  PATCH="$REPO_ROOT/$PATCH_REL"
  PRE="$REPO_ROOT/usr/lib/yubiOS/rotpk-preflight.sh"
  ENR="$REPO_ROOT/usr/lib/yubiOS/enroll-rpmb.sh"
  UNIT="$REPO_ROOT/usr/lib/systemd/system/yubiOS-rotpk-preflight.service"
  VERIFY="$REPO_ROOT/scripts/verify-reproducible-firmware.py"
  S="$BATS_TEST_TMPDIR/sysroot"
  MMC_CALLS="$BATS_TEST_TMPDIR/mmc.calls"
  KMSG="$BATS_TEST_TMPDIR/kmsg"
  mkdir -p "$S/proc/device-tree" "$S/sys/firmware/efi/efivars" "$S/sys/block" "$S/dev" "$S/run/yubiOS"
  : > "$MMC_CALLS"
  : > "$KMSG"
  # Recording mmc-utils stub. MOCK_MMC_MODE: unprogrammed | programmed | broken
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
  export YUBIOS_PREFLIGHT_KMSG="$KMSG"
  export YUBIOS_PREFLIGHT_FW_MANIFEST="$BATS_TEST_TMPDIR/no-manifest"
}

# `! cmd` never trips errexit inside a bats test; refute does.
refute() {
  if "$@"; then
    return 1
  fi
}

# ── fixture helpers ────────────────────────────────────────────────────────
fake_soc() { # rockchip,<soc> board-compatible model
  printf '%s\0%s\0' "$2" "rockchip,$1" > "$S/proc/device-tree/compatible"
  printf '%s\0' "$3" > "$S/proc/device-tree/model"
}

fake_efivars() { # secureboot setupmode
  printf '%b' "\x06\x00\x00\x00\x0$1" > "$S/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
  printf '%b' "\x06\x00\x00\x00\x0$2" > "$S/sys/firmware/efi/efivars/SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c"
}

fake_tpm() { : > "$S/dev/tpm0"; : > "$S/dev/tpmrm0"; }

fake_emmc() { # mmcblkN cid name
  mkdir -p "$S/sys/block/$1/device"
  echo MMC > "$S/sys/block/$1/device/type"
  echo "$2" > "$S/sys/block/$1/device/cid"
  echo "$3" > "$S/sys/block/$1/device/name"
  : > "$S/dev/$1rpmb"
}

fake_mounts() { # usr-opts
  {
    echo "composefs / overlay ro,relatime 0 0"
    echo "/dev/mapper/usr /usr ext4 $1,relatime 0 0"
  } > "$S/proc/mounts"
}

rk3399_fixture() {
  fake_soc rk3399 pine64,rockpro64 "Pine64 RockPro64 v2.1"
  fake_efivars 1 0
  fake_tpm
  fake_emmc mmcblk2 45010044413430333201a60e5043c700 DA4032
  fake_mounts ro
  echo "BOOT_IMAGE=/vmlinuz root=UUID=x ro audit=1 lsm=landlock" > "$S/proc/cmdline"
  printf '%s  /usr/upper\n' "$(printf 'a%.0s' $(seq 64))" > "$S/run/yubiOS/usr-upper.sha256"
}

rk3588_no_emmc_fixture() {
  fake_soc rk3588 radxa,rock-5b "Radxa ROCK 5B"
  fake_efivars 1 0
  fake_tpm
  fake_mounts rw
  echo "BOOT_IMAGE=/vmlinuz root=UUID=x ro" > "$S/proc/cmdline"
}

extract_run_step() { # step-name-prefix -> prints the step's run: block, dedented
  python3 - "$WF" "$1" <<'PY'
import sys
lines = open(sys.argv[1]).read().splitlines()
prefix = sys.argv[2]
for i, line in enumerate(lines):
    if line.strip().startswith("- name: " + prefix):
        step_indent = len(line) - len(line.lstrip())
        j = i + 1
        while j < len(lines):
            cur = lines[j]
            if cur.strip() == "run: |":
                body_indent = len(cur) - len(cur.lstrip()) + 2
                out = []
                k = j + 1
                while k < len(lines):
                    l = lines[k]
                    if l.strip() and (len(l) - len(l.lstrip())) < body_indent:
                        break
                    out.append(l[body_indent:] if l.strip() else "")
                    k += 1
                print("\n".join(out))
                sys.exit(0)
            if cur.strip().startswith("- ") and (len(cur) - len(cur.lstrip())) <= step_indent:
                break
            j += 1
sys.exit(f"step not found: {prefix}")
PY
}

run_policy() { # flavor build_kind ftpm_nv cid
  local script="$BATS_TEST_TMPDIR/policy.sh"
  extract_run_step "Resolve RPMB key and fTPM NV policy" > "$script"
  POLICY_ENV="$BATS_TEST_TMPDIR/github_env"
  : > "$POLICY_ENV"
  run env OPTEE_FLAVOR="$1" BUILD_KIND="$2" FTPM_NV_INPUT="$3" \
    RPMB_WRITE_KEY_CID_INPUT="$4" GITHUB_ENV="$POLICY_ENV" bash "$script"
}

rockchip_bootcmd() {
  grep -o 'CONFIG_BOOTCOMMAND="tpm2 init[^"]*for d in 1 0 2[^"]*"' "$WF" | head -n 1 \
    | sed 's/^CONFIG_BOOTCOMMAND="//; s/"$//'
}

# Runs the Rockchip BOOTCOMMAND under bash with U-Boot command stubs. ESP
# content lives in $SIM_ROOT/mmc<dev>_<part>/<path>.
sim_bootcmd() {
  local cmd
  cmd="$(rockchip_bootcmd)"
  SIM_LOG="$BATS_TEST_TMPDIR/sim.log"
  : > "$SIM_LOG"
  run env SIM_ROOT="$BATS_TEST_TMPDIR/esp" SIM_LOG="$SIM_LOG" BOOTCMD="$cmd" bash -c '
    tpm2() { return 0; }
    setenv() { printf -v "$1" "%s" "${2:-}"; }
    efidebug() { echo "EFIDEBUG $*" >> "$SIM_LOG"; }
    bootefi() { echo "BOOTEFI $*" >> "$SIM_LOG"; }
    test() {
      if [ "$1" = "-e" ] && [ "$2" = "mmc" ]; then
        builtin test -e "$SIM_ROOT/mmc${3/:/_}$4"
        return
      fi
      builtin test "$@"
    }
    eval "$BOOTCMD"
  '
}

esp_files() { # dev:part path...
  local dp="${1/:/_}"
  shift
  local p
  for p in "$@"; do
    mkdir -p "$(dirname "$BATS_TEST_TMPDIR/esp/mmc$dp$p")"
    if [[ "$p" == */ ]]; then
      mkdir -p "$BATS_TEST_TMPDIR/esp/mmc$dp$p"
    else
      : > "$BATS_TEST_TMPDIR/esp/mmc$dp$p"
    fi
  done
}

# ── 0003 U-Boot patch ──────────────────────────────────────────────────────

@test "0003 patch exists beside 0001/0002 and its sha256 is pinned in ci_firmware-rk.yml" {
  [ -f "$PATCH" ]
  [ -f "$REPO_ROOT/firmware/u-boot/0002-rockpro64-pinetab2-add-optee-firmware-node.patch" ]
  pinned="$(sed -n 's/^ *RK_SDHCI_PATCH_SHA256: *\([0-9a-f]\{64\}\) *$/\1/p' "$WF")"
  [ -n "$pinned" ]
  [ "$(sha256sum "$PATCH" | cut -d' ' -f1)" = "$pinned" ]
  grep -q "RK_SDHCI_PATCH_SRC: $PATCH_REL" "$WF"
}

@test "0003 patch splits rk3399_sdhci_ops off arasan,sdhci-5.1 and gates DWCMSHC registers" {
  grep -q '^+static struct sdhci_ops rk3399_sdhci_ops = {' "$PATCH"
  grep -q '^+	bool is_dwcmshc = !device_is_compatible(dev, "arasan,sdhci-5.1");' "$PATCH"
  grep -q '^+	host->ops = is_dwcmshc ? &rockchip_sdhci_ops : &rk3399_sdhci_ops;' "$PATCH"
  grep -q '^-	if (!ret) {' "$PATCH"
  grep -q '^+	if (!ret && is_dwcmshc) {' "$PATCH"
  # The new ops table must not carry the divider-zeroing hooks.
  ops="$(sed -n '/^+static struct sdhci_ops rk3399_sdhci_ops = {/,/^+};/p' "$PATCH")"
  [ -n "$ops" ]
  refute grep -q 'set_clock' <<<"$ops"
  refute grep -q 'config_dll' <<<"$ops"
  # Only drivers/mmc/rockchip_sdhci.c is touched; shared sdhci.c is untouched.
  [ "$(grep -c '^diff --git' "$PATCH")" -eq 1 ]
  grep -q '^diff --git a/drivers/mmc/rockchip_sdhci.c b/drivers/mmc/rockchip_sdhci.c$' "$PATCH"
  grep -q '^From: yubiOS CI <ci@yubi-os.invalid>$' "$PATCH"
}

@test "ci_firmware-rk.yml applies 0003 to every Rockchip board with git am, fail closed" {
  run extract_run_step "Apply pinned rockchip_sdhci RK3399 divider patch"
  [ "$status" -eq 0 ]
  [[ "$output" == *'sha256sum --check --strict'* ]]
  [[ "$output" == *'git -C u-boot am --quiet "$GITHUB_WORKSPACE/$RK_SDHCI_PATCH_SRC"'* ]]
  [[ "$output" == *'merge-base --is-ancestor "$UBOOT_REF" HEAD'* ]]
  [[ "$output" == *'refusing to apply twice'* ]]
  grep -A1 -- '- name: Apply pinned rockchip_sdhci RK3399 divider patch' "$WF" \
    | grep -q "if: matrix.build_kind == 'rockchip'$"
}

# ── OP-TEE RPMB key / fTPM NV policy ───────────────────────────────────────

@test "both OP-TEE make calls pass explicit CFG_RPMB_TESTKEY=n CFG_RPMB_WRITE_KEY=n" {
  [ "$(grep -c 'rpmb_args=(CFG_RPMB_TESTKEY=n CFG_RPMB_WRITE_KEY=n)' "$WF")" -eq 2 ]
  [ "$(grep -c '"${rpmb_args\[@\]}" \\$' "$WF")" -eq 2 ]
  # Only the conf.h guard's error text may mention the forbidden value.
  refute grep -Eq 'CFG_RPMB_TESTKEY=y' <(grep -v '::error::' "$WF")
  run extract_run_step "Assert OP-TEE RPMB key policy in generated conf.h"
  [ "$status" -eq 0 ]
  [[ "$output" == *"#define CFG_RPMB_TESTKEY 1"* ]]
  [[ "$output" == *"#define CFG_RPMB_WRITE_KEY 1"* ]]
  [[ "$output" == *'"$OPTEE_FLAVOR" = "rk3399"'* ]]
}

@test "conf.h guard reads <out-dir>/include/generated/conf.h of TEE_BIN (run 49479479360)" {
  local script="$BATS_TEST_TMPDIR/confh.sh" out="$BATS_TEST_TMPDIR/optee_os/out/arm-plat-rockchip"
  extract_run_step "Assert OP-TEE RPMB key policy in generated conf.h" > "$script"
  # rk3568 has no flavor gate; rk3399 and rk3588 gates live in test-rollback-counter.bats.
  refute grep -qF "core/include/generated/conf.h" "$script"
  mkdir -p "$out/core" "$out/include/generated"
  : > "$out/core/tee.elf"
  # OP-TEE never writes core/include/generated/conf.h: a stray one there is ignored.
  mkdir -p "$out/core/include/generated"
  echo '#define CFG_RPMB_TESTKEY 1' > "$out/core/include/generated/conf.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3568 bash "$script"
  [ "$status" -ne 0 ]
  [[ "$output" == *"conf.h not found at $out/include/generated/conf.h"* ]]
  printf '%s\n' '/* CFG_RPMB_TESTKEY is not set */' '/* CFG_RPMB_WRITE_KEY is not set */' > "$out/include/generated/conf.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3568 bash "$script"
  [ "$status" -eq 0 ]
  [[ "$output" == *"OP-TEE RPMB policy OK"* ]]
  echo '#define CFG_RPMB_TESTKEY 1' >> "$out/include/generated/conf.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3568 bash "$script"
  [ "$status" -ne 0 ]
  sed -i '$d' "$out/include/generated/conf.h"
  echo '#define CFG_RPMB_WRITE_KEY 1' >> "$out/include/generated/conf.h"
  run env TEE_BIN="$out/core/tee.elf" OPTEE_FLAVOR=rk3588 RPMB_WRITE_KEY=n bash "$script"
  [ "$status" -ne 0 ]
  run env -u TEE_BIN OPTEE_FLAVOR=rk3588 bash "$script"
  [ "$status" -ne 0 ]
}

@test "policy step defaults to rpmb_write_key=n and volatile fTPM NV" {
  run_policy rk3399 rockchip "" ""
  [ "$status" -eq 0 ]
  grep -qx 'RPMB_WRITE_KEY=n' "$POLICY_ENV"
  grep -qx 'FTPM_NV=volatile' "$POLICY_ENV"
  grep -qx 'HUK_SOURCE=zero-stub' "$POLICY_ENV"
  grep -qx 'OTP_HUK_AUTOFUSE=no' "$POLICY_ENV"
  grep -qx 'RPMB_CEREMONY_ONLY=false' "$POLICY_ENV"
}

@test "policy step refuses rpmb_write_key_cid on rk3399" {
  run_policy rk3399 rockchip volatile 45010044413430333201a60e5043c700
  [ "$status" -ne 0 ]
  [[ "$output" == *"RPMB key programming refused"* ]]
  refute grep -q 'RPMB_WRITE_KEY=y' "$POLICY_ENV"
}

@test "policy step refuses ftpm_nv=rpmb on rk3399" {
  run_policy rk3399 rockchip rpmb ""
  [ "$status" -ne 0 ]
  [[ "$output" == *"fTPM RPMB NV refused"* ]]
}

@test "policy step pins an upper-cased CID on rk3588 and marks the build ceremony-only" {
  run_policy rk3588 rockchip volatile 45010044413430333201a60e5043c700
  [ "$status" -eq 0 ]
  grep -qx 'RPMB_WRITE_KEY=y' "$POLICY_ENV"
  grep -qx 'RPMB_WRITE_KEY_CID=45010044413430333201A60E5043C700' "$POLICY_ENV"
  grep -qx 'HUK_SOURCE=otp-autoprovisioned' "$POLICY_ENV"
  grep -qx 'OTP_HUK_AUTOFUSE=no' "$POLICY_ENV"
  grep -qx 'RPMB_CEREMONY_ONLY=true' "$POLICY_ENV"
}

# ADR-038: no automatic OTP programming outside an attended ceremony build.
run_policy_otp() { # flavor huk_ceremony rollback_target rollback_commit
  local script="$BATS_TEST_TMPDIR/policy.sh"
  extract_run_step "Resolve RPMB key and fTPM NV policy" > "$script"
  POLICY_ENV="$BATS_TEST_TMPDIR/github_env"
  : > "$POLICY_ENV"
  run env OPTEE_FLAVOR="$1" BUILD_KIND=rockchip FTPM_NV_INPUT=volatile \
    RPMB_WRITE_KEY_CID_INPUT="" HUK_OTP_CEREMONY_INPUT="$2" \
    ROLLBACK_OTP_TARGET_INPUT="$3" ROLLBACK_OTP_COMMIT_INPUT="$4" \
    GITHUB_ENV="$POLICY_ENV" bash "$script"
}

@test "rk3588 defaults: HUK auto-fuse off, rollback read-only in simulation" {
  run_policy_otp rk3588 false 0 false
  [ "$status" -eq 0 ]
  grep -qx 'OTP_HUK_AUTOFUSE=no' "$POLICY_ENV"
  grep -qx 'HUK_AUTOFUSE_CFG=n' "$POLICY_ENV"
  grep -qx 'ROLLBACK_OTP_TARGET=0' "$POLICY_ENV"
  grep -qx 'ROLLBACK_OTP_SIMULATION=y' "$POLICY_ENV"
  grep -qx 'RPMB_CEREMONY_ONLY=false' "$POLICY_ENV"
  [ "$(grep -c 'CFG_YUBIOS_RK_HUK_AUTOFUSE="${HUK_AUTOFUSE_CFG:-n}"' "$WF")" -eq 2 ]
  [ "$(grep -c 'CFG_YUBIOS_RK_ROLLBACK_SIMULATION="${ROLLBACK_OTP_SIMULATION:-y}"' "$WF")" -eq 2 ]
}

@test "HUK and rollback ceremonies are rk3588-only, ceremony-only and simulate unless committed" {
  run_policy_otp rk3588 true 0 false
  grep -qx 'HUK_AUTOFUSE_CFG=y' "$POLICY_ENV"
  grep -qx 'RPMB_CEREMONY_ONLY=true' "$POLICY_ENV"
  run_policy_otp rk3588 false 5 false
  grep -qx 'ROLLBACK_OTP_TARGET=5' "$POLICY_ENV"
  grep -qx 'ROLLBACK_OTP_SIMULATION=y' "$POLICY_ENV"
  grep -qx 'RPMB_CEREMONY_ONLY=true' "$POLICY_ENV"
  run_policy_otp rk3588 false 5 true
  grep -qx 'ROLLBACK_OTP_SIMULATION=n' "$POLICY_ENV"
  run_policy_otp rk3399 true 5 true
  [ "$status" -eq 0 ]
  grep -qx 'HUK_AUTOFUSE_CFG=n' "$POLICY_ENV"
  grep -qx 'ROLLBACK_OTP_TARGET=0' "$POLICY_ENV"
  grep -qx 'ROLLBACK_OTP_SIMULATION=y' "$POLICY_ENV"
  run_policy_otp rk3588 false 65 false
  [ "$status" -ne 0 ]
  run_policy_otp rk3588 false '1;x' false
  [ "$status" -ne 0 ]
  grep -q "inputs.rpmb_write_key_cid == '' && !inputs.huk_otp_ceremony && inputs.rollback_otp_target == '0'" "$WF"
}

@test "policy step rejects malformed CIDs, including embedded newlines" {
  run_policy rk3588 rockchip volatile 4501004441343033
  [ "$status" -ne 0 ]
  run_policy rk3588 rockchip volatile "$(printf '45010044413430333201a60e5043c700\nX=1')"
  [ "$status" -ne 0 ]
  refute grep -q '^X=1' "$POLICY_ENV"
}

@test "policy step keeps the QEMU baseline volatile and key-write off" {
  run_policy "" qemu rpmb 45010044413430333201a60e5043c700
  [ "$status" -eq 0 ]
  grep -qx 'FTPM_NV=volatile' "$POLICY_ENV"
  grep -qx 'RPMB_WRITE_KEY=n' "$POLICY_ENV"
}

@test "dispatch inputs, fTPM wiring, manifest fields and publish gate" {
  grep -q '^      ftpm_nv:$' "$WF"
  grep -q '^      rpmb_write_key_cid:$' "$WF"
  grep -q "^        default: volatile$" "$WF"
  grep -q 'ftpm_args=(CFG_FTPM_VOLATILE_NV=n CFG_FTPM_TA_TEE_STORAGE_ID=TEE_STORAGE_PRIVATE_RPMB)' "$WF"
  refute grep -q '^            CFG_FTPM_VOLATILE_NV=y \\$' "$WF"
  for field in rpmb_write_key rpmb_write_key_cid rpmb_testkey ftpm_nv huk_source otp_huk_autofuse stmm_storage; do
    grep -q "echo \"${field}=" "$WF"
  done
  grep -q 'echo "rpmb_testkey=n"' "$WF"
  grep -q "if: github.event_name == 'workflow_dispatch' && inputs.Docker_push == true && inputs.rpmb_write_key_cid == ''" "$WF"
}

@test "board titles are Path B with Path A unproven" {
  refute grep -Eq 'board_title: .*(primary|secondary) Path A' "$WF"
  [ "$(grep -c 'board_title: .*Path B (measured+attested; Path A unproven)' "$WF")" -eq 9 ]
}

@test "step names containing colon-space are quoted" {
  run grep -En '^ *- name: [^"'"'"'].*: ' "$WF"
  [ "$status" -ne 0 ]
}

# ── SD-first yubiOS ESP BOOTCOMMAND ────────────────────────────────────────

@test "Rockchip BOOTCOMMAND checks mmc 1, 0, 2 for a yubiOS ESP before bootmgr" {
  cmd="$(rockchip_bootcmd)"
  [ -n "$cmd" ]
  [[ "$cmd" == *"for d in 1 0 2; do"* ]]
  [[ "$cmd" == *"test -e mmc \${d}:1 /EFI/BOOT/BOOTAA64.EFI"* ]]
  [[ "$cmd" == *"/EFI/yubiOS/secureboot/PK.auth"* ]]
  [[ "$cmd" == *"/EFI/yubiOS/KEY_STAGING"* ]]
  [[ "$cmd" == *"/EFI/Linux"* ]]
  [[ "$cmd" == *"efidebug boot add -b 1000 yubiOS mmc \${yubios_esp}:1 /EFI/BOOT/BOOTAA64.EFI && efidebug boot order 1000"* ]]
  [[ "$cmd" == *"; bootefi bootmgr" ]]
  [[ "$cmd" == "tpm2 init && tpm2 startup TPM2_SU_CLEAR && tpm2 self_test full && echo YUBIOS_TPM_OK; "* ]]
  # Hush structure balanced: 4 if/fi, 1 for/done.
  [ "$(grep -o '\bif\b' <<<"$cmd" | wc -l)" -eq 4 ]
  [ "$(grep -o '\bfi\b' <<<"$cmd" | wc -l)" -eq 4 ]
  [ "$(grep -o '\bdone\b' <<<"$cmd" | wc -l)" -eq 1 ]
  # QEMU keeps the plain bootmgr command; rockchip enables the shell pieces.
  grep -q 'CONFIG_BOOTCOMMAND="tpm2 init && tpm2 startup TPM2_SU_CLEAR && tpm2 self_test full && echo YUBIOS_TPM_OK; bootefi bootmgr"' "$WF"
  for sym in CONFIG_HUSH_PARSER=y CONFIG_FS_FAT=y CONFIG_FAT_WRITE=y CONFIG_FAT_RENAME=y CONFIG_CMD_FS_GENERIC=y CONFIG_CMD_EFIDEBUG=y; do
    grep -q "^          ${sym}$" "$WF"
  done
}

@test "U-Boot keeps FAT write + rename for systemd-boot boot counting and the build asserts them" {
  # efi_file_setinfo() renames loader entries (+3 to +2-1) only with FAT_WRITE + FAT_RENAME.
  frag="$(awk '/cat >> u-boot\/yubios_ftpm.config <<.EOF.$/ {f=1; next} f && /^          EOF$/ {exit} f' "$WF")"
  [[ "$frag" == *"CONFIG_FS_FAT=y"* ]]
  [[ "$frag" == *"CONFIG_FAT_WRITE=y"* ]]
  [[ "$frag" == *"CONFIG_FAT_RENAME=y"* ]]
  grep -q '^          CONFIG_EFI_LOADER=y$' "$WF"
  loop="$(grep -E '^ +for sym in CONFIG_HUSH_PARSER .*; do$' "$WF")"
  loop="${loop%; do}"
  [ "$(grep -cE '^ +for sym in CONFIG_HUSH_PARSER .*; do$' "$WF")" -eq 1 ]
  for sym in CONFIG_EFI_LOADER CONFIG_FS_FAT CONFIG_FAT_WRITE CONFIG_FAT_RENAME CONFIG_SUPPORT_EMMC_RPMB; do
    [[ " $loop " == *" $sym "* ]]
  done
  grep -qF 'grep -qx "${sym}=y" u-boot/.config || { echo "::error::${sym}=y missing from U-Boot .config"; exit 1; }' "$WF"
  if python3 -c 'import yaml' 2>/dev/null; then
    python3 -c 'import sys, yaml; yaml.safe_load(open(sys.argv[1]))' "$WF"
  fi
}

@test "BOOTCOMMAND prefers a CI-staged SD over a foreign eMMC ESP" {
  esp_files 0:1 /EFI/BOOT/BOOTAA64.EFI /EFI/ubuntu/grubaa64.efi
  esp_files 1:1 /EFI/BOOT/BOOTAA64.EFI /EFI/yubiOS/secureboot/PK.auth
  sim_bootcmd
  [ "$status" -eq 0 ]
  grep -qx 'EFIDEBUG boot add -b 1000 yubiOS mmc 1:1 /EFI/BOOT/BOOTAA64.EFI' "$SIM_LOG"
  grep -qx 'EFIDEBUG boot order 1000' "$SIM_LOG"
  [ "$(tail -n 1 "$SIM_LOG")" = "BOOTEFI bootmgr" ]
}

@test "BOOTCOMMAND accepts an owner-setup-mode SD (KEY_STAGING) and a UKI-only SD" {
  esp_files 1:1 /EFI/BOOT/BOOTAA64.EFI /EFI/yubiOS/KEY_STAGING/
  sim_bootcmd
  grep -qx 'EFIDEBUG boot add -b 1000 yubiOS mmc 1:1 /EFI/BOOT/BOOTAA64.EFI' "$SIM_LOG"
  rm -rf "$BATS_TEST_TMPDIR/esp"
  esp_files 1:1 /EFI/BOOT/BOOTAA64.EFI /EFI/Linux/
  sim_bootcmd
  grep -qx 'EFIDEBUG boot add -b 1000 yubiOS mmc 1:1 /EFI/BOOT/BOOTAA64.EFI' "$SIM_LOG"
}

@test "BOOTCOMMAND falls back to a yubiOS eMMC, and leaves a foreign-only board to bootmgr" {
  esp_files 0:1 /EFI/BOOT/BOOTAA64.EFI /EFI/yubiOS/secureboot/PK.auth
  esp_files 1:1 /EFI/BOOT/BOOTAA64.EFI
  sim_bootcmd
  grep -qx 'EFIDEBUG boot add -b 1000 yubiOS mmc 0:1 /EFI/BOOT/BOOTAA64.EFI' "$SIM_LOG"
  rm -rf "$BATS_TEST_TMPDIR/esp"
  esp_files 0:1 /EFI/BOOT/BOOTAA64.EFI /EFI/ubuntu/shimaa64.efi
  sim_bootcmd
  refute grep -q '^EFIDEBUG' "$SIM_LOG"
  [ "$(cat "$SIM_LOG")" = "BOOTEFI bootmgr" ]
}

# ── rotpk-preflight.sh ─────────────────────────────────────────────────────

@test "rotpk-preflight.sh and enroll-rpmb.sh are valid bash" {
  bash -n "$PRE"
  bash -n "$ENR"
}

@test "preflight --boot-summary on RK3399 with mmcblk2rpmb (key not programmed)" {
  rk3399_fixture
  MOCK_MMC_MODE=unprogrammed run "$PRE" --boot-summary
  [ "$status" -eq 0 ]
  [ "${#lines[@]}" -eq 1 ]
  [[ "${lines[0]}" == "[yubiOS] BETA_HW_PREFLIGHT soc=rk3399 "* ]]
  [[ "$output" == *" huk=zero-stub-no-rpmb-write "* ]]
  [[ "$output" == *" sb=1 setupmode=0 "* ]]
  [[ "$output" == *" tpm=tpm0+tpmrm0 "* ]]
  [[ "$output" == *" rpmb_devs=mmcblk2rpmb "* ]]
  [[ "$output" == *" rpmb_counter=key-not-programmed "* ]]
  [[ "$output" == *" usr_mount=ro "* ]]
  [[ "$output" == *" usr_upper=sha256:aaaaaaaaaaaaaaaa "* ]]
  [[ "$output" == *" audit=1" ]]
  grep -Fqx "<5>${lines[0]}" "$KMSG"
  # Read-only: the only mmc call was read-counter on the RPMB device.
  [ "$(cat "$MMC_CALLS")" = "rpmb read-counter $S/dev/mmcblk2rpmb" ]
}

@test "preflight reports a programmed RPMB counter and a missing mmc-utils" {
  rk3399_fixture
  MOCK_MMC_MODE=programmed run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_counter=key-programmed:counter=5 "* ]]
  YUBIOS_PREFLIGHT_MMC="$BATS_TEST_TMPDIR/does-not-exist" run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_counter=mmc-utils-missing "* ]]
  MOCK_MMC_MODE=broken run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_counter=error "* ]]
}

@test "preflight --json on RK3588 with no RPMB device and no eMMC host in the DT" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  rk3588_no_emmc_fixture
  run "$PRE" --json
  [ "$status" -eq 0 ]
  run python3 -c '
import json, sys
d = json.loads(sys.stdin.read())
assert d["read_only"] is True
assert d["soc"] == "rk3588", d
assert d["huk_class"] == "otp-huk", d
assert d["rotpk_path"].startswith("otp-rsa-hash-capable"), d
assert d["rpmb"] == [] and d["rpmb_devs"] == "none" and d["rpmb_counter"] == "no-rpmb-device", d
assert d["emmc_status"] == "not-described" and d["emmc_host"] == "fe2e0000", d
assert d["counter_backend"] == "rk3588-otp" and d["counter_state"] == "otp-not-visible", d
assert d["counter_capacity"] == 64 and d["counter_writes_allowed"] is False, d
assert d["rpmb_key_programming_allowed"] is True, d
assert d["secure_boot"] == "1" and d["setup_mode"] == "0", d
assert d["tpm"] == "tpm0+tpmrm0", d
assert d["usr_mount"] == "rw" and d["usr_mount_source"] == "/usr", d
assert d["usr_upper_sha256"] == "absent", d
assert d["audit"] == "unset", d
' <<<"$output"
  [ "$status" -eq 0 ]
  [ ! -s "$MMC_CALLS" ]
}

@test "preflight --json on RK3399 lists the RPMB device and forbids key programming" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  rk3399_fixture
  MOCK_MMC_MODE=unprogrammed run "$PRE" --json
  [ "$status" -eq 0 ]
  run python3 -c '
import json, sys
d = json.loads(sys.stdin.read())
assert d["rpmb"] == [{"device": "mmcblk2rpmb", "counter_state": "key-not-programmed"}], d
assert d["rpmb_key_programming_allowed"] is False, d
assert d["huk_class"] == "zero-stub-no-rpmb-write", d
' <<<"$output"
  [ "$status" -eq 0 ]
}

@test "preflight reads RPMB/fTPM fields from a firmware manifest and degrades without DT" {
  rk3399_fixture
  printf 'board=rockpro64-rk3399\nrpmb_write_key=n\nftpm_nv=volatile\nhuk_source=zero-stub\n' > "$BATS_TEST_TMPDIR/BUILD-MANIFEST.txt"
  YUBIOS_PREFLIGHT_FW_MANIFEST="$BATS_TEST_TMPDIR/BUILD-MANIFEST.txt" run "$PRE"
  [ "$status" -eq 0 ]
  [[ "$output" == *"rpmb_write_key=n ftpm_nv=volatile huk_source=zero-stub"* ]]
  [[ "$output" == *"RPMB key programming is refused"* ]]
  rm -f "$S/proc/device-tree/compatible"
  run "$PRE" --boot-summary
  [[ "$output" == *"soc=none huk=unknown "* ]]
  run "$PRE" --bogus
  [ "$status" -eq 2 ]
}

@test "preflight and enroll-rpmb never invoke an RPMB write or fuse path" {
  for f in "$PRE" "$ENR"; do
    code="$(grep -v '^[[:space:]]*#' "$f")"
    refute grep -Eq 'write-key|write-block|rpmb write|BURN_HASH|LOCKDOWN|rk_secure_boot|tee-supplicant|dd if=' <<<"$code"
  done
  grep -q 'local -a cmd=("$mmc_bin" rpmb read-counter "$dev")' "$PRE"
}

# ── enroll-rpmb.sh ─────────────────────────────────────────────────────────

@test "enroll-rpmb refuses RK3399 before touching the eMMC" {
  rk3399_fixture
  run "$ENR"
  [ "$status" -eq 3 ]
  [[ "$output" == *"REFUSED: RPMB key programming is not allowed on RK3399"* ]]
  [[ "$output" == *"16 zero bytes"* ]]
  run "$ENR" --confirm-cid 45010044413430333201A60E5043C700
  [ "$status" -eq 3 ]
  [ ! -s "$MMC_CALLS" ]
}

@test "enroll-rpmb refuses an unknown SoC and reports no enumerated eMMC on ROCK 5B" {
  printf 'acme,board\0' > "$S/proc/device-tree/compatible"
  run "$ENR"
  [ "$status" -eq 3 ]
  rk3588_no_emmc_fixture
  run "$ENR"
  [ "$status" -eq 4 ]
  [[ "$output" == *"no eMMC card enumerated"* ]]
}

@test "enroll-rpmb on RK3566 prints the CID, counter state and the ceremony dispatch" {
  fake_soc rk3566 pine64,pinetab2 "Pine64 PineTab2"
  fake_emmc mmcblk0 15010042474e443452059b1cf4d4c400 BGND4R
  MOCK_MMC_MODE=unprogrammed run "$ENR"
  [ "$status" -eq 0 ]
  [[ "$output" == *"CID             15010042474E443452059B1CF4D4C400"* ]]
  [[ "$output" == *"RPMB state      key-not-programmed"* ]]
  [[ "$output" == *"gh workflow run ci_firmware-rk.yml -R yubi-OS/yubiOS -f rpmb_write_key_cid=15010042474E443452059B1CF4D4C400 -f Docker_push=false"* ]]
  [ "$(sort -u "$MMC_CALLS")" = "rpmb read-counter $S/dev/mmcblk0rpmb" ]
}

@test "enroll-rpmb --confirm-cid verifies the CID and the unprogrammed key" {
  fake_soc rk3566 pine64,pinetab2 "Pine64 PineTab2"
  fake_emmc mmcblk0 15010042474e443452059b1cf4d4c400 BGND4R
  MOCK_MMC_MODE=unprogrammed run "$ENR" --confirm-cid 15010042474e443452059b1cf4d4c400
  [ "$status" -eq 0 ]
  [[ "$output" == *"CID 15010042474E443452059B1CF4D4C400 CONFIRMED on mmcblk0"* ]]
  [[ "$output" == *"IRREVERSIBLE"* ]]
  MOCK_MMC_MODE=unprogrammed run "$ENR" --confirm-cid 00000000000000000000000000000000
  [ "$status" -eq 5 ]
  MOCK_MMC_MODE=programmed run "$ENR" --confirm-cid 15010042474E443452059B1CF4D4C400
  [ "$status" -eq 5 ]
  [[ "$output" == *"already has an RPMB key"* ]]
  run "$ENR" --confirm-cid nothex
  [ "$status" -eq 2 ]
  refute grep -qv '^rpmb read-counter ' "$MMC_CALLS"
}

# ── unit file and reproducibility guard ────────────────────────────────────

@test "yubiOS-rotpk-preflight.service is a late oneshot that prints to the console" {
  [ -f "$UNIT" ]
  mode="$(stat -c '%a' "$UNIT")"
  [ $(( 8#$mode & 8#022 )) -eq 0 ]
  grep -qx 'Type=oneshot' "$UNIT"
  grep -qx 'After=multi-user.target' "$UNIT"
  grep -qx 'ExecStart=/usr/lib/yubiOS/rotpk-preflight.sh --boot-summary' "$UNIT"
  grep -qx 'StandardOutput=journal+console' "$UNIT"
  grep -qx 'WantedBy=multi-user.target' "$UNIT"
  refute grep -Eq '^(Before|After|Requires|Wants|RequiredBy|WantedBy)=.*(gdm|display-manager)' "$UNIT"
  refute grep -Eq '^(PrivateDevices|ProtectKernelLogs)=yes' "$UNIT"
}

@test "firmware proof refuses manifests with an unsafe RPMB policy" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  run python3 - "$VERIFY" <<'PY'
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("vrf", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
ok = {"rpmb_testkey": "n", "rpmb_write_key": "n", "ftpm_nv": "volatile", "huk_source": "zero-stub"}
assert mod.rpmb_policy_errors("rockpro64-rk3399", ok, "primary") == []
assert mod.rpmb_policy_errors("rockpro64-rk3399", {}, "primary") == []
assert mod.rpmb_policy_errors("rockpro64-rk3399", dict(ok, rpmb_write_key="y"), "primary")
assert mod.rpmb_policy_errors("rockpro64-rk3399", dict(ok, ftpm_nv="rpmb"), "primary")
assert mod.rpmb_policy_errors("rock5b-rk3588", {"rpmb_testkey": "y"}, "primary")
assert mod.rpmb_policy_errors("rock5b-rk3588", {"rpmb_write_key": "y", "huk_source": "otp-autoprovisioned"}, "primary") == []
PY
  [ "$status" -eq 0 ]
}

# ── rpmb_policy= (why the RPMB key is or is not programmed) ─────────────────
@test "preflight explains RK3399 key-not-programmed as policy, not a fault" {
  rk3399_fixture
  MOCK_MMC_MODE=unprogrammed run "$PRE" --boot-summary
  [ "$status" -eq 0 ]
  [[ "$output" == *" rpmb_counter=key-not-programmed rpmb_policy=refused-zero-huk "* ]]
  [[ "$output" == *" audit=1" ]]
  # a programmed counter on a zero-stub HUK SoC is still the refused policy
  MOCK_MMC_MODE=programmed run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_policy=refused-zero-huk "* ]]
}

@test "preflight reports rpmb_policy=no-rpmb-device when no eMMC host is described" {
  rk3588_no_emmc_fixture
  run "$PRE" --boot-summary
  [ "$status" -eq 0 ]
  [[ "$output" == *" rpmb_devs=none rpmb_counter=no-rpmb-device rpmb_policy=no-rpmb-device emmc_status=not-described "* ]]
  [[ "$output" == *" audit=unset" ]]
}

@test "preflight rpmb_policy on an OTP-HUK SoC: ceremony-pending, provisioned, unknown" {
  fake_soc rk3588 radxa,rock-5b "Radxa ROCK 5B"
  fake_efivars 1 0
  fake_tpm
  fake_emmc mmcblk0 15010042474e443452059b1cf4d4c400 BJTD4R
  fake_mounts ro
  echo "BOOT_IMAGE=/vmlinuz root=UUID=x ro audit=1" > "$S/proc/cmdline"
  MOCK_MMC_MODE=unprogrammed run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_counter=key-not-programmed rpmb_policy=ceremony-pending "* ]]
  MOCK_MMC_MODE=programmed run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_counter=key-programmed:counter=5 rpmb_policy=provisioned "* ]]
  MOCK_MMC_MODE=broken run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_counter=error rpmb_policy=unknown "* ]]
  YUBIOS_PREFLIGHT_MMC="$BATS_TEST_TMPDIR/does-not-exist" run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_counter=mmc-utils-missing rpmb_policy=unknown "* ]]
  # mixed states across two RPMB devices are never reported as provisioned
  fake_emmc mmcblk1 15010042474e443452059b1cf4d4c401 BJTD4S
  cat > "$BATS_TEST_TMPDIR/mmc-mixed" <<'MIX'
#!/usr/bin/env bash
case "$3" in
  *mmcblk0rpmb) echo "Counter value: 0x00000002"; exit 0 ;;
  *) echo "RPMB operation failed, retcode 0x0007"; exit 1 ;;
esac
MIX
  chmod +x "$BATS_TEST_TMPDIR/mmc-mixed"
  YUBIOS_PREFLIGHT_MMC="$BATS_TEST_TMPDIR/mmc-mixed" run "$PRE" --boot-summary
  [[ "$output" == *" rpmb_policy=unknown "* ]]
}

@test "preflight keeps audit= the last BETA_HW_PREFLIGHT field and places rpmb_policy after rpmb_counter" {
  rk3399_fixture
  MOCK_MMC_MODE=unprogrammed run "$PRE" --boot-summary
  [ "$status" -eq 0 ]
  [[ "${lines[0]}" =~ ^\[yubiOS\]\ BETA_HW_PREFLIGHT\ soc=[^\ ]+\ huk=[^\ ]+\ sb=[^\ ]+\ setupmode=[^\ ]+\ tpm=[^\ ]+\ rpmb_devs=[^\ ]+\ rpmb_counter=[^\ ]+\ rpmb_policy=(refused-zero-huk|ceremony-pending|provisioned|emmc-unreachable|no-rpmb-device|unknown)\ emmc_status=[^\ ]+\ counter_backend=[^\ ]+\ counter_state=[^\ ]+\ usr_mount=[^\ ]+\ usr_upper=[^\ ]+\ audit=[^\ ]+$ ]]
  grep -Fqx "<5>${lines[0]}" "$KMSG"
}

@test "preflight --json and the human report carry rpmb_policy" {
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  rk3399_fixture
  MOCK_MMC_MODE=unprogrammed run "$PRE" --json
  [ "$status" -eq 0 ]
  run python3 -c '
import json, sys
d = json.loads(sys.stdin.read())
assert d["rpmb_policy"] == "refused-zero-huk", d
assert d["huk_class_source"] == "soc-table", d
assert d["rpmb_key_programming_allowed"] is False, d
' <<<"$output"
  [ "$status" -eq 0 ]
  rm -f "$S/dev/mmcblk2rpmb"
  rk3588_no_emmc_fixture
  run "$PRE"
  [ "$status" -eq 0 ]
  [[ "$output" == *"RPMB policy         no-rpmb-device"* ]]
}
