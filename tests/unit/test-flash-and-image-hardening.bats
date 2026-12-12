#!/usr/bin/env bats
# fvf46/fvf47 companion fixes (no hardware, no root):
#   - scripts/flash-device-e2e.sh: eMMC guard (device/type == MMC or <disk>boot0) and the
#     stale p3 LUKS2 header wipe after p2
#   - Containerfile / Containerfile.dev / yubiOS-bake.hcl: go-w stripping + assertion,
#     no /etc copy of yubios-uki-install.service, clock-epoch, zram, Python env prefix,
#     no --quiet
#   - Containerfile.dev: yubios-dev-serial-getty-generator replaces the static
#     ttyAMA0/ttyS0/ttyS2 getty.target.wants links (45 s dev-tty*.device timeouts)
# shellcheck disable=SC2016

resolve() {
  if [ -f "$1" ]; then printf '%s/%s\n' "$(pwd -P)" "$1"; else printf '/%s\n' "$1"; fi
}

setup() {
  FLASH_SH="$(resolve scripts/flash-device-e2e.sh)"
  CF="$(resolve Containerfile)"
  CFD="$(resolve Containerfile.dev)"
  BAKE="$(resolve yubiOS-bake.hcl)"
  S="$BATS_TEST_TMPDIR/sysroot"
  mkdir -p "$S/sys/block" "$S/dev"
}

fake_mmc() { # name type
  mkdir -p "$S/sys/block/$1/device"
  [ -z "$2" ] || echo "$2" > "$S/sys/block/$1/device/type"
}

# ── flash-device-e2e.sh eMMC guard ────────────────────────────────────────

@test "flash guard refuses an eMMC whose device/type is MMC (RockPro64 mmcblk2)" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  fake_mmc mmcblk2 MMC
  FLASH_SYSFS_ROOT="$S" FLASH_DEV_ROOT="$S" run bash "$FLASH_SH" --guard-emmc /dev/mmcblk2
  [ "$status" -ne 0 ]
  [[ "$output" == *"REFUSING: /dev/mmcblk2 is an onboard eMMC (mmcblk2)"* ]]
  FLASH_SYSFS_ROOT="$S" FLASH_DEV_ROOT="$S" run bash "$FLASH_SH" --guard-emmc /dev/mmcblk2p3
  [ "$status" -ne 0 ]
  [[ "$output" == *"onboard eMMC (mmcblk2)"* ]]
}

@test "flash guard refuses a disk that exposes <disk>boot0 even without a type attribute" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  fake_mmc mmcblk3 ""
  touch "$S/dev/mmcblk3boot0"
  FLASH_SYSFS_ROOT="$S" FLASH_DEV_ROOT="$S" run bash "$FLASH_SH" --guard-emmc /dev/mmcblk3
  [ "$status" -ne 0 ]
  [[ "$output" == *"REFUSING"* ]]
}

@test "flash guard accepts an SD card (type SD) and a USB disk" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  fake_mmc mmcblk1 SD
  FLASH_SYSFS_ROOT="$S" FLASH_DEV_ROOT="$S" run bash "$FLASH_SH" --guard-emmc /dev/mmcblk1
  [ "$status" -eq 0 ]
  [[ "$output" == *"OK: /dev/mmcblk1 is not an eMMC"* ]]
  FLASH_SYSFS_ROOT="$S" FLASH_DEV_ROOT="$S" run bash "$FLASH_SH" --guard-emmc /dev/sdb
  [ "$status" -eq 0 ]
}

@test "guard_block_device calls the eMMC guard before any wipe" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  g="$(grep -n '^guard_block_device() {' "$FLASH_SH" | cut -d: -f1)"
  e="$(grep -n '^  guard_not_emmc "\$dev"$' "$FLASH_SH" | head -n1 | cut -d: -f1)"
  w="$(grep -n 'sudo wipefs -a "\$p1" "\$p2" "\$dev"' "$FLASH_SH" | head -n1 | cut -d: -f1)"
  [ -n "$e" ] && [ "$g" -lt "$e" ] && [ "$e" -lt "$w" ]
}

@test "stale p3 wipe: seek is the first MiB after p2 (fvf46 p3 start 17858560) and skipped on tiny cards" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  run bash "$FLASH_SH" --print-tail-wipe-seek 1081344 16777216 249737216
  [ "$status" -eq 0 ]
  [ "$output" = "8720" ]
  [ $((8720 * 2048)) -eq 17858560 ]
  run bash "$FLASH_SH" --print-tail-wipe-seek 1081344 16777216 $((17858560 + 1000))
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "flash wipes every old partition and zeroes the p3 region after repartitioning, before mkfs" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  grep -qF "for part in \$(lsblk -lnpo NAME,TYPE \"\$dev\"" "$FLASH_SH"
  t="$(grep -n '^  wipe_stale_tail "\$dev" "\$p2"$' "$FLASH_SH" | cut -d: -f1)"
  sf="$(grep -n 'sudo sfdisk --wipe always "\$dev"' "$FLASH_SH" | cut -d: -f1)"
  mk="$(grep -n 'mkfs.ext4 -F -q -O verity' "$FLASH_SH" | cut -d: -f1)"
  [ -n "$t" ] && [ "$sf" -lt "$t" ] && [ "$t" -lt "$mk" ]
  grep -qF 'sudo dd if=/dev/zero of="$dev" bs=1M count=16 seek="$seek" conv=fsync status=none' "$FLASH_SH"
}

# ── Containerfile / Containerfile.dev / bake hardening ────────────────────

@test "Containerfile no longer shadows yubios-uki-install.service from /etc" {
  [ -f "$CF" ] || skip "repo checkout not available"
  ! grep -qE '^COPY .* /etc/systemd/system/yubios-uki-install\.service' "$CF"
  grep -qE '^COPY usr/lib/systemd/system/yubios-uki-install\.service /usr/lib/systemd/system/yubios-uki-install\.service$' "$CF"
}

@test "Containerfile strips go-w after every COPY into /usr and asserts zero group/world-writable files" {
  [ -f "$CF" ] || skip "repo checkout not available"
  strip="$(grep -n 'chmod -R go-w "\$d"' "$CF" | head -n1 | cut -d: -f1)"
  [ -n "$strip" ]
  for c in $(grep -n '^COPY ' "$CF" | grep -v -- '--from=' | cut -d: -f1); do
    [ "$c" -lt "$strip" ]
  done
  [ "$strip" -lt "$(grep -n 'dracut --no-hostonly' "$CF" | cut -d: -f1)" ]
  grep -qF 'test -z "$(find /usr/lib/systemd /usr/lib/yubiOS /etc/systemd -xdev ! -type l -perm /022 -print -quit)"' "$CF"
  for d in /usr/lib/systemd /usr/lib/yubiOS /usr/lib/pam.d /usr/lib/dracut /usr/lib/udev /usr/lib/tmpfiles.d /usr/lib/repart.d /usr/lib/bootc /etc/systemd; do
    grep -qF " $d " "$CF"
  done
}

@test "Containerfile.dev strips go-w and asserts it; bake smoke checks assert it for prod and dev" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  grep -qF 'chmod -R go-w "$d"' "$CFD"
  grep -qF 'test -z "$(find /usr/lib/systemd /usr/lib/yubiOS /etc/systemd -xdev ! -type l -perm /022 -print -quit)"' "$CFD"
  [ "$(grep -cF '! find /usr/lib/systemd /usr/lib/yubiOS /etc/systemd -xdev ! -type l -perm /022 -print | grep -q .' "$BAKE")" -eq 2 ]
}

@test "Containerfile pins /usr/lib/clock-epoch to SOURCE_DATE_EPOCH and ships zram + user unit wiring" {
  [ -f "$CF" ] || skip "repo checkout not available"
  grep -qF 'touch -d "@${SOURCE_DATE_EPOCH:-1700000000}" /usr/lib/clock-epoch' "$CF"
  z="$(resolve usr/lib/systemd/zram-generator.conf)"
  grep -qx '\[zram0\]' "$z"
  grep -qx 'zram-size = min(ram / 2, 4096)' "$z"
  grep -qx 'compression-algorithm = zstd' "$z"
}

@test "every python3 invocation in Containerfile and Containerfile.dev carries PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0; no --quiet" {
  [ -f "$CF" ] || skip "repo checkout not available"
  run bash -c "grep -hE 'python3 (-c|-m|/)' '$CF' '$CFD' | grep -v 'PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3'"
  [ "$status" -ne 0 ]
  ! grep -q -- '--quiet' "$CF"
  ! grep -q -- '--quiet' "$CFD"
}

# ── yubios-dev-serial-getty-generator (Containerfile.dev) ──────────────────

gen_extract() {
  G="$BATS_TEST_TMPDIR/yubios-dev-serial-getty-generator"
  awk '/<<'"'"'GENERATOR'"'"'$/ {f=1; next} /^GENERATOR$/ {f=0} f' "$CFD" > "$G"
  chmod +x "$G"
  [ -s "$G" ]
  FS="$BATS_TEST_TMPDIR/fs"
  OUT="$BATS_TEST_TMPDIR/out"
  mkdir -p "$FS/sys/class/tty/console" "$FS/dev" "$OUT"
}

tty_dev() { # name [driver]
  touch "$FS/dev/$1"
  mkdir -p "$FS/sys/class/tty/$1/device"
  [ -z "${2:-}" ] || mkdir -p "$FS/sys/class/tty/$1/device/driver"
}

# The generator writes symlinks to /usr/lib/systemd/system/serial-getty@.service, which does not
# exist on the CI test container (Debian, no systemd): assert with -L (link exists), never -e
# (which follows the link and is false for a dangling symlink).
run_gen() { YUBIOS_SYSFS="$FS/sys" YUBIOS_DEVFS="$FS/dev" run sh "$G" "$OUT" "$OUT.early" "$OUT.late"; }

@test "Containerfile.dev ships the generator instead of static ttyAMA0/ttyS0/ttyS2 getty links" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  ! grep -qE 'ln -sf \.\./serial-getty@\.service' "$CFD"
  grep -qF 'install -m 0755 /dev/stdin /usr/lib/systemd/system-generators/yubios-dev-serial-getty-generator' "$CFD"
  grep -qF 'test -x /usr/lib/systemd/system-generators/yubios-dev-serial-getty-generator' "$CFD"
  grep -qF '! test -e /usr/lib/systemd/system/getty.target.wants/serial-getty@ttyAMA0.service' "$CFD"
  grep -qF -- '--autologin root' "$CFD"
}

@test "generator, fvf46 ROCK 5B: only ttyS2 (no ttyS0/ttyAMA0 nodes)" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  tty_dev ttyS2 driver
  tty_dev ttyS6 driver
  echo "tty0 ttyS2" > "$FS/sys/class/tty/console/active"
  run_gen
  [ "$status" -eq 0 ]
  [ "$(ls "$OUT/getty.target.wants")" = "serial-getty@ttyS2.service" ]
  [ "$(readlink "$OUT/getty.target.wants/serial-getty@ttyS2.service")" = /usr/lib/systemd/system/serial-getty@.service ]
}

@test "generator, fvf47 RockPro64: BT serdev ttyS0 has no /dev node and gets no getty" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  tty_dev ttyS2 driver
  echo "ttyS2" > "$FS/sys/class/tty/console/active"
  run_gen
  [ ! -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
  [ -L "$OUT/getty.target.wants/serial-getty@ttyS2.service" ]
}

@test "generator skips an unbound 8250 placeholder ttyS0 (node present, no driver)" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  tty_dev ttyS0
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ ! -e "$OUT/getty.target.wants" ] || [ -z "$(ls "$OUT/getty.target.wants")" ]
}

@test "generator keeps QEMU consoles: amd64 ttyS0 (isa-serial, bound) and ARM64 ttyAMA0 (pl011)" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  tty_dev ttyS0 driver
  echo "tty0 ttyS0" > "$FS/sys/class/tty/console/active"
  run_gen
  [ -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
  rm -rf "$FS" "$OUT"
  mkdir -p "$FS/sys/class/tty/console" "$FS/dev" "$OUT"
  tty_dev ttyAMA0
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ -L "$OUT/getty.target.wants/serial-getty@ttyAMA0.service" ]
  [ ! -L "$OUT/getty.target.wants/serial-getty@tty0.service" ]
}

@test "generator always honours /sys/class/tty/console/active entries that have a /dev node" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  touch "$FS/dev/ttyFIQ0"
  echo "ttyFIQ0 tty0" > "$FS/sys/class/tty/console/active"
  run_gen
  [ -L "$OUT/getty.target.wants/serial-getty@ttyFIQ0.service" ]
  [ ! -L "$OUT/getty.target.wants/serial-getty@tty0.service" ]
}
