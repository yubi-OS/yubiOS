#!/usr/bin/env bats
# Unit tests for usr/lib/yubiOS/lib.sh
# Run: bats tests/unit/test-lib.bats
# Mocks all hardware; no U2F/HSM required.

FIXTURES="$(dirname "$BATS_TEST_FILENAME")/../fixtures"

setup() {
  # Temp home so tests don't touch real /etc
  export TMPDIR="$(mktemp -d)"
  export HOME="$TMPDIR"
  export YUBIOS_U2F_KEYS="$TMPDIR/u2f_keys"
  touch "$YUBIOS_U2F_KEYS"
  # Source lib with mocked commands
  # shellcheck source=/dev/null
  source usr/lib/yubiOS/lib.sh 2>/dev/null || source /usr/lib/yubiOS/lib.sh
}

teardown() {
  rm -rf "$TMPDIR"
}

# ── detect_fido2_device ────────────────────────────────────────────────────

@test "detect_fido2_device returns hidraw path when device present" {
  fido2-token() { echo "/dev/hidraw0: Yubico U2F/HSM FIDO+CCID"; }
  export -f fido2-token
  run detect_fido2_device
  [ "$status" -eq 0 ]
  [ "$output" = "/dev/hidraw0" ]
}

@test "detect_fido2_device dies when no device" {
  fido2-token() { echo ""; }
  export -f fido2-token
  run detect_fido2_device
  [ "$status" -ne 0 ]
  [[ "$output" == *"No FIDO2 device found"* ]]
}

# ── check_pam_u2f_version ─────────────────────────────────────────────────

@test "check_pam_u2f_version passes on 1.3.1" {
  rpm() { echo "1.3.1"; }
  export -f rpm
  run check_pam_u2f_version
  [ "$status" -eq 0 ]
}

@test "check_pam_u2f_version passes on newer version" {
  rpm() { echo "1.4.0"; }
  export -f rpm
  run check_pam_u2f_version
  [ "$status" -eq 0 ]
}

@test "check_pam_u2f_version fails on 1.3.0" {
  rpm() { echo "1.3.0"; }
  export -f rpm
  run check_pam_u2f_version
  [ "$status" -ne 0 ]
  [[ "$output" == *"1.3.1"* ]]
}

@test "check_pam_u2f_version fails on ancient 1.2.0" {
  rpm() { echo "1.2.0"; }
  export -f rpm
  run check_pam_u2f_version
  [ "$status" -ne 0 ]
}

# ── detect_luks2_partition / yubiOS_boot_disk (fvf47 multi-disk) ──────────
# The old global lsblk -J walk returned the first unmounted crypto_LUKS on ANY disk
# (the RockPro64 eMMC Ubuntu volume /dev/mmcblk2p3). The scoped version only looks
# at the boot disk and only at partitions labelled yubiOS-luks.

@test "detect_luks2_partition picks the yubiOS-luks p3 on the boot disk and never scans the eMMC" {
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  echo 'mmcblk1p3|mmcblk1|part|crypto_LUKS|yubiOS-luks|yubiOS-luks' >> "$FAKE_BLK_TABLE"
  export YUBIOS_BOOT_DISK=/dev/mmcblk1
  run detect_luks2_partition
  [ "$status" -eq 0 ]
  [ "$output" = "$YUBIOS_DEV_DIR/mmcblk1p3" ]
  ! grep -q 'mmcblk2' "$FAKE_LOG"
}

@test "detect_luks2_partition ignores foreign Ubuntu LUKS on mmcblk2 when the boot disk has none" {
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  export YUBIOS_BOOT_DISK=/dev/mmcblk1
  run detect_luks2_partition
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "detect_luks2_partition ignores an unlabelled LUKS partition on the boot disk" {
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  echo 'mmcblk1p3|mmcblk1|part|crypto_LUKS||' >> "$FAKE_BLK_TABLE"
  export YUBIOS_BOOT_DISK=/dev/mmcblk1
  run detect_luks2_partition
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "detect_luks2_partition accepts the LUKS label when the GPT PARTLABEL is missing" {
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  echo 'mmcblk1p3|mmcblk1|part|crypto_LUKS||yubiOS-luks' >> "$FAKE_BLK_TABLE"
  export YUBIOS_BOOT_DISK=/dev/mmcblk1
  run detect_luks2_partition
  [ "$output" = "$YUBIOS_DEV_DIR/mmcblk1p3" ]
}

@test "detect_luks2_partition returns empty when no LUKS" {
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  export YUBIOS_BOOT_DISK=/dev/mmcblk1
  run detect_luks2_partition /dev/mmcblk1
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "yubiOS_boot_disk resolves /sysroot's partition to its parent disk" {
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  unset YUBIOS_BOOT_DISK
  fake_stub findmnt '[ "${@: -1}" = /sysroot ] && echo /dev/mmcblk1p2; exit 0'
  run yubiOS_boot_disk
  [ "$status" -eq 0 ]
  [ "$output" = "/dev/mmcblk1" ]
}

@test "yubiOS_boot_disk fails closed when the root source cannot be resolved" {
  load fake-blockdev
  fake_blockdev_setup
  unset YUBIOS_BOOT_DISK
  fake_stub findmnt 'exit 1'
  run yubiOS_boot_disk
  [ "$status" -ne 0 ]
  [[ "$output" == *"Cannot resolve the boot disk"* ]]
}

@test "yubiOS_boot_disk rejects an EFI LoaderDevicePartUUID on a different disk" {
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  echo '0a1b2c3d-1111-2222-3333-444455556666|mmcblk2|part|vfat||' >> "$FAKE_BLK_TABLE"
  touch "$YUBIOS_DEV_DIR/disk/by-partuuid/0a1b2c3d-1111-2222-3333-444455556666"
  fake_loader_partuuid "0A1B2C3D-1111-2222-3333-444455556666"
  export YUBIOS_BOOT_DISK=/dev/mmcblk1
  run yubiOS_boot_disk
  [ "$status" -ne 0 ]
  [[ "$output" == *"ESP disk (mmcblk2) != root disk (mmcblk1)"* ]]
}

@test "yubiOS_boot_disk accepts a matching UTF-16LE LoaderDevicePartUUID" {
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  echo '9f8e7d6c-aaaa-bbbb-cccc-ddddeeeeffff|mmcblk1|part|vfat||' >> "$FAKE_BLK_TABLE"
  touch "$YUBIOS_DEV_DIR/disk/by-partuuid/9f8e7d6c-aaaa-bbbb-cccc-ddddeeeeffff"
  fake_loader_partuuid "9F8E7D6C-AAAA-BBBB-CCCC-DDDDEEEEFFFF"
  export YUBIOS_BOOT_DISK=/dev/mmcblk1
  run yubiOS_boot_disk
  [ "$status" -eq 0 ]
  [ "$output" = "/dev/mmcblk1" ]
}

@test "yubiOS_top_disk walks dm -> partition -> disk" {
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  echo 'dm-0|mmcblk1p2|crypt|ext4||' >> "$FAKE_BLK_TABLE"
  run yubiOS_top_disk /dev/dm-0
  [ "$output" = "mmcblk1" ]
}

# ── PAM U2F authfile helpers ──────────────────────────────────────────────

@test "yubiOS_u2f_merge_credential folds a re-enroll into the first user line (0600)" {
  f="$TMPDIR/u2f_keys"
  printf 'yubios:KH1,PK1,es256,+presence+pin\nalice:KA,PA,es256,+presence\nyubios:KH0,PK0,es256,+presence\n' > "$f"
  run yubiOS_u2f_merge_credential yubios ":KH2,PK2,es256,+presence+pin" "$f"
  [ "$status" -eq 0 ]
  [ "$(grep -c '^yubios:' "$f")" -eq 1 ]
  grep -qx 'yubios:KH1,PK1,es256,+presence+pin:KH0,PK0,es256,+presence:KH2,PK2,es256,+presence+pin' "$f"
  grep -qx 'alice:KA,PA,es256,+presence' "$f"
  [ "$(stat -c %a "$f")" = 600 ]
}

@test "yubiOS_sync_pam_u2f_marker publishes sorted unique enrolled users at 0644" {
  export YUBIOS_STATE_DIR="$TMPDIR/state"
  f="$TMPDIR/u2f_keys"
  printf '# comment\nzed:K1,P1\nyubios:K2,P2\nempty:\nyubios:K3,P3\n' > "$f"
  chmod 600 "$f"
  run yubiOS_sync_pam_u2f_marker "$f"
  [ "$status" -eq 0 ]
  [ "$(cat "$YUBIOS_STATE_DIR/.pam-u2f-enrolled")" = "$(printf 'yubios\nzed')" ]
  [ "$(stat -c %a "$YUBIOS_STATE_DIR/.pam-u2f-enrolled")" = 644 ]
}

@test "yubiOS_host_tag uses the machine-id prefix and falls back to yubios" {
  printf '0123abcd%024d\n' 0 > "$TMPDIR/machine-id"
  YUBIOS_MACHINE_ID_FILE="$TMPDIR/machine-id" run yubiOS_host_tag
  [ "$output" = "0123abcd" ]
  printf 'uninitialized\n' > "$TMPDIR/machine-id"
  YUBIOS_MACHINE_ID_FILE="$TMPDIR/machine-id" run yubiOS_host_tag
  [ "$output" = "yubios" ]
}

# ── wait_for_u2f_hsm ──────────────────────────────────────────────────────

@test "wait_for_u2f_hsm succeeds immediately when key present" {
  fido2-token() { echo "/dev/hidraw0: U2F/HSM"; }
  export -f fido2-token
  run wait_for_u2f_hsm
  [ "$status" -eq 0 ]
}

# ── check_fido2_pin_length ────────────────────────────────────────────────

@test "check_fido2_pin_length passes when PIN length meets minimum" {
  detect_fido2_device() { echo "/dev/hidraw0"; }
  export -f detect_fido2_device
  fido2-token() { echo "minPinLength 8"; }
  export -f fido2-token
  run check_fido2_pin_length 8
  [ "$status" -eq 0 ]
}

@test "check_fido2_pin_length fails when PIN too short" {
  detect_fido2_device() { echo "/dev/hidraw0"; }
  export -f detect_fido2_device
  fido2-token() { echo "minPinLength 4"; }
  export -f fido2-token
  run check_fido2_pin_length 8
  [ "$status" -ne 0 ]
  [[ "$output" == *"too short"* ]]
}

# ── logging helpers ───────────────────────────────────────────────────────

@test "yubiOS_log outputs to stdout with prefix" {
  run yubiOS_log "hello test"
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS]"* ]]
  [[ "$output" == *"hello test"* ]]
}

@test "yubiOS_die exits non-zero" {
  run yubiOS_die "something broke"
  [ "$status" -ne 0 ]
  [[ "$output" == *"ERROR"* ]]
}
