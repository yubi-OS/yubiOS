#!/usr/bin/env bats
# Unit tests for ADR-034 (OMN-191):
#   - usr/lib/yubiOS/uki/uki-sync-and-sign.sh
#   - usr/lib/kernel/install.d/05-rpmostree.install
#   - usr/lib/kernel/install.d/95-yubios-uki-resign.install
#   - usr/lib/yubiOS/enroll-sb.sh local composefs OCI commit & deploy integration
#   - ADR-039: ESP auto-detect order, loader/entries.staged/, local OCI repo GC
# shellcheck disable=SC2016

bats_require_minimum_version 1.5.0

resolve() {
  if [ -f "$1" ]; then
    printf '%s/%s\n' "$(pwd -P)" "$1"
  else
    printf '/%s\n' "$1"
  fi
}

# Repo test helpers (tests/*.sh) are not shipped in the image. Resolve them next to
# this suite so they are found from the repo root, from / inside the image (the
# hardening harness mounts tests/ at /yubios-tests) and from the extracted-rootfs
# fallback, the same way test-pinned-and-floors.bats resolves verify-package-floors.sh.
resolve_test_helper() {
  printf '%s/%s\n' "$(cd "${BATS_TEST_DIRNAME}/.." && pwd -P)" "$1"
}

setup() {
  SYNC_SH="$(resolve usr/lib/yubiOS/uki/uki-sync-and-sign.sh)"
  K05_SH="$(resolve usr/lib/kernel/install.d/05-rpmostree.install)"
  K95_SH="$(resolve usr/lib/kernel/install.d/95-yubios-uki-resign.install)"
  SB_SH="$(resolve usr/lib/yubiOS/enroll-sb.sh)"
  export YUBIOS_LIB_SH
  YUBIOS_LIB_SH="$(resolve usr/lib/yubiOS/lib.sh)"
  export YUBIOS_UKI_SYNC_SH="$SYNC_SH"

  W="$BATS_TEST_TMPDIR"
  export YUBIOS_SB_KEYDIR="$W/keys"
  export YUBIOS_SB_ENROLLED_MARK="$W/state/.sb-enrolled"
  export YUBIOS_EFIVARS="$W/efivars"
  export YUBIOS_ESP="$W/esp"
  export YUBIOS_OCI_DIR="$W/oci"
  export YUBIOS_MODULES_DIR="$W/modules"
  export YUBIOS_OS_RELEASE="$W/os-release"
  export YUBIOS_PKCS11_LIB="$W/libykcs11.so"
  export YUBIOS_COMPOSEFS_DIGEST="e28bd60d1a8c71ac85caf471b58884f8063cccb9084fda20b6c82f76b43fe952"
  export STUB_LOG="$W/calls.log"
  # Never pick up the image's real systemd-boot drivers when run from / inside the image.
  export YUBIOS_SDBOOT_DRIVERS_DIR="$W/sdboot-drivers"
  export YUBIOS_IMA_DIR="$W/ima"
  # Never read the host's /boot/loader/entries when building the GC keep-set.
  export YUBIOS_BOOT_ENTRIES_DIR="$W/boot-entries"

  mkdir -p "$W/bin" "$W/state" "$YUBIOS_EFIVARS" "$YUBIOS_ESP/EFI/systemd" "$YUBIOS_ESP/EFI/BOOT" "$YUBIOS_ESP/EFI/Linux/bootc" "$YUBIOS_OCI_DIR" "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64"
  : > "$STUB_LOG"
  touch "$YUBIOS_PKCS11_LIB"
  cat > "$YUBIOS_OS_RELEASE" <<'EOF_OS'
ID="yubios"
VERSION_ID="45"
EOF_OS
  echo "vmlinuz-bytes" > "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/vmlinuz"
  write_stubs
  export PATH="$W/bin:$PATH"
}

stub() {
  printf '#!/bin/bash\necho "%s $*" >> "$STUB_LOG"\n%s\n' "$1" "$2" > "$W/bin/$1"
  chmod +x "$W/bin/$1"
}

write_stubs() {
  stub ykman '[ "$1 $2 $3 $4" = "piv keys export 9a" ] || exit 3; echo "PUBKEY" > "$5"'
  stub openssl 'if [ "$1" = pkey ]; then echo "Public-Key: (2048 bit)"; exit 0; fi; exit 0'
  stub cert-to-efi-sig-list 'echo esl > "${!#}"'
  stub sign-efi-sig-list 'echo sig > "${!#}"'
  stub efi-updatevar 'exit 0'
  stub efi-readvar 'exit 0'
  stub dracut 'out="${!#}"; echo "initramfs-for-$*" > "$out"'
  stub ukify 'out=""; prev=""; for a in "$@"; do [ "$prev" = "--output" ] && out="$a"; prev="$a"; done; echo "UKI-BUILT-$*" > "$out"'
  stub systemd-sbsign 'out=""; prev=""; for a in "$@"; do [ "$prev" = "--output" ] && out="$a"; prev="$a"; done; { cat "${!#}"; echo SIGNED-9A; } > "$out"'
  stub sbverify '[ -n "${STUB_SBVERIFY_FAIL:-}" ] && exit 1; echo "Signature verification OK"'
}

make_db_crt() {
  mkdir -p "$YUBIOS_SB_KEYDIR"
  echo "dbcert" > "$YUBIOS_SB_KEYDIR/db.crt"
  touch "$YUBIOS_SB_ENROLLED_MARK"
}

@test "scripts exist, are executable, and pass bash -n" {
  for s in "$SYNC_SH" "$K05_SH" "$K95_SH"; do
    [ -x "$s" ]
    bash -n "$s"
  done
}

@test "05-rpmostree.install generates initramfs on same FS without EXDEV and triggers uki-sync-and-sign" {
  make_db_crt
  run "$K05_SH" add 7.3.4-300.fc45.aarch64 /boot/entry "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/vmlinuz"
  [ "$status" -eq 0 ]
  [ -s "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/initramfs.img" ]
  grep -q '^dracut --no-hostonly --force --kver 7.3.4-300.fc45.aarch64 ' "$STUB_LOG"
  grep -q '^ukify build ' "$STUB_LOG"
  grep -q '^systemd-sbsign sign ' "$STUB_LOG"
  grep -q '^sbverify --cert ' "$STUB_LOG"
  [ -f "$YUBIOS_OCI_DIR/oci-layout" ]
  [ -f "$YUBIOS_OCI_DIR/index.json" ]
  [ -f "$YUBIOS_OCI_DIR/last-deployed.json" ]
  grep -q '"yubios-local:latest"' "$YUBIOS_OCI_DIR/index.json"
  grep -q '"yubios-local:7.3.4-300.fc45.aarch64"' "$YUBIOS_OCI_DIR/index.json"
  grep -q 'SIGNED-9A' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-${YUBIOS_COMPOSEFS_DIGEST}.efi"
  [ -f "$YUBIOS_ESP/loader/entries/bootc_yubios-45-1.conf" ]
  grep -q "uki /EFI/Linux/bootc/bootc_composefs-${YUBIOS_COMPOSEFS_DIGEST}.efi" "$YUBIOS_ESP/loader/entries/bootc_yubios-45-1.conf"
}

@test "95-yubios-uki-resign.install builds, signs with slot 9a, commits to local OCI repo, and updates BLS" {
  make_db_crt
  echo "preexisting-initrd" > "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/initramfs.img"
  touch -d "+1 minute" "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/initramfs.img"
  run "$K95_SH" add 7.3.4-300.fc45.aarch64 /boot/entry "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/vmlinuz"
  [ "$status" -eq 0 ]
  grep -q '"signer":"piv-slot-9a"' "$YUBIOS_OCI_DIR/last-deployed.json"
  grep -q 'SIGNED-9A' "$YUBIOS_OCI_DIR/composefs/bootc_composefs-${YUBIOS_COMPOSEFS_DIGEST}.efi"
}

@test "uki-sync-and-sign refuses unsigned update when system is marked enrolled but db.crt is missing" {
  touch "$YUBIOS_SB_ENROLLED_MARK"
  rm -f "$YUBIOS_SB_KEYDIR/db.crt"
  echo "preexisting-initrd" > "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/initramfs.img"
  run "$SYNC_SH" --reason "test-missing-dbcrt" --kver 7.3.4-300.fc45.aarch64
  [ "$status" -eq 1 ]
  [[ "$output" == *"refusing unsigned UKI update"* ]]
}

@test "enroll-sb.sh resign commits the newly signed UKI into the local composefs OCI repository and deploys BLS" {
  make_db_crt
  echo "loader" > "$YUBIOS_ESP/EFI/systemd/systemd-bootaa64.efi"
  echo "fallback" > "$YUBIOS_ESP/EFI/BOOT/BOOTAA64.EFI"
  echo "uki-initial" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-${YUBIOS_COMPOSEFS_DIGEST}.efi"
  run "$SB_SH" resign
  [ "$status" -eq 0 ]
  [ -f "$YUBIOS_OCI_DIR/oci-layout" ]
  [ -f "$YUBIOS_OCI_DIR/index.json" ]
  [ -f "$YUBIOS_OCI_DIR/last-deployed.json" ]
  grep -q '"reason":"enroll-sb-resign"' "$YUBIOS_OCI_DIR/last-deployed.json"
  grep -q 'SIGNED-9A' "$YUBIOS_OCI_DIR/composefs/bootc_composefs-${YUBIOS_COMPOSEFS_DIGEST}.efi"
}

make_ima_drivers() {
  mkdir -p "$YUBIOS_SDBOOT_DRIVERS_DIR" "$YUBIOS_IMA_DIR"
  echo "ci-signed-driver" > "$YUBIOS_SDBOOT_DRIVERS_DIR/yubios-ima-mokvar-aa64.efi"
  echo "unsigned-patched-driver" > "$YUBIOS_IMA_DIR/yubios-ima-mokvar-aa64.efi.patched"
}

@test "uki-sync-and-sign (enrolled) signs the unsigned IMA mokvar driver onto ESP/EFI/systemd/drivers" {
  make_db_crt
  make_ima_drivers
  echo "preexisting-initrd" > "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/initramfs.img"
  run "$SYNC_SH" --reason "test-drivers" --kver 7.3.4-300.fc45.aarch64
  [ "$status" -eq 0 ]
  drv="$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  [ -f "$drv" ]
  grep -q 'unsigned-patched-driver' "$drv"
  grep -q 'SIGNED-9A' "$drv"
  run ! grep -q 'ci-signed-driver' "$drv"
}

@test "uki-sync-and-sign --from-signed-esp only stages a missing driver and never re-signs" {
  make_db_crt
  make_ima_drivers
  echo "uki-initial" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-${YUBIOS_COMPOSEFS_DIGEST}.efi"
  run "$SYNC_SH" --reason "test-from-esp" --from-signed-esp --esp "$YUBIOS_ESP"
  [ "$status" -eq 0 ]
  grep -q 'ci-signed-driver' "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  run ! grep -q '^systemd-sbsign' "$STUB_LOG"
}

@test "enroll-sb.sh resign signs the IMA mokvar driver from the unsigned patched copy" {
  make_db_crt
  make_ima_drivers
  echo "loader" > "$YUBIOS_ESP/EFI/systemd/systemd-bootaa64.efi"
  echo "uki-initial" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-${YUBIOS_COMPOSEFS_DIGEST}.efi"
  run "$SB_SH" resign
  [ "$status" -eq 0 ]
  drv="$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  grep -q 'unsigned-patched-driver' "$drv"
  grep -q 'SIGNED-9A' "$drv"
  [ "$(grep -c 'SIGNED-9A' "$drv")" -eq 1 ]
}

@test "validate-pkcs11-uri.sh --syntax-only accepts valid RFC 7512 URI and rejects path delimiter injection" {
  local val_sh
  val_sh="$(resolve_test_helper validate-pkcs11-uri.sh)"
  run bash "$val_sh" --syntax-only "pkcs11:manufacturer=piv_II;id=%9c;type=private" "/run/yubios/pin.txt" "/run/p11-kit/pkcs11"
  [ "$status" -eq 0 ]
  [[ "$output" == *"PASS: PKCS#11 URI syntax valid"* ]]

  run bash "$val_sh" --syntax-only "pkcs11:manufacturer=piv_II;id=%9c;type=private" "/run/bad;inject=1/pin"
  [ "$status" -eq 1 ]
  [[ "$output" == *"contains RFC 7512 delimiter"* ]]
}

@test "verify-uki-signature.sh --check-cert-subject accepts yubiOS PIV cert and rejects fallback CN=mkosi" {
  rm -f "$W/bin/openssl"
  local ver_sh
  ver_sh="$(resolve_test_helper verify-uki-signature.sh)"
  local good_cert="${BATS_TEST_TMPDIR}/good.pem"
  local bad_cert="${BATS_TEST_TMPDIR}/bad.pem"
  local cnf="${BATS_TEST_TMPDIR}/openssl.cnf"
  printf '[req]\ndistinguished_name=dn\nprompt=no\n[dn]\nCN=placeholder\n' > "$cnf"
  openssl req -x509 -newkey rsa:2048 -nodes -config "$cnf" -keyout "${BATS_TEST_TMPDIR}/g.key" -out "$good_cert" -days 1 -subj "/CN=yubiOS-PIV-Slot-9a" 2>/dev/null
  openssl req -x509 -newkey rsa:2048 -nodes -config "$cnf" -keyout "${BATS_TEST_TMPDIR}/b.key" -out "$bad_cert" -days 1 -subj "/CN=mkosi-ephemeral" 2>/dev/null

  run bash "$ver_sh" --check-cert-subject "$good_cert" "yubiOS-PIV-Slot-9a"
  [ "$status" -eq 0 ]

  run bash "$ver_sh" --check-cert-subject "$bad_cert"
  [ "$status" -eq 1 ]
  [[ "$output" == *"fell back to an unconfigured tool-generated default"* ]]
}

# ── ADR-039: ESP discovery, staged entries, local OCI repository GC ──────────

@test "ESP auto-detect prefers /run/yubiOS/efi; YUBIOS_ESP_DIR / ESP_DIR / --esp override it" {
  grep -qF '_esp_cands=(/run/yubiOS/efi /efi /boot/efi /boot)' "$SYNC_SH"
  grep -qF 'ESP="${YUBIOS_ESP_DIR:-${ESP_DIR:-${YUBIOS_ESP:-}}}"' "$SYNC_SH"
  make_db_crt
  mkdir -p "$W/esp2/EFI/Linux/bootc" "$W/esp2/loader/entries.staged"
  echo "staged SIG" > "$W/esp2/EFI/Linux/bootc/bootc_composefs-ffff.efi"
  printf 'title s\nuki /EFI/Linux/bootc/bootc_composefs-ffff.efi\n' > "$W/esp2/loader/entries.staged/s.conf"
  YUBIOS_ESP_DIR="$W/esp2" run "$SYNC_SH" --check
  [ "$status" -eq 0 ]
  [[ "$output" == *"UKI_SIGNATURES_OK esp=$W/esp2"* ]]
}

@test "OCI GC: stale blobs and unreferenced composefs UKIs go; current, staged-referenced and index blobs stay" {
  make_db_crt
  echo "preexisting-initrd" > "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/initramfs.img"
  mkdir -p "$YUBIOS_OCI_DIR/blobs/sha256" "$YUBIOS_OCI_DIR/composefs" "$YUBIOS_ESP/loader/entries.staged" "$YUBIOS_ESP/loader/entries"
  echo stale > "$YUBIOS_OCI_DIR/blobs/sha256/$(printf stale | sha256sum | awk '{print $1}')"
  echo old > "$YUBIOS_OCI_DIR/composefs/bootc_composefs-0ld0ld.efi"
  echo staged > "$YUBIOS_OCI_DIR/composefs/bootc_composefs-5ta9ed.efi"
  echo live > "$YUBIOS_OCI_DIR/composefs/bootc_composefs-11fe.efi"
  printf 'title s\nuki /EFI/Linux/bootc/bootc_composefs-5ta9ed.efi\n' > "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1.conf"
  printf 'title l\noptions root=LABEL=yubiOS-root composefs=11fe\n' > "$YUBIOS_ESP/loader/entries/live.conf"
  run "$SYNC_SH" --reason gc --kver 7.3.4-300.fc45.aarch64
  [ "$status" -eq 0 ]
  [[ "$output" == *"OCI GC: removed 2 unreferenced file(s)"* ]]
  [ ! -e "$YUBIOS_OCI_DIR/composefs/bootc_composefs-0ld0ld.efi" ]
  [ -f "$YUBIOS_OCI_DIR/composefs/bootc_composefs-5ta9ed.efi" ]
  [ -f "$YUBIOS_OCI_DIR/composefs/bootc_composefs-11fe.efi" ]
  [ -f "$YUBIOS_OCI_DIR/composefs/bootc_composefs-${YUBIOS_COMPOSEFS_DIGEST}.efi" ]
  run python3 -c '
import hashlib, json, os, sys
root, kver, cfs = sys.argv[1:4]
idx = json.load(open(os.path.join(root, "index.json")))
refs = {m["annotations"]["org.opencontainers.image.ref.name"] for m in idx["manifests"]}
assert refs == {"yubios-local:latest", "yubios-local:" + kver, "yubios-uki:" + cfs}, refs
blobs = os.listdir(os.path.join(root, "blobs", "sha256"))
assert len(blobs) == 3, blobs
for fn in blobs:
    assert hashlib.sha256(open(os.path.join(root, "blobs", "sha256", fn), "rb").read()).hexdigest() == fn, fn
print("ok")
' "$YUBIOS_OCI_DIR" 7.3.4-300.fc45.aarch64 "$YUBIOS_COMPOSEFS_DIGEST"
  [ "$status" -eq 0 ]
  [ "$output" = ok ]
}

@test "OCI GC: a second commit for another digest drops the first image's blobs; no temp build files remain" {
  make_db_crt
  echo "preexisting-initrd" > "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/initramfs.img"
  run "$SYNC_SH" --reason one --kver 7.3.4-300.fc45.aarch64
  [ "$status" -eq 0 ]
  first="$(find "$YUBIOS_OCI_DIR/blobs/sha256" -type f -printf '%f\n' | sort | tr '\n' ' ')"
  YUBIOS_COMPOSEFS_DIGEST=abcdef0123 run "$SYNC_SH" --reason two --kver 7.3.4-300.fc45.aarch64
  [ "$status" -eq 0 ]
  [ "$(find "$YUBIOS_OCI_DIR/blobs/sha256" -type f | wc -l)" -eq 3 ]
  [ "$(find "$YUBIOS_OCI_DIR/blobs/sha256" -type f -printf '%f\n' | sort | tr '\n' ' ')" != "$first" ]
  # The first digest stays: the -2 rollback BLS entry still names it.
  [ -f "$YUBIOS_OCI_DIR/composefs/bootc_composefs-${YUBIOS_COMPOSEFS_DIGEST}.efi" ]
  [ -f "$YUBIOS_OCI_DIR/composefs/bootc_composefs-abcdef0123.efi" ]
  grep -q '"composefs_digest":"abcdef0123"' "$YUBIOS_OCI_DIR/last-deployed.json"
  run bash -c "ls -A '$YUBIOS_OCI_DIR' | grep -E '^[.](uki-build-|stage-|config-tmp|manifest-tmp)'"
  [ "$status" -ne 0 ]
}

@test "temp build files are removed by the EXIT trap when signing fails" {
  make_db_crt
  echo "preexisting-initrd" > "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/initramfs.img"
  STUB_SBVERIFY_FAIL=1 run "$SYNC_SH" --reason fail --kver 7.3.4-300.fc45.aarch64
  [ "$status" -ne 0 ]
  run bash -c "ls -A '$YUBIOS_OCI_DIR' | grep -E '^[.]uki-build-'"
  [ "$status" -ne 0 ]
  grep -q 'trap cleanup_tmp_paths EXIT' "$SYNC_SH"
}

@test "uki-sync-and-sign: YUBIOS_FORCE_DRIVER_SYNC=1 re-signs the IMA mokvar driver even when an older owner-signed one is on the ESP (OMN-212)" {
  make_db_crt
  make_ima_drivers
  echo "preexisting-initrd" > "$YUBIOS_MODULES_DIR/7.3.4-300.fc45.aarch64/initramfs.img"
  drv="$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  mkdir -p "$(dirname "$drv")"
  printf 'old-build-ca-driver\nSIGNED-9A\n' > "$drv"
  # Default: an ESP driver that already verifies against db.crt is left alone.
  run "$SYNC_SH" --resign-entries --esp "$YUBIOS_ESP" --reason t
  [ "$status" -eq 0 ]
  grep -q 'old-build-ca-driver' "$drv"
  # Forced from the staged deployment's root: the staged CA-patched driver replaces it.
  mkdir -p "$W/staged/ima"
  echo "staged-build-ca-driver" > "$W/staged/ima/yubios-ima-mokvar-aa64.efi.patched"
  run env YUBIOS_FORCE_DRIVER_SYNC=1 YUBIOS_IMA_DIR="$W/staged/ima" "$SYNC_SH" --resign-entries --esp "$YUBIOS_ESP" --reason t
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] IMA_DRIVER_SYNCED name=yubios-ima-mokvar-aa64.efi src=$W/staged/ima/yubios-ima-mokvar-aa64.efi.patched"* ]]
  grep -q 'staged-build-ca-driver' "$drv"
  [ "$(grep -c 'SIGNED-9A' "$drv")" -eq 1 ]
  run ! grep -q 'old-build-ca-driver' "$drv"
}
