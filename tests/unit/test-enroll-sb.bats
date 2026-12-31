#!/usr/bin/env bats
# Unit tests for usr/lib/yubiOS/enroll-sb.sh (OMN-171, ADR-002 PIV slot 9a).
# Run from the repo root or from / inside the image: bats tests/unit/test-enroll-sb.bats
# shellcheck disable=SC2016  # single-quoted stub bodies and grep patterns are literal by design
# Hermetic: every hardware/firmware tool is a PATH stub, efivarfs is a temp dir,
# and KEYDIR/ENROLLED_MARK/ESP live under $BATS_TEST_TMPDIR. No root, no U2F/HSM.

bats_require_minimum_version 1.5.0

resolve() {
  # Prefer the checkout (cwd = repo root), fall back to the image path (cwd = /).
  if [ -f "$1" ]; then
    printf '%s/%s\n' "$(pwd -P)" "$1"
  else
    printf '/%s\n' "$1"
  fi
}

setup() {
  SB_SH="$(resolve usr/lib/yubiOS/enroll-sb.sh)"
  WRAPPER_SH="$(resolve usr/lib/yubiOS/enroll-sb-wrapper.sh)"
  export YUBIOS_LIB_SH
  YUBIOS_LIB_SH="$(resolve usr/lib/yubiOS/lib.sh)"

  W="$BATS_TEST_TMPDIR"
  export YUBIOS_SB_KEYDIR="$W/keys"
  export YUBIOS_SB_ENROLLED_MARK="$W/state/.sb-enrolled"
  export YUBIOS_EFIVARS="$W/efivars"
  export YUBIOS_ESP="$W/esp"
  export YUBIOS_PKCS11_LIB="$W/libykcs11.so"
  export STUB_LOG="$W/calls.log"
  # Never pick up the image's real systemd-boot drivers when run from / inside the image.
  export YUBIOS_SDBOOT_DRIVERS_DIR="$W/sdboot-drivers"
  export YUBIOS_IMA_DIR="$W/ima"
  # OMN-208: keep milestones off the host kernel log; the legacy call-count tests
  # below assert exactly the three enrollment writes, so the replay self-test is
  # opted into per test (YUBIOS_SB_REPLAY_TEST=1). The structural lockdown check
  # (efivars == owner ESLs, no PK_null leftovers, no *.key) always runs.
  export YUBIOS_NO_KMSG=1
  export YUBIOS_SB_REPLAY_TEST=0
  export YUBIOS_RUN_DIR="$W/run"
  export YUBIOS_VERIFY_SB_SH
  YUBIOS_VERIFY_SB_SH="$(resolve usr/lib/yubiOS/verify-sb-lockdown.sh)"
  SETUPMODE_FILE="$YUBIOS_EFIVARS/SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c"
  export SETUPMODE_FILE
  mkdir -p "$W/bin" "$W/state" "$YUBIOS_EFIVARS" "$YUBIOS_ESP/EFI"
  : > "$STUB_LOG"
  set_setup_mode 1
  write_stubs
  export PATH="$W/bin:$PATH"
}

# efivarfs layout: 4-byte attribute header, then the data byte.
set_setup_mode() {
  if [ "$1" = 1 ]; then
    printf '\007\000\000\000\001' > "$SETUPMODE_FILE"
  else
    printf '\007\000\000\000\000' > "$SETUPMODE_FILE"
  fi
}

stub() {
  printf '#!/bin/bash\necho "%s $*" >> "$STUB_LOG"\n%s\n' "$1" "$2" > "$W/bin/$1"
  chmod +x "$W/bin/$1"
}

write_stubs() {
  # ykman piv keys export 9a <out>
  stub ykman '[ -n "${STUB_YKMAN_FAIL:-}" ] && exit 1
[ "$1 $2 $3 $4" = "piv keys export 9a" ] || exit 3
echo "PUBKEY" > "$5"'
  # openssl: pkey reports key size; req/smime/x509 write their -out file.
  stub openssl 'if [ "$1" = pkey ]; then echo "Public-Key: (${STUB_KEY_BITS:-2048} bit)"; exit 0; fi
out=""; prev=""
for a in "$@"; do [ "$prev" = "-out" ] && out="$a"; prev="$a"; done
[ -n "$out" ] && echo "openssl-$1" > "$out"
exit 0'
  stub cert-to-efi-sig-list 'echo esl > "${!#}"'
  stub sign-efi-sig-list 'echo sig > "${!#}"'
  # Firmware model (OMN-208). Setup Mode accepts every write and stores the ESL
  # next to the .auth as the efivar data (4-byte header + ESL); the PK write leaves
  # Setup Mode. User Mode accepts only the Boot-1 CI PK_null.auth while the CI PK is
  # still installed (no owner PK yet) and an owner-signed PK_owner_null.auth; any
  # other write is rejected unless STUB_ACCEPT_REPLAY=1 (a broken firmware).
  stub efi-updatevar '[ -n "${STUB_UPDATEVAR_FAIL:-}" ] && exit 1
f=""; prev=""
for a in "$@"; do [ "$prev" = -f ] && f="$a"; prev="$a"; done
var="${!#}"
case "$var" in db|dbx) guid=d719b2cb-3d3a-4596-a3bc-dad00e67656f ;; *) guid=8be4df61-93ca-11d2-aa0d-00e098032b8c ;; esac
efile="$YUBIOS_EFIVARS/$var-$guid"
owner="$YUBIOS_EFIVARS/.stub-owner-pk"
sm="$(od -An -t u1 -j4 -N1 "$SETUPMODE_FILE" | tr -d " ")"
clear_pk() { rm -f "$efile" "$owner"; printf "\007\000\000\000\001" > "$SETUPMODE_FILE"; }
store() { { printf "\047\000\000\000"; cat "${f%.auth}.esl" 2>/dev/null; } > "$efile"; }
if [ "$sm" != 1 ]; then
  case "$var:$f" in
    PK:*PK_null.auth) [ ! -e "$owner" ] && { clear_pk; exit 0; } ;;
    PK:*PK_owner_null.auth) [ -e "$owner" ] && { clear_pk; exit 0; } ;;
  esac
  [ -n "${STUB_ACCEPT_REPLAY:-}" ] || exit 1
  case "$f" in *PK_null.auth|*PK_owner_null.auth) clear_pk; exit 0 ;; esac
  store
  exit 0
fi
store
if [ "$var" = PK ] && [ -z "${STUB_PK_NO_FLIP:-}" ]; then
  : > "$owner"
  printf "\007\000\000\000\000" > "$SETUPMODE_FILE"
fi
exit 0'
  stub efi-readvar 'echo "Variable $2, length 1000"'
  stub systemd-sbsign 'out=""; prev=""
for a in "$@"; do [ "$prev" = "--output" ] && out="$a"; prev="$a"; done
{ cat "${!#}"; echo SIGNED; } > "$out"'
  stub sbverify '[ -n "${STUB_SBVERIFY_FAIL:-}" ] && exit 1
echo "Signature verification OK"'
}

make_esp_images() {
  mkdir -p "$YUBIOS_ESP/EFI/systemd" "$YUBIOS_ESP/EFI/BOOT" "$YUBIOS_ESP/EFI/Linux"
  echo loader > "$YUBIOS_ESP/EFI/systemd/systemd-bootaa64.efi"
  echo fallback > "$YUBIOS_ESP/EFI/BOOT/BOOTAA64.EFI"
  echo uki1 > "$YUBIOS_ESP/EFI/Linux/yubios-a.efi"
  echo uki2 > "$YUBIOS_ESP/EFI/Linux/yubios-b.efi"
}

make_db_crt() {
  mkdir -p "$YUBIOS_SB_KEYDIR"
  echo dbcert > "$YUBIOS_SB_KEYDIR/db.crt"
}

# ── static contract ───────────────────────────────────────────────────────

@test "enroll-sb.sh exists, is executable, and parses" {
  [ -x "$SB_SH" ]
  bash -n "$SB_SH"
}

@test "contract: PIV slot 9a key, pkcs11 id %01, RSA-2048 gate" {
  grep -q 'ykman piv keys export 9a' "$SB_SH"
  grep -q 'SB_KEY_URI="pkcs11:id=%01;type=private"' "$SB_SH"
  grep -q "grep -q '(2048 bit)'" "$SB_SH"
}

@test "contract: PK, KEK, db written with efi-updatevar and checked with efi-readvar" {
  grep -q 'efi-updatevar -f PK.auth PK' "$SB_SH"
  grep -q 'efi-updatevar -f KEK.auth KEK' "$SB_SH"
  grep -q 'efi-updatevar -f db.auth db' "$SB_SH"
  grep -q 'efi-readvar -v' "$SB_SH"
  grep -q 'SetupMode still 1 after PK write' "$SB_SH"
}

@test "contract: images signed with systemd-sbsign and verified with sbverify" {
  grep -q 'systemd-sbsign sign' "$SB_SH"
  grep -q 'private-key-source "provider:pkcs11"' "$SB_SH"
  grep -q 'sbverify --cert "$KEYDIR/db.crt"' "$SB_SH"
}

@test "contract: test overrides default to the production paths" {
  grep -qF 'source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"' "$SB_SH"
  grep -qF 'KEYDIR="${YUBIOS_SB_KEYDIR:-/var/lib/yubiOS/secureboot}"' "$SB_SH"
  grep -qF 'ENROLLED_MARK="${YUBIOS_SB_ENROLLED_MARK:-/var/lib/yubiOS/.sb-enrolled}"' "$SB_SH"
  grep -qF 'EFIVARS="${YUBIOS_EFIVARS:-/sys/firmware/efi/efivars}"' "$SB_SH"
}

@test "wrapper execs /usr/lib/yubiOS/enroll-sb.sh with all args" {
  [ -f "$WRAPPER_SH" ] || skip "enroll-sb-wrapper.sh not present"
  grep -qF 'exec /usr/lib/yubiOS/enroll-sb.sh "$@"' "$WRAPPER_SH"
}

# ── argument handling ─────────────────────────────────────────────────────

@test "invalid phase exits 2 with usage" {
  run "$SB_SH" bogus
  [ "$status" -eq 2 ]
  [[ "$output" == *"usage: enroll-sb.sh [enroll|resign|all]"* ]]
}

# ── enroll guards ─────────────────────────────────────────────────────────

@test "enroll refuses when SetupMode=0" {
  set_setup_mode 0
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"Not in setup mode (SetupMode=0). Refusing to write keys."* ]]
  run ! grep -q '^efi-updatevar' "$STUB_LOG"
  run ! grep -q '^ykman' "$STUB_LOG"
}

@test "enroll in SetupMode=0 clears initial PK via PK_null.auth then enrolls owner keys" {
  set_setup_mode 0
  mkdir -p "$YUBIOS_ESP/EFI/yubiOS/keys" "$YUBIOS_ESP/EFI/yubiOS/secureboot"
  echo nullauth > "$YUBIOS_ESP/EFI/yubiOS/keys/PK_null.auth"
  echo nullauth > "$YUBIOS_ESP/EFI/yubiOS/secureboot/PK_null.auth"
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  [[ "$output" == *"applying initial"* ]]
  [[ "$output" == *"Keys enrolled. Next: resign the loader and UKIs before any reboot."* ]]
  [ -f "$YUBIOS_SB_ENROLLED_MARK" ]
  [ ! -e "$YUBIOS_ESP/EFI/yubiOS/keys/PK_null.auth" ]
  [ ! -e "$YUBIOS_ESP/EFI/yubiOS/secureboot/PK_null.auth" ]
  [ "$(od -An -t u1 -j4 -N1 "$SETUPMODE_FILE" | tr -d ' ')" = 0 ]
}

@test "enroll refuses when SetupMode is unreadable" {
  rm -f "$SETUPMODE_FILE"
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"SetupMode not readable; is efivarfs mounted?"* ]]
  run ! grep -q '^efi-updatevar' "$STUB_LOG"
}

@test "enroll refuses when already enrolled" {
  touch "$YUBIOS_SB_ENROLLED_MARK"
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"Already enrolled"* ]]
  run ! grep -q '^efi-updatevar' "$STUB_LOG"
}

@test "enroll refuses when slot 9a has no key" {
  export STUB_YKMAN_FAIL=1
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"No key in PIV slot 9a"* ]]
  run ! grep -q '^efi-updatevar' "$STUB_LOG"
  [ ! -e "$YUBIOS_SB_ENROLLED_MARK" ]
}

@test "enroll refuses when slot 9a key is not RSA-2048" {
  export STUB_KEY_BITS=256
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"Slot 9a key is not RSA-2048. UEFI needs RSA."* ]]
  run ! grep -q '^efi-updatevar' "$STUB_LOG"
}

deferred_firmware() {
  stub uname 'echo x86_64'
  export STUB_PK_NO_FLIP=1
  SECUREBOOT_FILE="${SETUPMODE_FILE/SetupMode-/SecureBoot-}"
  printf '\006\000\000\000\000' > "$SECUREBOOT_FILE"
  export YUBIOS_SB_REPLAY_TEST=1
  export YUBIOS_UKI_SYNC_SH="$W/no-uki-sync"
}

@test "ARM enrollment still fails when SetupMode stays 1 after the PK write" {
  deferred_firmware
  stub uname 'echo aarch64'
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"SetupMode still 1 after PK write"* ]]
  [ ! -e "$YUBIOS_SB_ENROLLED_MARK" ]
}

@test "x86 vendor setup: verify owner variables, sign and verify the ESP, prove lockdown only after reboot" {
  deferred_firmware
  local f
  local -a images=(systemd/systemd-bootx64.efi BOOT/BOOTX64.EFI Linux/bootc/os.efi systemd/drivers/yubios-ima-mokvar-x64.efi)
  for f in "${images[@]}"; do
    mkdir -p "$YUBIOS_ESP/EFI/${f%/*}"
    echo original > "$YUBIOS_ESP/EFI/$f"
  done
  # Same no-argument invocation as step 1 of the wizard.
  run "$SB_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"SB_LOCKDOWN_PENDING "*"setupmode=1 secureboot=0 pk=owner kek=owner db=owner"*"replay=deferred"* ]]
  [[ "$output" != *"SB_LOCKDOWN_OK"* ]]
  [[ "$output" == *"SB_RESIGN_OK images=4"* ]]
  [ "$(grep -c '^efi-updatevar ' "$STUB_LOG")" = 3 ]
  [ "$(grep -c '^sbverify ' "$STUB_LOG")" = 4 ]
  for f in "${images[@]}"; do grep -qx SIGNED "$YUBIOS_ESP/EFI/$f"; done
  [ -f "$YUBIOS_SB_ENROLLED_MARK" ]
  [ -f "$YUBIOS_SB_KEYDIR/.enrolled" ]
  [ -f "$YUBIOS_RUN_DIR/sb-enrolled-this-boot" ]
  run "$SB_SH" enroll
  [ "$status" -ne 0 ]
  [[ "$output" == *"Already enrolled"* ]]
  rm "$YUBIOS_RUN_DIR/sb-enrolled-this-boot"
  run "$YUBIOS_VERIFY_SB_SH" --context boot
  [ "$status" -eq 1 ]
  [[ "$output" == *"SB_LOCKDOWN_FAIL"*"setupmode=1"* ]]
  set_setup_mode 0
  run "$YUBIOS_VERIFY_SB_SH" --context boot
  [ "$status" -eq 1 ]
  [[ "$output" == *"reasons=secureboot=0"* ]]
  printf '\006\000\000\000\001' > "$SECUREBOOT_FILE"
  run "$YUBIOS_VERIFY_SB_SH" --context boot
  [ "$status" -eq 0 ]
  [[ "$output" == *"SB_LOCKDOWN_OK context=boot setupmode=0 secureboot=1"*"replay=rejected:owner_pk_stale"* ]]
}

@test "x86 pending refuses a missing or wrong PK, KEK or db before marking or signing" {
  deferred_firmware
  make_esp_images
  stub efi-readvar 'if [ "$2" = "$STUB_CORRUPT" ]; then
    if [ "$STUB_CORRUPTION" = missing ]; then rm -f "$YUBIOS_EFIVARS/$2-"*
    else echo wrong >> "$YUBIOS_EFIVARS/$2-"*; fi
  fi
  exit 0'
  export STUB_CORRUPT STUB_CORRUPTION
  for STUB_CORRUPT in PK KEK db; do
    for STUB_CORRUPTION in missing wrong; do
      run "$SB_SH" all
      [ "$status" -ne 0 ]
      [[ "$output" != *"SB_LOCKDOWN_PENDING"* ]]
      [ ! -e "$YUBIOS_SB_ENROLLED_MARK" ]
      [ ! -e "$YUBIOS_SB_KEYDIR/.enrolled" ]
      [ ! -e "$YUBIOS_RUN_DIR/sb-enrolled-this-boot" ]
      run ! grep -q '^systemd-sbsign' "$STUB_LOG"
    done
  done
}

@test "x86 deferral is restricted to an initially unsecured vendor Setup Mode boot" {
  deferred_firmware
  printf '\006\000\000\000\001' > "$SECUREBOOT_FILE"
  run "$SB_SH" enroll
  [ "$status" -ne 0 ]
  rm "$SECUREBOOT_FILE"
  run "$SB_SH" enroll
  [ "$status" -ne 0 ]
  printf '\006\000\000\000\000' > "$SECUREBOOT_FILE"
  set_setup_mode 0
  stage_pk_null_everywhere
  run "$SB_SH" enroll
  [ "$status" -ne 0 ]
  [[ "$output" == *"applying initial"* ]]
  [ ! -e "$YUBIOS_SB_ENROLLED_MARK" ]
}

@test "x86 pending signing retry checks ownership again without rewriting keys" {
  deferred_firmware
  make_esp_images
  run env STUB_SBVERIFY_FAIL=1 "$SB_SH" all
  [ "$status" -ne 0 ]
  [[ "$output" == *"Signature did not verify"* ]]
  [[ "$output" != *"SB_RESIGN_OK"* ]]
  grep -qx enroll-pending "$YUBIOS_RUN_DIR/sb-enrolled-this-boot"
  local pk="${SETUPMODE_FILE/SetupMode-/PK-}"
  mv "$pk" "$W/saved-pk"
  run "$SB_SH" all
  [ "$status" -ne 0 ]
  [[ "$output" == *"PK=not-owner"* ]]
  mv "$W/saved-pk" "$pk"
  run "$SB_SH" all
  [ "$status" -eq 0 ]
  [[ "$output" == *"SB_RESIGN_OK"* ]]
  [ "$(grep -c '^efi-updatevar ' "$STUB_LOG")" = 3 ]
  grep -qx enroll-pending-signed "$YUBIOS_RUN_DIR/sb-enrolled-this-boot"
}

@test "enroll fails when SetupMode stays 1 without a readable SecureBoot variable" {
  export STUB_PK_NO_FLIP=1
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"SetupMode still 1 after PK write"* ]]
  [ ! -e "$YUBIOS_SB_ENROLLED_MARK" ]
}

@test "enroll stops before marking enrolled when efi-updatevar fails" {
  export STUB_UPDATEVAR_FAIL=1
  run "$SB_SH" enroll
  [ "$status" -ne 0 ]
  [ ! -e "$YUBIOS_SB_ENROLLED_MARK" ]
}

# ── enroll happy path ─────────────────────────────────────────────────────

@test "enroll writes PK, KEK, db in order and marks enrolled" {
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  [[ "$output" == *"Keys enrolled. Next: resign the loader and UKIs before any reboot."* ]]
  for v in PK KEK db; do
    [ -f "$YUBIOS_SB_KEYDIR/$v.auth" ]
    [ -f "$YUBIOS_SB_KEYDIR/$v.crt" ]
  done
  [ -f "$YUBIOS_SB_KEYDIR/yubiOS-db.cer" ]
  [ -f "$YUBIOS_SB_ENROLLED_MARK" ]
  run grep '^efi-updatevar' "$STUB_LOG"
  [ "${lines[0]}" = "efi-updatevar -f db.auth db" ]
  [ "${lines[1]}" = "efi-updatevar -f KEK.auth KEK" ]
  [ "${lines[2]}" = "efi-updatevar -f PK.auth PK" ]
  [ "${#lines[@]}" -eq 3 ]
  run grep -c '^efi-readvar -v' "$STUB_LOG"
  [ "$output" -eq 3 ]
  [ "$(od -An -t u1 -j4 -N1 "$SETUPMODE_FILE" | tr -d ' ')" = 0 ]
}

@test "enroll signs every cert request with the slot 9a pkcs11 key" {
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  run grep -c '^openssl req .*-key pkcs11:id=%01;type=private' "$STUB_LOG"
  [ "$output" -eq 3 ]
  run grep -c '^openssl smime .*-inkey pkcs11:id=%01;type=private' "$STUB_LOG"
  [ "$output" -eq 3 ]
  grep -q '^openssl smime .*-in KEK.forsig .*-signer PK.crt' "$STUB_LOG"
  grep -q '^openssl smime .*-in db.forsig .*-signer KEK.crt' "$STUB_LOG"
  grep -q '^ykman piv keys export 9a ' "$STUB_LOG"
}

@test "enroll twice: second run refuses (setup mode left, mark present)" {
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"Not in setup mode (SetupMode=0)"* ]]
}

# ── resign ────────────────────────────────────────────────────────────────

@test "resign refuses when db.crt is missing" {
  make_esp_images
  run "$SB_SH" resign
  [ "$status" -eq 1 ]
  [[ "$output" == *"db.crt missing. Run the enroll phase first."* ]]
  run ! grep -q '^systemd-sbsign' "$STUB_LOG"
}

@test "resign refuses when no loader or UKI is on the ESP" {
  make_db_crt
  run "$SB_SH" resign
  [ "$status" -eq 1 ]
  [[ "$output" == *"No loader or UKI found under $YUBIOS_ESP"* ]]
}

@test "resign signs loader, fallback, and every UKI and verifies each" {
  make_db_crt
  make_esp_images
  run "$SB_SH" resign
  [ "$status" -eq 0 ]
  [[ "$output" == *"Resigned 4 image(s) with the db key. Reboot is now safe."* ]]
  for f in EFI/systemd/systemd-bootaa64.efi EFI/BOOT/BOOTAA64.EFI EFI/Linux/yubios-a.efi EFI/Linux/yubios-b.efi; do
    grep -q SIGNED "$YUBIOS_ESP/$f"
  done
  run grep -c '^systemd-sbsign sign --private-key pkcs11:id=%01;type=private --private-key-source provider:pkcs11' "$STUB_LOG"
  [ "$output" -eq 4 ]
  run grep -c "^sbverify --cert $YUBIOS_SB_KEYDIR/db.crt" "$STUB_LOG"
  [ "$output" -eq 4 ]
  run ! ls "$YUBIOS_SB_KEYDIR"/signed-*.efi 2>/dev/null
}

@test "resign leaves the original untouched when sbverify fails" {
  make_db_crt
  make_esp_images
  export STUB_SBVERIFY_FAIL=1
  run "$SB_SH" resign
  [ "$status" -eq 1 ]
  [[ "$output" == *"Signature did not verify against db.crt"* ]]
  [[ "$output" == *"Original left in place."* ]]
  [ "$(cat "$YUBIOS_ESP/EFI/systemd/systemd-bootaa64.efi")" = loader ]
  [ "$(cat "$YUBIOS_ESP/EFI/BOOT/BOOTAA64.EFI")" = fallback ]
  [ "$(cat "$YUBIOS_ESP/EFI/Linux/yubios-a.efi")" = uki1 ]
  run ! ls "$YUBIOS_SB_KEYDIR"/signed-*.efi 2>/dev/null
}

# ── resign: systemd-boot drivers (yubios-ima-mokvar, signed IMA policy chain) ─────

make_ima_drivers() {
  mkdir -p "$YUBIOS_SDBOOT_DRIVERS_DIR" "$YUBIOS_IMA_DIR"
  echo ci-signed-driver > "$YUBIOS_SDBOOT_DRIVERS_DIR/yubios-ima-mokvar-aa64.efi"
  echo unsigned-patched-driver > "$YUBIOS_IMA_DIR/yubios-ima-mokvar-aa64.efi.patched"
}

@test "contract: resign covers EFI/systemd/drivers and populates it from the image" {
  grep -qF '"$ESP"/EFI/systemd/drivers/*.efi' "$SB_SH"
  grep -qF 'YUBIOS_SDBOOT_DRIVERS_DIR:-/usr/lib/systemd/boot/efi/drivers' "$SB_SH"
  grep -qF 'YUBIOS_IMA_DIR:-/usr/lib/yubiOS/ima' "$SB_SH"
}

@test "resign copies the IMA mokvar driver to the ESP and signs it with slot 9a from the unsigned copy" {
  make_db_crt
  make_esp_images
  make_ima_drivers
  run "$SB_SH" resign
  [ "$status" -eq 0 ]
  [[ "$output" == *"Resigned 5 image(s) with the db key. Reboot is now safe."* ]]
  drv="$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  [ "$(head -n1 "$drv")" = unsigned-patched-driver ]
  [ "$(tail -n1 "$drv")" = SIGNED ]
  grep -q "^systemd-sbsign sign .*--certificate $YUBIOS_SB_KEYDIR/db.crt .* $YUBIOS_IMA_DIR/yubios-ima-mokvar-aa64.efi.patched\$" "$STUB_LOG"
  run grep -c "^sbverify --cert $YUBIOS_SB_KEYDIR/db.crt" "$STUB_LOG"
  [ "$output" -eq 5 ]
}

@test "resign signs an existing ESP driver in place when no unsigned copy ships" {
  make_db_crt
  make_esp_images
  mkdir -p "$YUBIOS_ESP/EFI/systemd/drivers"
  echo esp-driver > "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  run "$SB_SH" resign
  [ "$status" -eq 0 ]
  [[ "$output" == *"Resigned 5 image(s)"* ]]
  [ "$(head -n1 "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi")" = esp-driver ]
  grep -q SIGNED "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
}

@test "resign leaves the ESP driver untouched when its signature does not verify" {
  make_db_crt
  make_ima_drivers
  mkdir -p "$YUBIOS_ESP/EFI/systemd/drivers"
  echo esp-driver > "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  export STUB_SBVERIFY_FAIL=1
  run "$SB_SH" resign
  [ "$status" -eq 1 ]
  [ "$(cat "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi")" = esp-driver ]
}

# ── all ───────────────────────────────────────────────────────────────────

@test "all: enroll then resign, never reboots" {
  make_esp_images
  run "$SB_SH" all
  [ "$status" -eq 0 ]
  [ -f "$YUBIOS_SB_ENROLLED_MARK" ]
  grep -q SIGNED "$YUBIOS_ESP/EFI/Linux/yubios-a.efi"
  [[ "$output" == *"Done. Do not reboot until resign reports success."* ]]
  run ! grep -qE '^(reboot|systemctl)' "$STUB_LOG"
  run ! grep -q 'reboot$' "$SB_SH"
}

# ── fvf46/fvf47 System Trust: KEYDIR readable by the unprivileged GNOME session ──

@test "enroll leaves KEYDIR 0755, public certs/ESLs/auth 0644 and .sb-enrolled 0644" {
  umask 077
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  [ "$(stat -c %a "$YUBIOS_SB_KEYDIR")" = 755 ]
  for f in PK.crt KEK.crt db.crt yubiOS-db.cer PK.esl KEK.esl db.esl PK.auth KEK.auth db.auth; do
    [ "$(stat -c %a "$YUBIOS_SB_KEYDIR/$f")" = 644 ]
  done
  [ "$(stat -c %a "$YUBIOS_SB_ENROLLED_MARK")" = 644 ]
}

@test "prebuilt leaves KEYDIR 0755 (was 0700), public files 0644, private *.key 0600, marks .sb-enrolled" {
  umask 077
  mkdir -p "$YUBIOS_ESP/EFI/yubiOS/secureboot"
  for f in PK.auth KEK.auth db.auth db.crt; do echo "$f" > "$YUBIOS_ESP/EFI/yubiOS/secureboot/$f"; done
  echo KEY > "$YUBIOS_ESP/EFI/yubiOS/secureboot/ci-sb-db.key"
  run "$SB_SH" prebuilt
  [ "$status" -eq 0 ]
  [ "$(stat -c %a "$YUBIOS_SB_KEYDIR")" = 755 ]
  [ "$(stat -c %a "$YUBIOS_SB_KEYDIR/db.crt")" = 644 ]
  [ "$(stat -c %a "$YUBIOS_SB_KEYDIR/PK.auth")" = 644 ]
  [ "$(stat -c %a "$YUBIOS_SB_KEYDIR/ci-sb-db.key")" = 600 ]
  [ "$(stat -c %a "$YUBIOS_SB_ENROLLED_MARK")" = 644 ]
}

# ── OMN-208: PK_null purge, auth timestamp, lockdown self-test ─────────────

stage_pk_null_everywhere() {
  local d f
  for d in "$YUBIOS_ESP/EFI/yubiOS/keys" "$YUBIOS_ESP/EFI/yubiOS/secureboot" "$YUBIOS_SB_KEYDIR"; do
    mkdir -p "$d"
    for f in PK_null.auth null.esl PK_null.forsig PK_null.signed PK_owner_null.forsig PK_owner_null.signed PK_owner_null.auth; do
      echo "$f" > "$d/$f"
    done
  done
}

@test "OMN-208 contract: purge, sync, ESP cmp, auth time, lockdown self-test" {
  grep -q '^purge_pk_null()' "$SB_SH"
  grep -q '^record_auth_time()' "$SB_SH"
  grep -qF 'cmp -s PK.auth "$ESP/EFI/yubiOS/secureboot/PK.auth"' "$SB_SH"
  grep -qF 'sync -f "$d"' "$SB_SH"
  grep -qF -- '--context "$ctx"' "$SB_SH"
  grep -qF 'for c in "$ESP" /efi /boot /boot/efi' "$SB_SH"
}

@test "OMN-208: Boot-1 SetupMode 0 -> 1 -> 0 purges every PK_null artefact from KEYDIR and both ESP dirs" {
  set_setup_mode 0
  stage_pk_null_everywhere
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] PK_NULL_PURGED removed=21 dirs=3"* ]]
  [[ "$output" == *"[yubiOS] SB_LOCKDOWN_OK context=enroll setupmode=0"* ]]
  [[ "$output" == *"pk_null_leftovers=0"* ]]
  for d in "$YUBIOS_ESP/EFI/yubiOS/keys" "$YUBIOS_ESP/EFI/yubiOS/secureboot" "$YUBIOS_SB_KEYDIR"; do
    run ! ls "$d"/PK_null* "$d"/null.esl "$d"/PK_owner_null* 2>/dev/null
  done
  cmp -s "$YUBIOS_SB_KEYDIR/PK.auth" "$YUBIOS_ESP/EFI/yubiOS/secureboot/PK.auth"
  [ -f "$YUBIOS_RUN_DIR/sb-enrolled-this-boot" ]
  [ -f "$YUBIOS_SB_KEYDIR/.enrolled" ]
}

@test "OMN-213: owner-setup-mode media (SetupMode=1, no PK_null.auth anywhere) enrolls cleanly" {
  set_setup_mode 1
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  [[ "$output" == *"PK_NULL_PURGED removed=0"* ]]
  [[ "$output" == *"SB_LOCKDOWN_OK context=enroll"* ]]
  run ! grep -q 'PK_null.auth' "$STUB_LOG"
}

@test "OMN-208: .sb-auth-time records the owner timestamp (0644, epoch matches T)" {
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  f="$YUBIOS_SB_KEYDIR/.sb-auth-time"
  [ "$(stat -c %a "$f")" = 644 ]
  t="$(sed -n 's/^T=//p' "$f")"
  e="$(sed -n 's/^T_EPOCH=//p' "$f")"
  [ -n "$t" ] && [ -n "$e" ]
  [ "$(date -u -d "$t" +%s)" = "$e" ]
}

@test "OMN-208: replay self-test rejects CI PK_null, stale owner PK and unauthenticated delete" {
  export YUBIOS_SB_REPLAY_TEST=1
  export YUBIOS_SYSTEM_SB_KEYDIR="$W/usr-secureboot"
  mkdir -p "$YUBIOS_SYSTEM_SB_KEYDIR"
  echo ci-null > "$YUBIOS_SYSTEM_SB_KEYDIR/PK_null.auth"
  printf '#!/bin/bash\nexit 1\n' > "$W/bin/rawdel"; chmod +x "$W/bin/rawdel"
  export YUBIOS_SB_RAWDEL_CMD="$W/bin/rawdel"
  set_setup_mode 0
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  [[ "$output" == *"SB_LOCKDOWN_OK context=enroll setupmode=0"* ]]
  [[ "$output" == *"replay=rejected:ci_pk_null,owner_pk_stale,unauth_delete"* ]]
  [[ "$output" == *"ci_pk_null=/usr(inert)"* ]]
  [ "$(od -An -t u1 -j4 -N1 "$SETUPMODE_FILE" | tr -d ' ')" = 0 ]
}

@test "OMN-208: an accepted replay fails the enroll and self-heals db, KEK, PK in order" {
  export YUBIOS_SB_REPLAY_TEST=1
  export STUB_ACCEPT_REPLAY=1
  export YUBIOS_SYSTEM_SB_KEYDIR="$W/usr-secureboot"
  mkdir -p "$YUBIOS_SYSTEM_SB_KEYDIR"
  echo ci-null > "$YUBIOS_SYSTEM_SB_KEYDIR/PK_null.auth"
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"SB_LOCKDOWN_FAIL context=enroll"* ]]
  [[ "$output" == *"replay_ci_pk_null_accepted"* ]]
  [ -f "$YUBIOS_SB_ENROLLED_MARK" ]
  [[ "$output" == *"healed"* ]]
  [[ "$output" == *"Do not reboot."* ]]
  run grep '^efi-updatevar' "$STUB_LOG"
  [ "${lines[3]}" = "efi-updatevar -f $W/usr-secureboot/PK_null.auth PK" ]
  [ "${lines[4]}" = "efi-updatevar -f $YUBIOS_SB_KEYDIR/db.auth db" ]
  [ "${lines[5]}" = "efi-updatevar -f $YUBIOS_SB_KEYDIR/KEK.auth KEK" ]
  [ "${lines[6]}" = "efi-updatevar -f $YUBIOS_SB_KEYDIR/PK.auth PK" ]
  [ "$(od -An -t u1 -j4 -N1 "$SETUPMODE_FILE" | tr -d ' ')" = 0 ]
}

@test "OMN-208: a stray private *.key in KEYDIR fails the lockdown self-test" {
  mkdir -p "$YUBIOS_SB_KEYDIR"
  echo KEY > "$YUBIOS_SB_KEYDIR/ci-sb-db.key"
  run "$SB_SH" enroll
  [ "$status" -eq 1 ]
  [[ "$output" == *"SB_LOCKDOWN_FAIL"* ]]
  [[ "$output" == *"private-key=$YUBIOS_SB_KEYDIR/ci-sb-db.key"* ]]
}

# ── OMN-210: backup-aware resign (fresh slot 9a export, db.crt or db-backup.crt) ──

real_keypair() {
  local n="$1" cnf="$W/openssl.cnf"
  printf '[req]\ndistinguished_name=dn\nprompt=no\n[dn]\nCN=x\n' > "$cnf"
  /usr/bin/env -u OPENSSL_CONF openssl req -x509 -newkey rsa:2048 -nodes -config "$cnf" \
    -keyout "$W/$n.key" -out "$W/$n.crt" -days 2 -subj "/CN=YUBIOS $n/" 2>/dev/null
  openssl pkey -in "$W/$n.key" -pubout -out "$W/$n.pub.pem" 2>/dev/null
}

use_real_openssl() {
  rm -f "$W/bin/openssl"
  command -v openssl >/dev/null || skip "openssl not installed"
}

@test "OMN-210 resign: inserted backup key signs with db-backup.crt and verifies against it" {
  use_real_openssl
  real_keypair primary; real_keypair backup
  mkdir -p "$YUBIOS_SB_KEYDIR"
  cp "$W/primary.crt" "$YUBIOS_SB_KEYDIR/db.crt"
  cp "$W/backup.crt" "$YUBIOS_SB_KEYDIR/db-backup.crt"
  stub ykman '[ "$1 $2" = "list --serials" ] && exit 0
[ "$1 $2 $3 $4" = "piv keys export 9a" ] || exit 3
cp "$STUB_PUB" "$5"'
  export STUB_PUB="$W/backup.pub.pem"
  make_esp_images
  run "$SB_SH" resign
  [ "$status" -eq 0 ]
  [[ "$output" == *"matches db-backup.crt"* ]]
  [[ "$output" == *"SB_RESIGN_OK images=4 signer=db-backup"* ]]
  run grep -c "^systemd-sbsign sign .*--certificate $YUBIOS_SB_KEYDIR/db-backup.crt" "$STUB_LOG"
  [ "$output" -eq 4 ]
  run grep -c "^sbverify --cert $YUBIOS_SB_KEYDIR/db-backup.crt" "$STUB_LOG"
  [ "$output" -eq 4 ]
}

@test "OMN-210 resign: primary key still signs with db.crt when a backup is enrolled" {
  use_real_openssl
  real_keypair primary; real_keypair backup
  mkdir -p "$YUBIOS_SB_KEYDIR"
  cp "$W/primary.crt" "$YUBIOS_SB_KEYDIR/db.crt"
  cp "$W/backup.crt" "$YUBIOS_SB_KEYDIR/db-backup.crt"
  stub ykman '[ "$1 $2" = "list --serials" ] && exit 0
[ "$1 $2 $3 $4" = "piv keys export 9a" ] || exit 3
cp "$STUB_PUB" "$5"'
  export STUB_PUB="$W/primary.pub.pem"
  make_esp_images
  run "$SB_SH" resign
  [ "$status" -eq 0 ]
  run grep -c "^sbverify --cert $YUBIOS_SB_KEYDIR/db.crt" "$STUB_LOG"
  [ "$output" -eq 4 ]
}

@test "OMN-210 resign: an unknown key fails closed when db-backup.crt is enrolled" {
  use_real_openssl
  real_keypair primary; real_keypair backup; real_keypair stranger
  mkdir -p "$YUBIOS_SB_KEYDIR"
  cp "$W/primary.crt" "$YUBIOS_SB_KEYDIR/db.crt"
  cp "$W/backup.crt" "$YUBIOS_SB_KEYDIR/db-backup.crt"
  stub ykman '[ "$1 $2" = "list --serials" ] && exit 0
[ "$1 $2 $3 $4" = "piv keys export 9a" ] || exit 3
cp "$STUB_PUB" "$5"'
  export STUB_PUB="$W/stranger.pub.pem"
  make_esp_images
  run "$SB_SH" resign
  [ "$status" -eq 1 ]
  [[ "$output" == *"matches neither db.crt nor db-backup.crt"* ]]
  run ! grep -q '^systemd-sbsign' "$STUB_LOG"
}
