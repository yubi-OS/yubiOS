#!/usr/bin/env bats
# Unit tests for usr/lib/yubiOS/ab-etc-merge.sh (yubiOS-lvm-usr-overlay.service).
# fvf46/fvf47 RC-5: /etc housekeeping must run before (and without) the
# /dev/mapper/crypt early return, and a crypt holding a foreign VG (fvf47
# Ubuntu 'ubuntu-vg') must fail the unit instead of silently "Finishing".
# Hermetic: the script's absolute /etc /var /dev /usr /run paths are re-rooted
# under $BATS_TEST_TMPDIR/root and every system tool is a PATH stub.
# shellcheck disable=SC2016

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
  ! grep -q '^lvm' "$LOG"
}

@test "foreign VG on /dev/mapper/crypt (ubuntu-vg) fails the unit and mounts nothing" {
  touch "$R/dev/mapper/crypt"
  echo "  ubuntu-vg" > "$PV_VG_FILE"
  run bash "$W/ab.sh"
  [ "$status" -eq 1 ]
  [[ "$output" == *"/dev/mapper/crypt holds foreign VG 'ubuntu-vg' (expected 'lvm'); refusing overlay mount"* ]]
  ! grep -q '^mount' "$LOG"
  ! grep -q 'vgchange' "$LOG"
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
  ! grep -q '^date -s' "$LOG"
}

@test "LVs are fsck'ed (e2fsck -p) before mounting and the unit keeps the crypt mapper name" {
  grep -q 'e2fsck -p "$lv"' "$AB_SH"
  [ "$(grep -n 'e2fsck -p "$lv"' "$AB_SH" | cut -d: -f1)" -lt "$(grep -n 'mount -o rw "$USR_A"' "$AB_SH" | cut -d: -f1)" ]
  U="$(resolve usr/lib/systemd/system/yubiOS-lvm-usr-overlay.service)"
  grep -qx 'ConditionPathExists=/dev/mapper/crypt' "$U"
  grep -qx 'ExecStart=/usr/lib/yubiOS/ab-etc-merge.sh' "$U"
}
