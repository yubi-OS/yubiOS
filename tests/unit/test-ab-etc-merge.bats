#!/usr/bin/env bats
# Unit tests for usr/lib/yubiOS/ab-etc-merge.sh (yubiOS-lvm-usr-overlay.service).
# fvf46/fvf47 RC-5: /etc housekeeping must run before (and without) the
# /dev/mapper/crypt early return, and a crypt holding a foreign VG (fvf47
# Ubuntu 'ubuntu-vg') must fail the unit instead of silently "Finishing".
# Hermetic: the script's absolute /etc /var /dev /usr /run paths are re-rooted
# under $BATS_TEST_TMPDIR/root and every system tool is a PATH stub.
# shellcheck disable=SC2016

bats_require_minimum_version 1.5.0

resolve() {
  if [ -f "$1" ]; then printf '%s/%s\n' "$(pwd -P)" "$1"; else printf '/%s\n' "$1"; fi
}

setup() {
  AB_SH="$(resolve usr/lib/yubiOS/ab-etc-merge.sh)"
  W="$BATS_TEST_TMPDIR"
  R="$W/root"
  export LOG="$W/calls.log" PV_VG_FILE="$W/pv_vg"
  : > "$LOG"
  : > "$PV_VG_FILE"
  mkdir -p "$W/bin" "$R/etc/yubico" "$R/etc/pam.d" "$R/usr/lib/pam.d" "$R/var/lib/yubiOS" "$R/dev/mapper" "$R/usr/lib"
  sed 's#\([^A-Za-z0-9_.$}/-]\)/\(etc\|var\|dev\|usr\|run\)/#\1'"$R"'/\2/#g' "$AB_SH" > "$W/ab.sh"
  stub() { printf '#!/bin/bash\necho "%s $*" >> "$LOG"\n%s\n' "$1" "$2" > "$W/bin/$1"; chmod +x "$W/bin/$1"; }
  stub udevadm 'exit 0'
  stub sleep 'exit 0'
  stub systemctl 'exit 0'
  stub e2fsck 'exit 0'
  stub mount 'exit 0'
  stub lvm '[ "$1" = pvs ] && cat "$PV_VG_FILE"; exit 0'
  stub date 'if [ "$1" = -s ]; then exit 0; fi; exec /bin/date "$@"'
  export PATH="$W/bin:$PATH"
  export YUBIOS_IMA_DIR="$W/no-ima" YUBIOS_ETC_DIR="$R/etc"
}

@test "re-rooting covers every absolute system path the script touches" {
  run bash -c "grep -v '^[[:space:]]*#' '$W/ab.sh' | sed 's#$R/#R/#g' | grep -nE '(^|[[:space:]\"(])/(etc|var|dev|run)/'"
  [ "$status" -ne 0 ]
}

@test "/etc housekeeping and the PAM-U2F marker run before the /dev/mapper/crypt early return" {
  # static order in the shipped script
  crypt="$(grep -n 'if \[ ! -e /dev/mapper/crypt \]' "$AB_SH" | head -n1 | cut -d: -f1)"
  for marker in 'yubiOS-system-auth "$pam_target"' '/var/lib/yubiOS/.pam-u2f-enrolled' 'kernel/install.d/$khook' 'Keep the signed IMA custom policy' 'yubios_clock_floor$'; do
    line="$(grep -n -- "$marker" "$AB_SH" | head -n1 | cut -d: -f1)"
    [ -n "$line" ] && [ "$line" -lt "$crypt" ]
  done
  # and at runtime, with no /dev/mapper/crypt at all
  printf 'auth required pam_u2f.so\n' > "$R/usr/lib/pam.d/yubiOS-system-auth"
  printf 'stale\n' > "$R/etc/pam.d/system-auth"
  printf 'zed:K1,P1\nyubios:K2,P2\n# c\n' > "$R/etc/yubico/u2f_keys"
  chmod 600 "$R/etc/yubico/u2f_keys"
  run bash "$W/ab.sh"
  [ "$status" -eq 0 ]
  cmp "$R/usr/lib/pam.d/yubiOS-system-auth" "$R/etc/pam.d/system-auth"
  cmp "$R/usr/lib/pam.d/yubiOS-system-auth" "$R/etc/pam.d/password-auth"
  [ "$(cat "$R/var/lib/yubiOS/.pam-u2f-enrolled")" = "$(printf 'yubios\nzed')" ]
  [ "$(stat -c %a "$R/var/lib/yubiOS/.pam-u2f-enrolled")" = 644 ]
  run ! grep -q '^lvm' "$LOG"
}

@test "foreign VG on /dev/mapper/crypt (ubuntu-vg) fails the unit and mounts nothing" {
  touch "$R/dev/mapper/crypt"
  echo "  ubuntu-vg" > "$PV_VG_FILE"
  run bash "$W/ab.sh"
  [ "$status" -eq 1 ]
  [[ "$output" == *"/dev/mapper/crypt holds foreign VG 'ubuntu-vg' (expected 'lvm'); refusing overlay mount"* ]]
  run ! grep -q '^mount' "$LOG"
  run ! grep -q 'vgchange' "$LOG"
}

@test "no VG lvm on an enrolled device exits 1; on a non-LVM test crypt (not enrolled) exits 0" {
  touch "$R/dev/mapper/crypt"
  run bash "$W/ab.sh"
  [ "$status" -eq 0 ]
  [[ "$output" == *"LUKS enrollment has not completed; skipping overlay mount"* ]]
  [ "$(grep -c 'lvm vgchange -ay lvm' "$LOG")" -le 10 ]
  touch "$R/var/lib/yubiOS/.luks-enrolled"
  run bash "$W/ab.sh"
  [ "$status" -eq 1 ]
  [[ "$output" == *"VG 'lvm' (usr_a/usr_b) not found inside "*"/dev/mapper/crypt on an enrolled device"* ]]
}

@test "clock floor: /usr/lib/clock-epoch newer than the system clock moves the clock forward" {
  future=$(( $(/bin/date +%s) + 86400 ))
  touch -d "@$future" "$R/usr/lib/clock-epoch"
  run bash "$W/ab.sh"
  [ "$status" -eq 0 ]
  grep -qx "date -s @$((future + 1))" "$LOG"
}

@test "clock floor never winds the clock backwards" {
  touch -d "@1700000000" "$R/usr/lib/clock-epoch"
  run bash "$W/ab.sh"
  [ "$status" -eq 0 ]
  run ! grep -q '^date -s' "$LOG"
}

@test "LVs are fsck'ed (e2fsck -p) before mounting and the unit keeps the crypt mapper name" {
  grep -q 'e2fsck -p "$lv"' "$AB_SH"
  [ "$(grep -n 'e2fsck -p "$lv"' "$AB_SH" | cut -d: -f1)" -lt "$(grep -n 'mount -o rw "$USR_A"' "$AB_SH" | cut -d: -f1)" ]
  U="$(resolve usr/lib/systemd/system/yubiOS-lvm-usr-overlay.service)"
  grep -qx 'ConditionPathExists=/dev/mapper/crypt' "$U"
  grep -qx 'ExecStart=/usr/lib/yubiOS/ab-etc-merge.sh' "$U"
}

# ── Wave 2B: yubios-var LV carries /var/lib/yubiOS/oci and /var/lib/containers ──

# The yubios-var block of Part 2 (bind helper + the [ -b ] guarded mount), re-rooted
# like the whole script above. Plain files stand in for block devices here, so the
# extracted copy tests -e where the shipped script tests -b (asserted separately).
var_block() {
  sed -n '/^yubios_bind_var_bulk() {/,/^# .*home now holds the LV/p' "$W/ab.sh" \
    | sed 's#\[ -b "\$YUBIOS_VAR_LV" \]#[ -e "$YUBIOS_VAR_LV" ]#' > "$W/var-block.sh"
  [ -s "$W/var-block.sh" ]
  grep -qF '[ -e "$YUBIOS_VAR_LV" ]' "$W/var-block.sh"
  export MOUNTED="$W/mounted" YUBIOS_VAR_LV="$R/dev/lvm/yubios-var"
  : > "$MOUNTED"
  mkdir -p "$R/dev/lvm" "$R/run" "$R/var/lib/yubiOS/oci" "$R/var/lib/containers"
  stub mountpoint '[ "$1" = -q ] && shift; grep -qxF -- "$1" "$MOUNTED"'
  stub mount 'if [ "${MOUNT_RC:-0}" = 0 ]; then echo "${@: -1}" >> "$MOUNTED"; fi; exit "${MOUNT_RC:-0}"'
}

run_var_block() {
  run bash -c "set -euo pipefail; . '$W/var-block.sh'"
}

@test "Wave 2B: the shipped script guards the yubios-var block with a block-device test after /var/home" {
  grep -qF 'YUBIOS_VAR_LV="/dev/lvm/yubios-var"' "$AB_SH"
  v="$(grep -n '^if \[ -b "\$YUBIOS_VAR_LV" \]; then$' "$AB_SH" | cut -d: -f1)"
  h="$(grep -n 'if \[ -b "\$YUBIOS_ROOT_LV" \]; then' "$AB_SH" | cut -d: -f1)"
  e="$(grep -n '^# ADR-035 end' "$AB_SH" | cut -d: -f1)"
  [ -n "$v" ] && [ "$e" -lt "$h" ] && [ "$h" -lt "$v" ]
  grep -qF 'yubios_bind_var_bulk "/run/yubiOS/var-bulk/oci" "/var/lib/yubiOS/oci" index.json' "$AB_SH"
  grep -qF 'yubios_bind_var_bulk "/run/yubiOS/var-bulk/containers" "/var/lib/containers" ""' "$AB_SH"
  bash -n "$AB_SH"
}

@test "Wave 2B: yubios-var is fsck'ed, mounted, and p2 OCI + podman data migrates before the bind mounts" {
  var_block
  touch "$YUBIOS_VAR_LV"
  mkdir -p "$R/var/lib/yubiOS/oci/blobs/sha256" "$R/var/lib/containers/storage/overlay"
  printf '{"schemaVersion":2}\n' > "$R/var/lib/yubiOS/oci/index.json"
  printf 'layer\n' > "$R/var/lib/yubiOS/oci/blobs/sha256/aa"
  printf 'h\n' > "$R/var/lib/yubiOS/oci/.lock"
  printf 'db\n' > "$R/var/lib/containers/storage/db.sql"
  run_var_block
  [ "$status" -eq 0 ]
  B="$R/run/yubiOS/var-bulk"
  # copied onto the LV, hidden files included
  [ "$(cat "$B/oci/index.json")" = '{"schemaVersion":2}' ]
  [ "$(cat "$B/oci/blobs/sha256/aa")" = layer ]
  [ "$(cat "$B/oci/.lock")" = h ]
  [ "$(cat "$B/containers/storage/db.sql")" = db ]
  [ "$(stat -c %a "$B/oci")" = 755 ] && [ "$(stat -c %a "$B/containers")" = 755 ]
  # p2 copies are gone, so nothing hides under the bind mounts
  [ -z "$(ls -A "$R/var/lib/yubiOS/oci")" ]
  [ -z "$(ls -A "$R/var/lib/containers")" ]
  cat "$LOG"
  mapfile -t calls < <(grep -E '^(e2fsck|mount) ' "$LOG")
  [ "${calls[0]}" = "e2fsck -p $YUBIOS_VAR_LV" ]
  [ "${calls[1]}" = "mount -o noatime,noinit_itable $YUBIOS_VAR_LV $B" ]
  [ "${calls[2]}" = "mount --bind $B/oci $R/var/lib/yubiOS/oci" ]
  [ "${calls[3]}" = "mount --bind $B/containers $R/var/lib/containers" ]
  [ "${#calls[@]}" -eq 4 ]
}

@test "Wave 2B: an OCI repo already on the LV is kept; stale p2 data is dropped, and a second run is a no-op" {
  var_block
  touch "$YUBIOS_VAR_LV"
  B="$R/run/yubiOS/var-bulk"
  mkdir -p "$B/oci" "$B/containers/storage"
  printf 'lv\n' > "$B/oci/index.json"
  printf 'lv\n' > "$B/containers/storage/db.sql"
  printf 'p2\n' > "$R/var/lib/yubiOS/oci/index.json"
  printf 'p2\n' > "$R/var/lib/containers/stale"
  run_var_block
  [ "$status" -eq 0 ]
  [ "$(cat "$B/oci/index.json")" = lv ]
  [ ! -e "$B/containers/stale" ]
  [ -z "$(ls -A "$R/var/lib/yubiOS/oci")" ]
  [ -z "$(ls -A "$R/var/lib/containers")" ]
  [ "$(grep -c '^mount --bind' "$LOG")" -eq 2 ]
  : > "$LOG"
  run_var_block
  [ "$status" -eq 0 ]
  run grep -E '^(e2fsck|mount) ' "$LOG"
  [ "$status" -ne 0 ]
}

@test "Wave 2B: without /dev/lvm/yubios-var (pre-Wave-2B card) the block mounts nothing and leaves p2 data in place" {
  var_block
  printf 'p2\n' > "$R/var/lib/yubiOS/oci/index.json"
  run_var_block
  [ "$status" -eq 0 ]
  [ ! -e "$R/run/yubiOS/var-bulk" ]
  [ "$(cat "$R/var/lib/yubiOS/oci/index.json")" = p2 ]
  run grep -E '^(e2fsck|mount|mountpoint) ' "$LOG"
  [ "$status" -ne 0 ]
}

@test "Wave 2B: a yubios-var that will not mount warns and keeps OCI + podman storage on p2 (unit still succeeds)" {
  var_block
  touch "$YUBIOS_VAR_LV"
  printf 'p2\n' > "$R/var/lib/yubiOS/oci/index.json"
  MOUNT_RC=32 run bash -c "set -euo pipefail; . '$W/var-block.sh'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"cannot mount $YUBIOS_VAR_LV; OCI and podman storage stay on p2"* ]]
  [ "$(cat "$R/var/lib/yubiOS/oci/index.json")" = p2 ]
  run grep -q '^mount --bind' "$LOG"
  [ "$status" -ne 0 ]
}
