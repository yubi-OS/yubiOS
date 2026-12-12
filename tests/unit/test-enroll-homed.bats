#!/usr/bin/env bats
# enroll-homed.sh (fvf47 B4): once LUKS is enrolled, never fall back to a loopback
# home on the 8 GiB root partition when /var/home is not the yubios-root LV.
# shellcheck disable=SC2016

setup() {
  HOMED_SH="$PWD/usr/lib/yubiOS/enroll-homed.sh"
  [ -f "$HOMED_SH" ] || HOMED_SH=/usr/lib/yubiOS/enroll-homed.sh
  W="$BATS_TEST_TMPDIR"
  mkdir -p "$W/bin" "$W/state"
  export LOG="$W/calls.log" HOME_SRC_FILE="$W/home_src"
  : > "$LOG"
  for t in findmnt homectl systemctl lvm mount; do
    printf '#!/bin/bash\necho "%s $*" >> "$LOG"\n%s\n' "$t" \
      "$([ "$t" = findmnt ] && echo 'cat "$HOME_SRC_FILE"; exit 0' || echo 'exit 0')" > "$W/bin/$t"
    chmod +x "$W/bin/$t"
  done
  export PATH="$W/bin:$PATH" YUBIOS_STATE_DIR="$W/state"
}

@test "LUKS enrolled but /var/home on the root partition: refuse before homectl create" {
  [ -e /dev/mapper/crypt ] && skip "host has a real /dev/mapper/crypt"
  touch "$W/state/.luks-enrolled"
  echo /dev/mmcblk1p2 > "$HOME_SRC_FILE"
  run bash "$HOMED_SH" yubios
  [ "$status" -ne 0 ]
  [[ "$output" == *"LUKS is enrolled but /var/home is not mounted from /dev/lvm/yubios-root"* ]]
  ! grep -q '^homectl' "$LOG"
  ! grep -q '^systemctl' "$LOG"
}

@test "LUKS enrolled and /var/home is not mounted at all: refuse" {
  [ -e /dev/mapper/crypt ] && skip "host has a real /dev/mapper/crypt"
  touch "$W/state/.luks-enrolled"
  : > "$HOME_SRC_FILE"
  run bash "$HOMED_SH" yubios
  [ "$status" -ne 0 ]
  ! grep -q '^homectl create' "$LOG"
}

@test "homed log line matches --luks-discard=no and the marker is written 0644" {
  grep -q 'online discard=no, offline discard=no' "$HOMED_SH"
  ! grep -q 'online discard=yes' "$HOMED_SH"
  grep -qF 'install -m 0644 /dev/null "${YUBIOS_STATE_DIR:-/var/lib/yubiOS}/.homed-enrolled"' "$HOMED_SH"
}
