#!/usr/bin/env bats
# Unit tests for enroll-luks.sh: crypttab logic + boot-disk-scoped LUKS2 provisioning
# (fvf47: RockPro64 SD mmcblk1 booted, onboard eMMC mmcblk2p3 = Ubuntu LUKS).
# Hermetic: every block/crypto/LVM tool is a PATH stub (tests/unit/fake-blockdev.bash),
# block devices are plain files under $BATS_TEST_TMPDIR. No root, no U2F/HSM.
# shellcheck disable=SC2016  # stub bodies are literal by design

bats_require_minimum_version 1.5.0

resolve() {
  if [ -f "$1" ]; then printf '%s/%s\n' "$(pwd -P)" "$1"; else printf '/%s\n' "$1"; fi
}

setup() {
  TMPDIR="$(mktemp -d)"
  export TMPDIR
  CRYPTTAB="$TMPDIR/crypttab"
  touch "$CRYPTTAB"
  LUKS_SH="$(resolve usr/lib/yubiOS/enroll-luks.sh)"
  export YUBIOS_LIB_SH
  YUBIOS_LIB_SH="$(resolve usr/lib/yubiOS/lib.sh)"
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  D="$YUBIOS_DEV_DIR"
  export YUBIOS_TEST_ALLOW_NONROOT=1
  export YUBIOS_BOOT_DISK="$D/mmcblk1"
  export YUBIOS_CRYPTTAB="$CRYPTTAB"
  export YUBIOS_RUN_DIR="$TMPDIR/run"
  export YUBIOS_STATE_DIR="$TMPDIR/state"
  export YUBIOS_LIBEXEC_DIR="$FAKE_DIR/libexec"
  mkdir -p "$YUBIOS_LIBEXEC_DIR"
  printf '#!/bin/bash\necho "ab-etc-merge $*" >> "$FAKE_LOG"\n' > "$YUBIOS_LIBEXEC_DIR/ab-etc-merge.sh"
  chmod +x "$YUBIOS_LIBEXEC_DIR/ab-etc-merge.sh"
  export LABELS="$FAKE_DIR/labels" BACKING="$FAKE_DIR/crypt.backing"
  : > "$LABELS"
  echo "$D/mmcblk2p3" > "$FAKE_DIR/blkid.luks"
  export PV_VG_FILE="$FAKE_DIR/pv_vg"
  echo lvm > "$PV_VG_FILE"
  export HOME_SRC_FILE="$FAKE_DIR/home_src"
  echo /dev/mapper/lvm-yubios--root > "$HOME_SRC_FILE"

  fake_stub fido2-token 'echo "/dev/hidraw1: vendor=0x1050, product=0x0407 (Yubico YubiKey OTP+FIDO+CCID)"'
  fake_stub sleep 'exit 0'
  fake_stub udevadm 'exit 0'
  fake_stub partx 'exit 0'
  fake_stub partprobe 'exit 0'
  fake_stub wipefs 'exit 0'
  fake_stub mkfs.ext4 'exit 0'
  fake_stub mount 'exit 0'
  fake_stub umount 'exit 0'
  fake_stub systemctl 'exit 0'
  fake_stub systemd-cryptenroll 'echo "mock: enrolled"; exit 0'
  fake_stub findmnt 'case "$*" in *"/var/home"*) cat "$HOME_SRC_FILE" ;; esac; exit 0'
  fake_stub blkid '
case "$*" in
  *"TYPE=crypto_LUKS"*) cat "$FAKE_DIR/blkid.luks" ;;
  *"-s LABEL"*) awk -v d="${@: -1}" '"'"'$1 == d {print $2}'"'"' "$LABELS" ;;
  *"-s UUID"*) echo "1111aaaa-2222-3333-4444-555566667777" ;;
esac
exit 0'
  # sfdisk --append on the boot disk creates p3 (and records stdin).
  fake_stub sfdisk 'cat > "$FAKE_DIR/sfdisk.stdin"
echo "mmcblk1p3|mmcblk1|part|||" >> "$FAKE_BLK_TABLE"
touch "$YUBIOS_DEV_DIR/mmcblk1p3"'
  fake_stub cryptsetup '
case "$1" in
  luksFormat) dev=""; lbl=""; prev=""
    for a in "$@"; do [ "$prev" = --label ] && lbl="$a"; case "$a" in /*) [ -z "$dev" ] && dev="$a" ;; esac; prev="$a"; done
    echo "$dev $lbl" >> "$LABELS" ;;
  open) for a in "$@"; do case "$a" in /*) [ -e "$a" ] && { echo "$a" > "$BACKING"; break; } ;; esac; done
    touch "$YUBIOS_DEV_DIR/mapper/crypt" ;;
  status) [ -e "$YUBIOS_DEV_DIR/mapper/crypt" ] && echo "  device:  $(cat "$BACKING" 2>/dev/null)" ;;
  luksDump) echo "Tokens: 0: systemd-recovery" ;;
esac
exit 0'
  fake_stub systemd-cryptsetup 'echo "$3" > "$BACKING"; touch "$YUBIOS_DEV_DIR/mapper/crypt"; exit 0'
  fake_stub lvm '
case "$1" in
  pvs) cat "$PV_VG_FILE" ;;
  vgs) [ "$(tr -d "[:space:]" < "$PV_VG_FILE")" = lvm ] || exit 5 ;;
  lvcreate) n=""; prev=""
    for a in "$@"; do [ "$prev" = -n ] && n="$a"; prev="$a"; done
    [ -z "$n" ] || touch "$YUBIOS_DEV_DIR/lvm/$n" ;;
esac
exit 0'
}

teardown() { rm -rf "$TMPDIR"; }

# ── existing crypttab guard tests ─────────────────────────────────────────

@test "crypttab gets fido2-device=auto appended for new LUKS UUID" {
  LUKS_UUID="abc-def-123"
  echo "" > "$CRYPTTAB"
  echo "luks0 UUID=$LUKS_UUID none luks,fido2-device=auto" >> "$CRYPTTAB"
  run grep -c "fido2-device=auto" "$CRYPTTAB"
  [ "$output" -ge 1 ]
}

@test "crypttab not duplicated if fido2-device=auto already present" {
  echo "luks0 UUID=abc-123 none luks,fido2-device=auto" > "$CRYPTTAB"
  if ! grep -q "fido2-device=auto" "$CRYPTTAB"; then
    echo "luks0 UUID=abc-123 none luks,fido2-device=auto" >> "$CRYPTTAB"
  fi
  run grep -c "fido2-device=auto" "$CRYPTTAB"
  [ "$output" -eq 1 ]
}

# ── fvf47 multi-disk scoping ──────────────────────────────────────────────

@test "fvf47: foreign Ubuntu LUKS on eMMC mmcblk2p3 is ignored; p3 is created on boot disk mmcblk1" {
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"Ignoring foreign LUKS $D/mmcblk2p3 (not on boot disk $D/mmcblk1)"* ]]
  [[ "$output" == *"LUKS2 partition: $D/mmcblk1p3"* ]]
  grep -q "sfdisk --append --no-reread --force $D/mmcblk1" "$FAKE_LOG"
  grep -qx 'type=ca7d7ccb-63ed-4c53-861c-1742536059cc, name="yubiOS-luks"' "$FAKE_DIR/sfdisk.stdin"
  grep -q "cryptsetup luksFormat --batch-mode --type luks2 --label yubiOS-luks $D/mmcblk1p3" "$FAKE_LOG"
  grep -q "cryptsetup open --key-file=$YUBIOS_RUN_DIR/luks-bootstrap.key $D/mmcblk1p3 crypt" "$FAKE_LOG"
  # nothing ever touches the eMMC volume
  run ! grep -E '^(cryptsetup|systemd-cryptsetup|systemd-cryptenroll|wipefs|sfdisk).*mmcblk2' "$FAKE_LOG"
  run ! grep -q 'b921b045-1df0-41c3-af44-4c6f280d3fae' "$FAKE_DIR/sfdisk.stdin"
}

@test "FIDO2 device is the CTAP HID from fido2-token -L (hidraw1), not the OTP keyboard" {
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [[ "$output" == *"Using FIDO2 device: /dev/hidraw1"* ]]
}

@test "existing non-yubiOS p3 on the boot disk is refused, never luksFormat-ed" {
  echo 'mmcblk1p3|mmcblk1|part|ext4|data|data' >> "$FAKE_BLK_TABLE"
  touch "$D/mmcblk1p3"
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [ "$status" -ne 0 ]
  [[ "$output" == *"Refusing to overwrite existing non-yubiOS partition $D/mmcblk1p3 on boot disk $D/mmcblk1"* ]]
  run ! grep -q '^sfdisk' "$FAKE_LOG"
  run ! grep -q 'luksFormat' "$FAKE_LOG"
}

@test "existing yubiOS-luks p3 is reopened as crypt via FIDO2 and VG lvm is required" {
  echo 'mmcblk1p3|mmcblk1|part|crypto_LUKS|yubiOS-luks|yubiOS-luks' >> "$FAKE_BLK_TABLE"
  touch "$D/mmcblk1p3" "$D/lvm/yubios-root"
  echo "$D/mmcblk1p3 yubiOS-luks" >> "$LABELS"
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"LUKS2 partition: $D/mmcblk1p3"* ]]
  grep -q "systemd-cryptsetup attach crypt $D/mmcblk1p3 - fido2-device=auto" "$FAKE_LOG"
  run ! grep -q '^sfdisk' "$FAKE_LOG"
  run ! grep -q 'luksFormat' "$FAKE_LOG"
}

@test "crypt holding a foreign VG (ubuntu-vg) fails closed" {
  echo 'mmcblk1p3|mmcblk1|part|crypto_LUKS|yubiOS-luks|yubiOS-luks' >> "$FAKE_BLK_TABLE"
  touch "$D/mmcblk1p3"
  echo ubuntu-vg > "$PV_VG_FILE"
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [ "$status" -ne 0 ]
  [[ "$output" == *"/dev/mapper/crypt holds VG 'ubuntu-vg' (expected 'lvm')"* ]]
}

@test "already-open /dev/mapper/crypt backed by the eMMC volume is refused" {
  touch "$D/mapper/crypt"
  echo "$D/mmcblk2p3" > "$BACKING"
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [ "$status" -ne 0 ]
  [[ "$output" == *"/dev/mapper/crypt is already open on"*"mmcblk2p3"* ]]
  run ! grep -q 'luksFormat' "$FAKE_LOG"
}

@test "unresolvable boot disk fails closed (no hard-coded mmcblk1/mmcblk0 fallback)" {
  unset YUBIOS_BOOT_DISK
  fake_stub findmnt 'exit 1'
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [ "$status" -ne 0 ]
  [[ "$output" == *"Cannot determine the boot disk"* ]]
  run ! grep -qE '^(sfdisk|cryptsetup)' "$FAKE_LOG"
  run ! grep -q 'mmcblk1 /dev/mmcblk0' "$LUKS_SH"
}

@test "an explicit foreign LUKS argument (/dev/mmcblk2p3) is refused before any keyslot is added" {
  run bash "$LUKS_SH" "$D/mmcblk2p3" <<< "Y"
  [ "$status" -ne 0 ]
  [[ "$output" == *"not on the boot disk"* ]]
  run ! grep -q '^systemd-cryptenroll' "$FAKE_LOG"
  [ ! -s "$CRYPTTAB" ]
}

@test "full enrollment writes one crypt crypttab line, starts the overlay and marks .luks-enrolled 0644" {
  echo 'mmcblk1p3|mmcblk1|part|crypto_LUKS|yubiOS-luks|yubiOS-luks' >> "$FAKE_BLK_TABLE"
  touch "$D/mmcblk1p3" "$D/lvm/yubios-root"
  echo "$D/mmcblk1p3 yubiOS-luks" >> "$LABELS"
  echo "crypt UUID=deadbeef none fido2-device=auto" > "$CRYPTTAB"
  run bash "$LUKS_SH" <<< "Y"
  [ "$status" -eq 0 ]
  [ "$(grep -c '^crypt[[:space:]]' "$CRYPTTAB")" -eq 1 ]
  grep -qx 'crypt UUID=1111aaaa-2222-3333-4444-555566667777 none fido2-device=auto,fido2-with-client-pin=yes,fido2-with-user-presence=yes,discard' "$CRYPTTAB"
  grep -qE '^(systemctl start yubiOS-lvm-usr-overlay.service|ab-etc-merge)' "$FAKE_LOG"
  [ "$(stat -c %a "$YUBIOS_STATE_DIR/.luks-enrolled")" = 644 ]
  [[ "$output" == *"FIDO2 disk encryption enrolled on $D/mmcblk1p3"* ]]
}

@test "no success banner and no .luks-enrolled when /var/home is not the yubios-root LV" {
  echo 'mmcblk1p3|mmcblk1|part|crypto_LUKS|yubiOS-luks|yubiOS-luks' >> "$FAKE_BLK_TABLE"
  touch "$D/mmcblk1p3" "$D/lvm/yubios-root"
  echo "$D/mmcblk1p3 yubiOS-luks" >> "$LABELS"
  echo /dev/mmcblk1p2 > "$HOME_SRC_FILE"
  run bash "$LUKS_SH" <<< "Y"
  [ "$status" -ne 0 ]
  [[ "$output" == *"/var/home is not mounted from /dev/lvm/yubios-root"* ]]
  [[ "$output" != *"FIDO2 disk encryption enrolled"* ]]
  [ ! -e "$YUBIOS_STATE_DIR/.luks-enrolled" ]
}

@test "enroll-luks.sh keeps the /dev/mapper/crypt mapper name and the Linux LUKS partition type" {
  grep -q 'cryptsetup open --key-file="$keyfile" "$p_luks" crypt' "$LUKS_SH"
  grep -q 'echo "crypt UUID=${LUKS_UUID} none' "$LUKS_SH"
  grep -q 'LUKS_TYPE_GUID="ca7d7ccb-63ed-4c53-861c-1742536059cc"' "$LUKS_SH"
  run ! grep -q 'yubiOS-crypt' "$LUKS_SH"
}

# ── Wave 2B: yubios-var LV for OCI + podman storage ───────────────────────

@test "Wave 2B: fresh provisioning carves usr_a 1%, usr_b 1%, yubios-var 12%, yubios-root 84% (2%VG free)" {
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [ "$status" -eq 0 ]
  mapfile -t lvs < <(grep '^lvm lvcreate' "$FAKE_LOG")
  [ "${#lvs[@]}" -eq 4 ]
  [ "${lvs[0]}" = "lvm lvcreate -Wy -Zy -y -l 1%VG -n usr_a lvm" ]
  [ "${lvs[1]}" = "lvm lvcreate -Wy -Zy -y -l 1%VG -n usr_b lvm" ]
  [ "${lvs[2]}" = "lvm lvcreate -Wy -Zy -y -l 12%VG -n yubios-var lvm" ]
  [ "${lvs[3]}" = "lvm lvcreate -Wy -Zy -y -l 84%VG -n yubios-root lvm" ]
  total=0
  for l in "${lvs[@]}"; do p="${l#* -l }"; total=$((total + ${p%%\%VG*})); done
  [ "$total" -eq 98 ]
  [ -e "$D/lvm/yubios-var" ] && [ -e "$D/lvm/yubios-root" ]
}

@test "Wave 2B: yubios-var gets ext4 with a 64 MiB journal, 1% reserve and no discard; other mkfs lines unchanged" {
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [ "$status" -eq 0 ]
  grep -qx "mkfs.ext4 -F -J size=64 -m 1 -E nodiscard,lazy_itable_init=1 -L yubios-var $D/lvm/yubios-var" "$FAKE_LOG"
  grep -qx "mkfs.ext4 -F -J size=64 -E nodiscard,lazy_itable_init=1 -L yubios-root $D/lvm/yubios-root" "$FAKE_LOG"
  grep -qx "mkfs.ext4 -F -O verity,^has_journal -E nodiscard,lazy_itable_init=1 -L yubiOS_usr_a $D/lvm/usr_a" "$FAKE_LOG"
  grep -qx "mkfs.ext4 -F -O verity,^has_journal -E nodiscard,lazy_itable_init=1 -L yubiOS_usr_b $D/lvm/usr_b" "$FAKE_LOG"
  # the var LV is formatted after it was created and never before
  [ "$(grep -n 'lvcreate.*-n yubios-var' "$FAKE_LOG" | cut -d: -f1)" -lt "$(grep -n 'mkfs.ext4.*-L yubios-var' "$FAKE_LOG" | cut -d: -f1)" ]
  run ! grep -qE 'lvcreate.* -l 96%VG' "$LUKS_SH"
}

@test "Wave 2B: reopening an existing pre-Wave-2B VG (no yubios-var) never creates or formats LVs" {
  echo 'mmcblk1p3|mmcblk1|part|crypto_LUKS|yubiOS-luks|yubiOS-luks' >> "$FAKE_BLK_TABLE"
  touch "$D/mmcblk1p3" "$D/lvm/yubios-root"
  echo "$D/mmcblk1p3 yubiOS-luks" >> "$LABELS"
  YUBIOS_ENROLL_LUKS_PHASE=ensure-only run bash "$LUKS_SH"
  [ "$status" -eq 0 ]
  run ! grep -q 'lvcreate' "$FAKE_LOG"
  run ! grep -q '^mkfs.ext4' "$FAKE_LOG"
  [ ! -e "$D/lvm/yubios-var" ]
}
