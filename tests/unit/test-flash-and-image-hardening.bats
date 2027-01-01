#!/usr/bin/env bats
# fvf46/fvf47 companion fixes (no hardware, no root):
#   - scripts/flash-device-e2e.sh: eMMC guard (device/type == MMC or <disk>boot0) and the
#     stale p3 LUKS2 header wipe after p2
#   - Containerfile / Containerfile.dev / yubiOS-bake.hcl: go-w stripping + assertion,
#     no /etc copy of yubios-uki-install.service, clock-epoch, zram, Python env prefix,
#     no --quiet
#   - Containerfile.dev: yubios-dev-serial-getty-generator replaces the static
#     ttyAMA0/ttyS0/ttyS2 getty.target.wants links (45 s dev-tty*.device timeouts)
#   - Beta (OMN-209 / OMN-213 / OMN-214 / OMN-218): generator type=0 placeholder skip,
#     PipeWire ConditionUser=!root drop-ins, Containerfile *.key strip,
#     FLASH_SB_KEY_STAGING=owner-setup-mode, fetch-fedora-bootc-manifest mirror and
#     rebase push, ci_docker-purge fedora-bootc-* preservation
# shellcheck disable=SC2016

bats_require_minimum_version 1.5.0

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

# ── Wave 2B: 16 GiB journaled p2 (/sysroot) ───────────────────────────────

@test "Wave 2B: sfdisk layout gives p2 (yubiOS-root) 16G by default and honours FLASH_ROOT_SIZE" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  grep -qF 'FLASH_ROOT_SIZE="${FLASH_ROOT_SIZE:-16G}"' "$FLASH_SH"
  for b in rock5b-rk3588 rockpro64-rk3399 pinetab2-rk3566 x86_64-uefi; do
    run bash "$FLASH_SH" --print-sfdisk-layout "$b"
    [ "$status" -eq 0 ]
    [[ "${lines[3]}" == "size=16G, type="*', name="yubiOS-root"' ]]
    [ "${lines[2]}" = 'start=32768, size=512M, type=c12a7328-f81f-11d2-ba4b-00a0c93ec93b, name="ESP"' ]
  done
  FLASH_ROOT_SIZE=20G run bash "$FLASH_SH" --print-sfdisk-layout rock5b-rk3588
  [ "$status" -eq 0 ]
  [[ "$output" == *'size=20G, type=b921b045-1df0-41c3-af44-4c6f280d3fae, name="yubiOS-root"'* ]]
  for bad in '16G, type=x' 'G' '1G6' 'abc' '16GG'; do
    FLASH_ROOT_SIZE="$bad" run bash "$FLASH_SH" --print-sfdisk-layout rock5b-rk3588
    [ "$status" -ne 0 ]
    [[ "$output" == *"FLASH_ROOT_SIZE must be an sfdisk size"* ]]
  done
  run ! grep -q 'size=8G' "$FLASH_SH"
}

@test "Wave 2B: p2 mkfs keeps verity, adds a 64 MiB journal and a 1% reserve; the RAM podman store is unchanged" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  grep -qF 'mkfs.ext4 -F -q -O verity -J size=64 -m 1 -E lazy_itable_init=1,nodiscard -L yubiOS-root "$p2"' "$FLASH_SH"
  run grep -c 'mkfs.ext4 -F -q -O verity' "$FLASH_SH"
  [ "$output" = 1 ]
  run grep -F 'verity,^has_journal' "$FLASH_SH"
  [ "$status" -ne 0 ]
  grep -qF 'mkfs.ext4 -F -q -O ^has_journal "$PODMAN_RAM_IMG"' "$FLASH_SH"
}

@test "Wave 2B: the stale p3 wipe lands right after a 16 GiB p2 (first MiB after 32768 + 33554432 sectors)" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  # p2 starts after the 16 MiB gap + 512 MiB ESP: sector 1081344; 16 GiB = 33554432 sectors.
  run bash "$FLASH_SH" --print-tail-wipe-seek 1081344 33554432 $((64 * 1024 * 2048))
  [ "$status" -eq 0 ]
  [ "$output" = "16912" ]
  [ $((16912 * 2048)) -eq $((1081344 + 33554432)) ]
}

@test "Wave 2B: build-board-sd-image.sh defaults to 16928 MiB and refuses images below 16913 MiB" {
  b="$(resolve scripts/build-board-sd-image.sh)"
  [ -f "$b" ] || skip "repo checkout not available"
  grep -qF 'SIZE_MIB="${YUBIOS_IMAGE_SIZE_MIB:-16928}"' "$b"
  grep -qF '[ "$SIZE_MIB" -ge 16913 ]' "$b"
  run bash "$b" --board x86_64-uefi --image "docker.io/0mniteck/yubios@sha256:$(printf 'a%.0s' $(seq 64))" --size-mib 8720
  [ "$status" -ne 0 ]
  [[ "$output" == *"--size-mib must be >= 16913 (16 + 512 + 16384 MiB plus the backup GPT)"* ]]
  YUBIOS_IMAGE_SIZE_MIB=16912 run bash "$b" --board x86_64-uefi --image "docker.io/0mniteck/yubios@sha256:$(printf 'a%.0s' $(seq 64))"
  [ "$status" -ne 0 ]
  [[ "$output" == *"must be >= 16913"* ]]
  # 16 MiB gap + 512 MiB ESP + 16 GiB p2 + 1 MiB backup GPT
  [ $((16 + 512 + 16384 + 1)) -eq 16913 ]
}

# ── Containerfile / Containerfile.dev / bake hardening ────────────────────

@test "Containerfile no longer shadows yubios-uki-install.service from /etc" {
  [ -f "$CF" ] || skip "repo checkout not available"
  run ! grep -qE '^COPY .* /etc/systemd/system/yubios-uki-install\.service' "$CF"
  grep -qE '^COPY usr/lib/systemd/system/yubios-uki-install\.service /usr/lib/systemd/system/yubios-uki-install\.service$' "$CF"
}

@test "Containerfile strips go-w after every COPY into /usr and asserts zero group/world-writable files" {
  [ -f "$CF" ] || skip "repo checkout not available"
  strip="$(grep -n 'chmod -R go-w "\$d"' "$CF" | head -n1 | cut -d: -f1)"
  [ -n "$strip" ]
  while read -r c; do
    [ "$c" -lt "$strip" ]
  done < <(grep -n '^COPY ' "$CF" | grep -v -- '--from=' | cut -d: -f1)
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
  run ! grep -q -- '--quiet' "$CF"
  run ! grep -q -- '--quiet' "$CFD"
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

tty_dev() { # name [driver] [serial core type]
  touch "$FS/dev/$1"
  mkdir -p "$FS/sys/class/tty/$1/device"
  [ -z "${2:-}" ] || mkdir -p "$FS/sys/class/tty/$1/device/driver"
  [ -z "${3:-}" ] || echo "$3" > "$FS/sys/class/tty/$1/type"
}

# The generator writes symlinks to /usr/lib/systemd/system/serial-getty@.service, which does not
# exist on the CI test container (Debian, no systemd): assert with -L (link exists), never -e
# (which follows the link and is false for a dangling symlink).
run_gen() { YUBIOS_SYSFS="$FS/sys" YUBIOS_DEVFS="$FS/dev" run sh "$G" "$OUT" "$OUT.early" "$OUT.late"; }

@test "Containerfile.dev ships the generator instead of static ttyAMA0/ttyS0/ttyS2 getty links" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  run ! grep -qE 'ln -sf \.\./serial-getty@\.service' "$CFD"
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

# ── Beta: generator skips bound 8250 placeholders (serial core type 0) ───────

@test "generator, fvf48 ROCK 5B: bound serial8250 placeholder ttyS0 (type 0) gets no getty" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  tty_dev ttyS0 driver 0
  tty_dev ttyS2 driver 4
  echo "ttyS2" > "$FS/sys/class/tty/console/active"
  run_gen
  [ "$status" -eq 0 ]
  [ ! -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
  [ "$(ls "$OUT/getty.target.wants")" = "serial-getty@ttyS2.service" ]
}

@test "generator keeps a real 16550A port (type 4) and falls back to the driver check without a type attribute" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  tty_dev ttyS0 driver 4
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
  rm -rf "$FS" "$OUT"
  mkdir -p "$FS/sys/class/tty/console" "$FS/dev" "$OUT"
  tty_dev ttyS2 driver
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ -L "$OUT/getty.target.wants/serial-getty@ttyS2.service" ]
  rm -rf "$FS" "$OUT"
  mkdir -p "$FS/sys/class/tty/console" "$FS/dev" "$OUT"
  tty_dev ttyS2 "" 4
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ ! -L "$OUT/getty.target.wants/serial-getty@ttyS2.service" ]
}

# ── Beta: PipeWire user units never start for root (OMN-194 HDMI ASoC storms) ──

@test "PipeWire and WirePlumber user units carry ConditionUser=!root in [Unit] drop-ins" {
  if [ -d usr/lib/systemd/user ]; then base="$(pwd -P)/usr/lib/systemd/user"
  elif [ -f /usr/lib/yubiOS/lib.sh ] && [ -d /usr/lib/systemd/user ]; then base=/usr/lib/systemd/user
  else skip "repo checkout not available"; fi
  for unit in pipewire.service pipewire.socket pipewire-pulse.service pipewire-pulse.socket wireplumber.service; do
    found=0
    for f in "$base/$unit.d"/*.conf; do
      [ -f "$f" ] || continue
      if awk '/^\[/{s=$0} s=="[Unit]" && $0=="ConditionUser=!root"{ok=1} END{exit !ok}' "$f"; then found=1; fi
    done
    [ "$found" -eq 1 ] || { echo "no ConditionUser=!root [Unit] drop-in for $unit" >&2; return 1; }
  done
}

# ── Beta: the shipped rootfs carries no Secure Boot private key (OMN-209 F1) ──

@test "Containerfile removes /usr/lib/yubiOS/secureboot keys after the last COPY usr/ and asserts none remain" {
  [ -f "$CF" ] || skip "repo checkout not available"
  copy="$(grep -n '^COPY usr/ /usr/$' "$CF" | tail -n1 | cut -d: -f1)"
  strip="$(grep -nE 'rm -f[^;&|]*/usr/lib/yubiOS/secureboot/(\*\.key|ci-sb-db\.key)' "$CF" | head -n1 | cut -d: -f1)"
  [ -n "$copy" ] && [ -n "$strip" ] && [ "$copy" -lt "$strip" ]
  # The assertion sits in the same RUN: continuation lines up to the first line without a trailing backslash.
  run awk -v s="$strip" 'NR>=s {print; if ($0 !~ /\\$/) exit}' "$CF"
  printf '%s\n' "$output" | grep -Eq "find[^;]*-name[[:space:]]+['\"]?(\*\.key|ci-sb-db\.key)|! test -e /usr/lib/yubiOS/secureboot/ci-sb-db\.key"
  # The strip runs in the fedora-bootc base stage or in a stage derived from it
  # (FROM rootfs_prep AS rootfs_sealed), and the exported rootfs is flattened from that stage.
  strip_from="$(awk -v s="$strip" 'NR<=s && /^FROM /{l=$0} END{print l}' "$CF")"
  strip_stage="$(printf '%s\n' "$strip_from" | awk '{print $NF}')"
  base_stage="$(grep -m1 -E '^FROM (quay\.io/fedora/fedora-bootc|docker\.io/0mniteck/build-cache)@' "$CF" | awk '{print $NF}')"
  [ -n "$strip_stage" ] && [ -n "$base_stage" ]
  [ "$strip_stage" = "$base_stage" ] || printf '%s\n' "$strip_from" | grep -qE "^FROM ${base_stage} AS ${strip_stage}\$"
  grep -qx "COPY --from=${strip_stage} / /" "$CF"
}

# ── Beta: owner-setup-mode key staging in flash-device-e2e.sh (OMN-213) ─────

host_arch_board() {
  case "$(uname -m)" in aarch64) echo rockpro64-rk3399 ;; *) echo x86_64-uefi ;; esac
}

@test "flash --check-config accepts ci and owner-setup-mode and rejects anything else" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  b="$(host_arch_board)"
  FLASH_BOARD="$b" run bash "$FLASH_SH" --check-config
  [ "$status" -eq 0 ]
  [[ "$output" == *"SB_KEY_STAGING=ci"* ]]
  FLASH_BOARD="$b" FLASH_SB_KEY_STAGING=owner-setup-mode run bash "$FLASH_SH" --check-config
  [ "$status" -eq 0 ]
  [[ "$output" == *"SB_KEY_STAGING=owner-setup-mode"* ]]
  FLASH_BOARD="$b" FLASH_SB_KEY_STAGING=owner run bash "$FLASH_SH" --check-config
  [ "$status" -ne 0 ]
  [[ "$output" == *"FLASH_SB_KEY_STAGING must be ci or owner-setup-mode"* ]]
}

@test "flash refuses owner-setup-mode with a flash-time U2F/HSM, a relative FLASH_CONTAINERS_DIR or a bad channel" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  b="$(host_arch_board)"
  FLASH_BOARD="$b" FLASH_SB_KEY_STAGING=owner-setup-mode FLASH_SIGN_WITH_U2F_HSM=true run bash "$FLASH_SH" --check-config
  [ "$status" -ne 0 ]
  [[ "$output" == *"owner-setup-mode media must not be pre-signed"* ]]
  FLASH_BOARD="$b" FLASH_CONTAINERS_DIR=relative/dir run bash "$FLASH_SH" --check-config
  [ "$status" -ne 0 ]
  FLASH_BOARD="$b" FLASH_EXPECT_CHANNEL=beta run bash "$FLASH_SH" --check-config
  [ "$status" -ne 0 ]
  FLASH_BOARD=rock5b-rk3588 FLASH_HOST_UNAME_OVERRIDE=aarch64 run bash "$FLASH_SH" --check-config
  [ "$status" -eq 0 ]
  [[ "$output" == *"HOST_UNAME_M=aarch64"* ]]
}

@test "flash owner-setup-mode stages no variables, strips key material and verifies loaders with CI_DB_CRT" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  grep -qF 'CI_DB_CRT="$WORK_DIR/ci-db.crt"' "$FLASH_SH"
  grep -qF '/usr/lib/yubiOS/secureboot/db.crt > "$CI_DB_CRT"' "$FLASH_SH"
  grep -qF 'sudo sbverify --cert "$CI_DB_CRT" "$efi_file"' "$FLASH_SH"
  run ! grep -qF 'sbverify --cert "$MNT_DIR/boot/EFI/yubiOS/secureboot/db.crt"' "$FLASH_SH"
  grep -qF -- '--exclude="*.key"' "$FLASH_SH"
  grep -qF 'sudo tee "$MNT_DIR/boot/EFI/yubiOS/KEY_STAGING"' "$FLASH_SH"
  grep -qF 'owner-setup-mode: Secure Boot key material is still present on the ESP' "$FLASH_SH"
  grep -qF '[yubiOS] FLASH_IMAGE_CHANNEL=' "$FLASH_SH"
  # Nothing in the flash path names the CI private key any more.
  run ! grep -q 'ci-sb-db\.key' "$FLASH_SH"
}

@test "owner-setup-mode drops the empty bootctl loader/keys/ and the boot check fails only on its content" {
  grep -qF 'sudo rmdir "$MNT_DIR/boot/loader/keys"' "$FLASH_SH"
  grep -qF 'owner-setup-mode: ESP loader/keys/ carries systemd-boot auto-enroll content' "$FLASH_SH"
  b="$(resolve scripts/build-board-sd-image.sh)"
  grep -qF 'ESP loader/keys/ carries systemd-boot auto-enroll content' "$b"
  v="$(resolve tests/vm/test-x86_64-selfservice-boot-ci.sh)"
  grep -qF 'find "$sdkeys" -mindepth 1' "$v"
  run ! grep -qF "find \"\$ESP\" -ipath '*/loader/keys*'" "$v"
}

@test "boot check accepts the slot 9a CN inside an Authenticode table and fails on it anywhere else" {
  v="$(resolve tests/vm/test-x86_64-selfservice-boot-ci.sh)"
  [ -f "$v" ] || skip "repo checkout not available"
  command -v python3 >/dev/null || skip "python3 not installed"
  run ! grep -qF "grep -rlaF 'YUBIOS Test Slot 9a' \"\$ESP\" | grep -q ." "$v"
  awk '/^slot9a="\$\(python3 - "\$ESP" <<'"'"'PY'"'"'$/{f=1;next} /^PY$/{f=0} f' "$v" > "$BATS_TEST_TMPDIR/scan.py"
  grep -qF 'def cert_table(b):' "$BATS_TEST_TMPDIR/scan.py"
  E="$BATS_TEST_TMPDIR/esp"
  mkdir -p "$E/EFI/BOOT"
  # Minimal PE32+: MZ, e_lfanew=0x40, PE signature, optional header magic 0x20b,
  # NumberOfRvaAndSizes=16, data directory 4 = Authenticode table at EOF.
  python3 - "$E/EFI/BOOT/BOOTX64.EFI" "$E/EFI/BOOT/STAGED.EFI" <<'PY'
import struct, sys
cn = b"YUBIOS Test Slot 9a"
def pe(body_cn):
    b = bytearray(0x400)
    b[0:2] = b"MZ"
    struct.pack_into("<I", b, 0x3C, 0x40)
    b[0x40:0x44] = b"PE\0\0"
    opt = 0x40 + 24
    struct.pack_into("<H", b, opt, 0x20B)
    struct.pack_into("<I", b, opt + 108, 16)
    if body_cn:
        b[0x300:0x300 + len(cn)] = cn
    table = b"\0" * 8 + cn + b"\0" * 5
    struct.pack_into("<II", b, opt + 112 + 32, len(b), len(table))
    return bytes(b) + table
open(sys.argv[1], "wb").write(pe(False))
open(sys.argv[2], "wb").write(pe(True))
PY
  run python3 "$BATS_TEST_TMPDIR/scan.py" "$E"
  [ "$status" -eq 0 ]
  [[ "$output" == *"SIGNER EFI/BOOT/BOOTX64.EFI authenticode_table=1024+32 hits=1"* ]]
  [[ "$output" == *"STAGED EFI/BOOT/STAGED.EFI offsets=768"* ]]
  printf 'xxYUBIOS Test Slot 9a' > "$E/loader.der.bin"
  run python3 "$BATS_TEST_TMPDIR/scan.py" "$E"
  [[ "$output" == *"STAGED loader.der.bin offsets=2"* ]]
  rm -f "$E/EFI/BOOT/STAGED.EFI" "$E/loader.der.bin"
  run python3 "$BATS_TEST_TMPDIR/scan.py" "$E"
  [ "$status" -eq 0 ]
  [[ "$output" != *STAGED* ]]
}

@test "self-service boot waits through enrollment startup and rejects skipped or failed enrollment" {
  v="$(resolve tests/vm/test-x86_64-selfservice-boot-ci.sh)"
  probe="$BATS_TEST_TMPDIR/enroll.sh"
  # Advance one snapshot per systemctl call, even within the same poll.
  cat > "$probe" <<'SH'
sleep() { :; }
systemctl() {
  read -r state sub stamp || return 1
  case "$2 $3" in
    '-P ActiveState') echo "$state" ;;
    '-P SubState') echo "$sub" ;;
    '-P ConditionTimestampMonotonic') echo "$stamp" ;;
    *) printf 'SubState=%s\nConditionTimestampMonotonic=%s\nActiveState=%s\n' "$sub" "$stamp" "$state" ;;
  esac
}
SH
  sed -n '/^unit_prop()/p; /^# First-boot readiness:/,/^chipsec=/{ /^chipsec=/!p; }' "$v" >> "$probe"
  echo 'echo "$enroll $est/$esub $waited"' >> "$probe"

  run sh "$probe" <<'STATES'
inactive dead 0
activating condition 123
activating start-pre 123
STATES
  [ "$output" = "ready activating/start-pre 2" ]
  run sh "$probe" <<< "inactive dead 123"
  [ "$output" = "not-ready inactive/dead 0" ]
  run sh "$probe" <<< "failed failed 123"
  [ "$output" = "not-ready failed/failed 0" ]
}

@test "build-board-sd-image.sh forces owner-setup-mode and refuses tag-only images" {
  b="$(resolve scripts/build-board-sd-image.sh)"
  [ -f "$b" ] || skip "repo checkout not available"
  grep -qF 'FLASH_SB_KEY_STAGING=owner-setup-mode' "$b"
  grep -qF 'FLASH_SIGN_WITH_U2F_HSM=false' "$b"
  run bash "$b" --board x86_64-uefi --image docker.io/0mniteck/yubios:latest
  [ "$status" -ne 0 ]
  [[ "$output" == *"must be digest-pinned"* ]]
  run bash "$b" --board x86_64-uefi --image "docker.io/0mniteck/yubios@sha256:ABC"
  [ "$status" -ne 0 ]
  run bash "$b" --board nonexistent-board --image "docker.io/0mniteck/yubios@sha256:$(printf 'a%.0s' $(seq 64))"
  [ "$status" -ne 0 ]
}

# ── Beta: fetch-fedora-bootc-manifest mirror + race-free push (OMN-214) ─────

need_yaml() {
  python3 -c 'import yaml' 2>/dev/null || skip "python3-yaml not installed"
}

wf_run() { # workflow, step-name prefix -> prints that step's run: body
  python3 -c '
import sys, yaml
doc = yaml.safe_load(open(sys.argv[1]))
for job in doc["jobs"].values():
    for step in job.get("steps", []):
        if str(step.get("name", "")).startswith(sys.argv[2]):
            print(step["run"])
            raise SystemExit(0)
raise SystemExit("no step starting with %r" % sys.argv[2])
' "$1" "$2"
}

@test "fetch workflows run on staggered schedules and push with a 5-attempt fetch, rebase, push loop" {
  need_yaml
  W="$(resolve .github/workflows/fetch-fedora-bootc-manifest.yml)"
  [ -f "$W" ] || skip "repo checkout not available"
  run python3 -c '
import sys, yaml, re
d = sys.argv[1]
crons = {}
for name in ("fetch-fedora-bootc-manifest.yml", "fetch-dhi-manifest.yml", "fetch-released-tag-ref.yml"):
    doc = yaml.safe_load(open(d + "/" + name))
    on = doc.get(True) or doc.get("on")
    assert "workflow_dispatch" in on, name
    (cron,) = [c["cron"] for c in on["schedule"]]
    f = cron.split()
    assert f[2:] == ["*", "*", "1,4"], (name, cron)
    crons[name] = int(f[1]) * 60 + int(f[0])
    conc = doc["concurrency"]
    assert "pin-refresh" in conc["group"] and conc["cancel-in-progress"] is False, name
    text = open(d + "/" + name).read()
    loop = r"for attempt in 1 2 3 4 5; do\n\s+if git fetch origin \"\$target_branch\" && git rebase \"origin/\$\{target_branch\}\" && git push origin \"HEAD:\$\{target_branch\}\"; then"
    assert re.search(loop, text), name
    assert re.search(r"^\s+git push\s*$", text, re.M) is None, name + " still has a bare git push"
t = sorted(crons.values())
assert t[1] - t[0] >= 15 and t[2] - t[1] >= 15, crons
print("OK", crons)
' "$(dirname "$W")"
  [ "$status" -eq 0 ]
  [[ "$output" == OK* ]]
}

@test "fetch-dhi refresh stages live image pins and preserves captured workflow text" {
  script="$(resolve scripts/refresh-dhi-pins.py)"
  W="$(resolve .github/workflows/fetch-dhi-manifest.yml)"
  [ -f "$W" ] || skip "repo checkout not available"
  command -v git >/dev/null || skip "git not installed"
  grep -qF 'python3 scripts/refresh-dhi-pins.py "$index_digest" "$amd64_digest" "$arm64_digest"' "$W"
  run ! grep -qF 'git add -A' "$W"

  cd "$BATS_TEST_TMPDIR"
  git init -q
  mkdir -p .github/workflows tools/point-map/data refs scripts
  old="sha256:$(printf '%064d' 1)"
  amd="sha256:$(printf '%064d' 2)"
  arm="sha256:$(printf '%064d' 3)"
  new="sha256:$(printf '%064d' 4)"
  printf '| `dhi.io/debian-base` (INDEX) | `%s` |\n| child `linux/amd64` | `%s` |\n| child `linux/arm64` | `%s` |\n' \
    "$old" "$amd" "$arm" > PINNED.md
  echo "historical $old" >> PINNED.md
  echo "image: docker://dhi.io/debian-base@$old" > .github/workflows/test.yml
  echo "# other.io/debian-base@$old and ${old#sha256:}" >> .github/workflows/test.yml
  echo "FROM dhi.io/debian-base@$old" > yubiOS-bake.hcl
  echo "DHI_IMAGE=dhi.io/debian-base@$old" > scripts/build-local-images.sh
  cp .github/workflows/test.yml refs/record.md
  printf '{"texts":["image: docker://dhi.io/debian-base@%s"]}' "$old" > tools/point-map/data/labels.json
  ln -s refs/record.md Containerfile.link
  git add .
  baseline="$(git write-tree)"
  cp .github/workflows/test.yml .github/workflows/untracked.yml

  run python3 "$script" "$new" "$amd" invalid
  [ "$status" -ne 0 ]
  git diff --quiet "$baseline"
  python3 "$script" "$new" "$arm" "$amd"
  git diff --quiet "$baseline" -- tools refs
  cmp refs/record.md .github/workflows/untracked.yml
  git diff --quiet
  [ "$(git diff --cached --name-only "$baseline" | wc -l)" -eq 4 ]
  grep -qF "historical $old" PINNED.md
  grep -F "dhi.io/debian-base" PINNED.md | grep -qF "$new"
  grep -F 'child `linux/amd64`' PINNED.md | grep -qF "$arm"
  grep -F 'child `linux/arm64`' PINNED.md | grep -qF "$amd"
  grep -qF "# other.io/debian-base@$old and ${old#sha256:}" .github/workflows/test.yml
  for path in .github/workflows/test.yml yubiOS-bake.hcl scripts/build-local-images.sh; do
    grep -qF "dhi.io/debian-base@$new" "$path"
  done
  run python3 "$script" "$new" "$arm" "$amd"
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "fetch-fedora-bootc mirrors with skopeo --all --preserve-digests and verifies anonymously" {
  need_yaml
  W="$(resolve .github/workflows/fetch-fedora-bootc-manifest.yml)"
  [ -f "$W" ] || skip "repo checkout not available"
  run wf_run "$W" "Mirror into docker.io/0mniteck/build-cache"
  [ "$status" -eq 0 ]
  [[ "$output" == *'skopeo copy --all --preserve-digests'* ]]
  [[ "$output" == *':fedora-bootc-${FEDORA_STREAM_TAG}-${d:7:12}'* ]]
  [[ "$output" == *'skopeo inspect --raw --no-creds "docker://${mirror_repo}@${NEW_DIGEST}"'* ]]
  [[ "$output" == *'{"is_private": false}'* ]]
  [[ "$output" == *'echo "verified=true"'* ]]
}

rewrite_fixture() { # $1 dir, $2 old digest hex, $3 policy-ready (0|1)
  mkdir -p "$1/.github/workflows" "$1/tests"
  printf '| `quay.io/fedora/fedora-bootc` (INDEX) | `sha256:%s` `# 45 (45.20260101.0)` | Canonical: `FROM quay.io/fedora/fedora-bootc@sha256:%s AS rootfs_prep` (`org.opencontainers.image.version=45.20260101.0`, kernel `7.3.1-300.fc45`). Re-resolved 2026-01-01: previous index (45.20251231.0) collected. |\n| `docker.io/0mniteck/build-cache` (mirror) | `sha256:%s` `# 45 (45.20260101.0)` | mirror |\n' "$2" "$2" "$2" > "$1/PINNED.md"
  printf '# quay.io/fedora/fedora-bootc:45 (org.opencontainers.image.version=45.20260101.0)\nFROM quay.io/fedora/fedora-bootc@sha256:%s AS rootfs_prep\n' "$2" > "$1/Containerfile"
  for w in ci_mkosi-installer.yml ci_fork_gnome-control-center.yml; do
    printf 'env:\n  FEDORA_BOOTC_IMAGE: quay.io/fedora/fedora-bootc@sha256:%s # 45\n' "$2" > "$1/.github/workflows/$w"
  done
  printf 'jobs: {x: {container: {image: "quay.io/fedora/fedora-bootc@sha256:%s"}}}\n' "$2" > "$1/.github/workflows/other.yml"
  if [ "$3" = 1 ]; then
    echo 'allow if startswith(input.image.ref, "docker.io/0mniteck/build-cache@sha256:")' > "$1/yubiOS.rego"
    echo 'accept docker.io/0mniteck/build-cache' > "$1/tests/verify-package-floors.sh"
  else
    echo 'approved_registry(ref) if startswith(ref, "quay.io/fedora/")' > "$1/yubiOS.rego"
    : > "$1/tests/verify-package-floors.sh"
  fi
}

@test "fetch-fedora-bootc rewrite pins the mirror only when verified and accepted by policy" {
  need_yaml
  W="$(resolve .github/workflows/fetch-fedora-bootc-manifest.yml)"
  [ -f "$W" ] || skip "repo checkout not available"
  wf_run "$W" "Rewrite pinned refs" > "$BATS_TEST_TMPDIR/rewrite.sh"
  old="$(printf 'a%.0s' $(seq 64))"; new="$(printf 'b%.0s' $(seq 64))"

  R="$BATS_TEST_TMPDIR/ready"; rewrite_fixture "$R" "$old" 1
  (cd "$R" && NEW_DIGEST="sha256:$new" OLD_DIGEST="sha256:$old" IMAGE_VERSION=45.20270101.0 KERNEL=7.4.0-300.fc45 \
    MIRROR_VERIFIED=true bash "$BATS_TEST_TMPDIR/rewrite.sh")
  grep -qx '# quay.io/fedora/fedora-bootc:45 (org.opencontainers.image.version=45.20270101.0)' "$R/Containerfile"
  grep -F "sha256:$new" "$R/PINNED.md" | grep -qF '# 45 (45.20270101.0)'
  grep -qF 'kernel `7.4.0-300.fc45`' "$R/PINNED.md"
  grep -qF '(45.20251231.0) collected' "$R/PINNED.md"
  grep -qx "FROM docker.io/0mniteck/build-cache@sha256:$new AS rootfs_prep" "$R/Containerfile"
  grep -q "FEDORA_BOOTC_IMAGE: docker.io/0mniteck/build-cache@sha256:$new" "$R/.github/workflows/ci_mkosi-installer.yml"
  grep -q "FEDORA_BOOTC_IMAGE: docker.io/0mniteck/build-cache@sha256:$new" "$R/.github/workflows/ci_fork_gnome-control-center.yml"
  grep -q "quay.io/fedora/fedora-bootc@sha256:$new" "$R/.github/workflows/other.yml"
  grep -q "FROM docker.io/0mniteck/build-cache@sha256:$new AS rootfs_prep" "$R/PINNED.md"
  run ! grep -q "$old" "$R/PINNED.md"

  # A second run with an unchanged digest keeps the mirror pin.
  (cd "$R" && NEW_DIGEST="sha256:$new" OLD_DIGEST="sha256:$new" MIRROR_VERIFIED=true bash "$BATS_TEST_TMPDIR/rewrite.sh")
  grep -qx "FROM docker.io/0mniteck/build-cache@sha256:$new AS rootfs_prep" "$R/Containerfile"

  N="$BATS_TEST_TMPDIR/notready"; rewrite_fixture "$N" "$old" 0
  (cd "$N" && NEW_DIGEST="sha256:$new" OLD_DIGEST="sha256:$old" MIRROR_VERIFIED=true bash "$BATS_TEST_TMPDIR/rewrite.sh")
  grep -qx "FROM quay.io/fedora/fedora-bootc@sha256:$new AS rootfs_prep" "$N/Containerfile"

  # Policy admits the mirror, but a test still matches only a quay.io FROM: defer the switch.
  B="$BATS_TEST_TMPDIR/blocked"; rewrite_fixture "$B" "$old" 1
  mkdir -p "$B/tests/unit"
  printf 'sed -nE "s|^FROM quay\\.io/fedora/fedora-bootc@(sha256:[0-9a-f]{64})|\\1|p" Containerfile\n' > "$B/tests/unit/legacy.bats"
  run bash -c "cd '$B' && NEW_DIGEST=sha256:$new OLD_DIGEST=sha256:$old MIRROR_VERIFIED=true bash '$BATS_TEST_TMPDIR/rewrite.sh'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"mirror pin deferred"*"tests/unit/legacy.bats"* ]]
  grep -qx "FROM quay.io/fedora/fedora-bootc@sha256:$new AS rootfs_prep" "$B/Containerfile"

  U="$BATS_TEST_TMPDIR/unverified"; rewrite_fixture "$U" "$old" 1
  (cd "$U" && NEW_DIGEST="sha256:$new" OLD_DIGEST="sha256:$old" MIRROR_VERIFIED=false bash "$BATS_TEST_TMPDIR/rewrite.sh")
  grep -qx "FROM quay.io/fedora/fedora-bootc@sha256:$new AS rootfs_prep" "$U/Containerfile"
}

@test "ci_docker-purge never deletes fedora-bootc-* tags in build-cache" {
  need_yaml
  command -v jq >/dev/null 2>&1 || skip "jq not installed"
  W="$(resolve .github/workflows/ci_docker-purge.yml)"
  [ -f "$W" ] || skip "repo checkout not available"
  wf_run "$W" "Report or clear" > "$BATS_TEST_TMPDIR/purge.sh"
  mkdir -p "$BATS_TEST_TMPDIR/bin"
  cat > "$BATS_TEST_TMPDIR/bin/curl" <<'STUB'
#!/bin/bash
# Docker Hub API stub: login, one page of repos, one page of tags per repo, DELETE log.
url="${*: -1}"; method=GET; out=/dev/stdout
while [ $# -gt 0 ]; do
  case "$1" in -X) method="$2"; shift 2 ;; -o) out="$2"; shift 2 ;; -w) shift 2 ;; *) shift ;; esac
done
case "$method $url" in
  *users/login) echo '{"token":"t"}' ;;
  "GET https://hub.docker.com/v2/repositories/0mniteck/?page_size=100") echo '{"results":[{"name":"build-cache"},{"name":"yubios"}],"next":null}' ;;
  "GET https://hub.docker.com/v2/repositories/0mniteck/build-cache/tags?page_size=100") echo '{"results":[{"name":"fedora-bootc-45-ef0ad1997328"},{"name":"buildkit-cache-1"}],"next":null}' ;;
  "GET https://hub.docker.com/v2/repositories/0mniteck/yubios/tags?page_size=100") echo '{"results":[{"name":"dev"}],"next":null}' ;;
  DELETE*) echo "${url##*/repositories/}" >> "$STUB_LOG"; : > "$out"; printf '204' ;;
esac
STUB
  chmod +x "$BATS_TEST_TMPDIR/bin/curl"
  export STUB_LOG="$BATS_TEST_TMPDIR/deletes.log"
  : > "$STUB_LOG"
  PATH="$BATS_TEST_TMPDIR/bin:$PATH" GITHUB_STEP_SUMMARY="$BATS_TEST_TMPDIR/summary.md" \
    DOCKERHUB_PASSWORD=x MODE=purge NAMESPACE=0mniteck REPOS_INPUT='' \
    PRESERVE_REPO=build-cache PRESERVE_TAG_GLOB='fedora-bootc-*' \
    run bash "$BATS_TEST_TMPDIR/purge.sh"
  [ "$status" -eq 0 ]
  grep -qx '0mniteck/build-cache/tags/buildkit-cache-1' "$STUB_LOG"
  grep -qx '0mniteck/yubios/tags/dev' "$STUB_LOG"
  [[ "$output" == *"preserved 0mniteck/build-cache:fedora-bootc-45-ef0ad1997328"* ]]
  run ! grep -q 'fedora-bootc-45' "$STUB_LOG"
  grep -qF '| build-cache | 2 | 1 | 1 |' "$BATS_TEST_TMPDIR/summary.md"
}

# ── fvf52: installed boards track the channel tag, not the flash-time digest ──

@test "flash: target imgref is the floating channel tag even for a digest pull; FLASH_DIGEST_LOCK keeps the digest" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  run bash "$FLASH_SH" --resolve-target-imgref docker.io/0mniteck/yubios@sha256:11815701f7fadbc37317fe7053e8bb5d8f6161c87c11ecfb584a16ee4ce51127 production
  [ "$status" -eq 0 ]; [ "$output" = "docker.io/0mniteck/yubios:latest" ]
  run bash "$FLASH_SH" --resolve-target-imgref docker.io/0mniteck/yubios@sha256:abc dev
  [ "$output" = "docker.io/0mniteck/yubios:dev" ]
  run bash "$FLASH_SH" --resolve-target-imgref docker.io/0mniteck/yubios:latest production
  [ "$output" = "docker.io/0mniteck/yubios:latest" ]
  run bash "$FLASH_SH" --resolve-target-imgref 0mniteck/yubios:dev dev
  [ "$output" = "docker.io/0mniteck/yubios:dev" ]
  FLASH_DIGEST_LOCK=1 run bash "$FLASH_SH" --resolve-target-imgref docker.io/0mniteck/yubios@sha256:abc production
  [ "$output" = "docker.io/0mniteck/yubios@sha256:abc" ]
  FLASH_TARGET_IMGREF=quay.io/x/y:z run bash "$FLASH_SH" --resolve-target-imgref docker.io/0mniteck/yubios@sha256:abc production
  [ "$output" = "quay.io/x/y:z" ]
}

@test "flash: bootc install passes --target-imgref next to the digest --source-imgref" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  run grep -A1 -- '--source-imgref="containers-storage:${RESOLVED_OS}"' "$FLASH_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *'--target-imgref="${TARGET_IMGREF}"'* ]]
  grep -q 'TARGET_IMGREF="$(resolve_target_imgref "$OS_IMAGE" "$IMAGE_CHANNEL")"' "$FLASH_SH"
}


# AMD64-on-rock1 stays explicit and fail-closed.
@test "flash cross-arch mode rejects host overrides and non-rock1 runners" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  FLASH_BOARD=x86_64-uefi FLASH_AMD64_ON_ROCK1=1 FLASH_HOST_UNAME_OVERRIDE=aarch64 RUNNER_NAME=other run bash "$FLASH_SH" --check-config
  [ "$status" -ne 0 ]
  [[ "$output" == *"explicitly scoped to the real ARM64 rock1 runner"* ]]
  FLASH_BOARD=x86_64-uefi FLASH_AMD64_ON_ROCK1=1 FLASH_HOST_UNAME_OVERRIDE=aarch64 RUNNER_NAME=rock1 run bash "$FLASH_SH" --check-config
  [ "$status" -ne 0 ]
  [[ "$output" == *"explicitly scoped to the real ARM64 rock1 runner"* ]]
}

@test "flash cross-arch opt-in does not weaken native mismatch refusal" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  FLASH_BOARD=x86_64-uefi FLASH_AMD64_ON_ROCK1=0 FLASH_HOST_UNAME_OVERRIDE=aarch64 run bash "$FLASH_SH" --check-config
  [ "$status" -ne 0 ]
  [[ "$output" == *"runner host architecture is aarch64"* ]]
  FLASH_BOARD=x86_64-uefi FLASH_AMD64_ON_ROCK1=0 FLASH_HOST_UNAME_OVERRIDE=x86_64 run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -ne 0 ]
  [[ "$output" == *"AMD64 rock1 mode is not enabled"* ]]
}

@test "actual AMD64 image execution preflight precedes media operations" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  probe="$(grep -n '^  probe_amd64_on_rock1$' "$FLASH_SH" | tail -n1 | cut -d: -f1)"
  guard="$(grep -n '^guard_block_device "\$SD_DEVICE"$' "$FLASH_SH" | cut -d: -f1)"
  cleanup="$(grep -n '^trap cleanup EXIT$' "$FLASH_SH" | cut -d: -f1)"
  [ "$probe" -lt "$cleanup" ] && [ "$probe" -lt "$guard" ]
  grep -qF -- '--network=none --read-only --cap-drop=all' "$FLASH_SH"
  grep -qF -- 'bootc install to-filesystem --help' "$FLASH_SH"
}

@test "flash AMD64 preflight accepts a pinned child without treating it as a manifest index" {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  grep -qF 'Podman manifest inspect expects an index' "$FLASH_SH"
  grep -qF 'sudo timeout --kill-after=30s 90m' "$FLASH_SH"
  grep -qF 'REFUSING: unable to validate existing image store' "$FLASH_SH"
  grep -qF 'REFUSING: concurrent Podman process' "$FLASH_SH"
  grep -qF 'REFUSING: other rootful containers are running on rock1' "$FLASH_SH"
  grep -qF 'REFUSING: preflight image no longer cached' "$FLASH_SH"
}

# Simulate only the no-media preflight. Every privileged call is intercepted.
mock_rock1_probe() {
  [ -f "$FLASH_SH" ] || skip "repo checkout not available"
  export FLASH_BOARD=x86_64-uefi FLASH_AMD64_ON_ROCK1=1 RUNNER_NAME=rock1
  export TRACE="$S/pulls" REPO=docker.io/0mniteck/yubios
  export AMD ARM
  AMD="sha256:$(printf 'a%.0s' {1..64})"
  ARM="sha256:$(printf 'b%.0s' {1..64})"
  export INDEX="{\"manifests\":[{\"platform\":{\"os\":\"linux\",\"architecture\":\"amd64\"},\"digest\":\"$AMD\"},{\"platform\":{\"os\":\"linux\",\"architecture\":\"arm64\"},\"digest\":\"$ARM\"}]}"
  : > "$TRACE"
  cat > "$S/probe.env" <<'EOF'
uname() { echo aarch64; }
pgrep() { return 1; }
grep() { case "$*" in */proc/sys/fs/binfmt_misc/*) return 0 ;; *) command grep "$@" ;; esac; }
findmnt() { case "$*" in *TARGET*) echo /var/lib/containers ;; *' -T /') echo 8:1 ;; *) echo 8:2 ;; esac; }
df() { printf 'header\nvol 1 0 30000000000\n'; }
skopeo() { [ "$1" = manifest-digest ] && echo "$AMD"; }
sudo() {
  local invocation="$*"
  case "$invocation" in
    *'podman image inspect '*)
      if [[ "$invocation" == *"inspect $NATIVE_ARM_REF "* ]]; then
        [ "${NO_NATIVE:-0}" = 0 ] || return 1
        echo "linux/arm64 ${NATIVE_DIGEST:-${NATIVE_ARM_REF##*@}}"
      elif [[ -n "${CACHED_INDEX:-}" && "$invocation" == *"inspect $OS_IMAGE "* ]]; then
        echo "$CACHED_INDEX"
      else
        echo "linux/amd64 $AMD"
      fi ;;
    *'podman image exists '*)
      if [[ -n "${CACHED_INDEX:-}" && "$invocation" == *"exists $OS_IMAGE" ]]; then return 0; fi
      return "${MISSING:-1}" ;;
    *'skopeo inspect --raw --config '*) printf '{"os":"linux","architecture":"%s"}' "${ARCH:-amd64}" ;;
    *'skopeo inspect --raw containers-storage:'*)
      if [ -n "${CACHED_INDEX:-}" ]; then echo "$INDEX"; else echo '{"config":{},"layers":[]}'; fi ;;
    *'skopeo inspect --raw '*) echo "$INDEX" ;;
    *'podman pull '*) printf '%s\n' "${invocation#*podman pull }" >> "$TRACE" ;;
    *'podman run '*)
      [[ "$*" = *--pull=never* && "$*" != *--privileged* ]] || return 1
      case "$*" in
        *'--arch arm64 '*"$NATIVE_ARM_REF"*) echo "bootc 1.17.1" ;;
        *'--arch amd64 '*"$REPO@$AMD"*) echo "bootc ${VERSION:-1.17.1}" ;;
        *) return 1 ;;
      esac ;;
    *) echo "unexpected sudo $*" >&2; return 1 ;;
  esac
}
EOF
}

@test "rock1 preflight downloads only the AMD64 child and runs the pinned native installer locally" {
  mock_rock1_probe
  BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -eq 0 ]
  [[ "$output" == *"image=$REPO@$AMD local_installer=$REPO@sha256:"* ]]
  [ "$(cat "$TRACE")" = "--retry=0 --policy missing --arch amd64 $REPO@$AMD" ]
}

@test "rock1 accepts an AMD64-only tag and a cached digest without requiring an ARM64 sibling" {
  mock_rock1_probe
  INDEX='{"config":{},"layers":[]}' FLASH_OS_IMAGE="$REPO:diagnostic" BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -eq 0 ]
  [ "$(cat "$TRACE")" = "--retry=0 --policy missing --arch amd64 $REPO@$AMD" ]
  : > "$TRACE"
  INDEX=offline MISSING=0 FLASH_OS_IMAGE="$REPO@$AMD" BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -eq 0 ]
  [ ! -s "$TRACE" ]
}

@test "rock1 resolves a warm index to AMD64 even if an earlier ARM pull cached the index reference" {
  mock_rock1_probe
  local index_ref="$REPO@sha256:$(printf 'c%.0s' {1..64})"
  CACHED_INDEX="linux/arm64 $ARM" FLASH_OS_IMAGE="$index_ref" BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -eq 0 ]
  [ "$(cat "$TRACE")" = "--retry=0 --policy missing --arch amd64 $REPO@$AMD" ]
  : > "$TRACE"
  # An AMD64 cache hit can even echo the index digest. Check the raw manifest.
  CACHED_INDEX="linux/amd64 ${index_ref##*@}" MISSING=0 FLASH_OS_IMAGE="$index_ref" BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -eq 0 ]
  [[ "$output" == *"image=$REPO@$AMD "* ]]
  [ ! -s "$TRACE" ]
}

@test "rock1 rejects an absent or wrong native installer and a wrong-arch or ambiguous target before pulling" {
  mock_rock1_probe
  NO_NATIVE=1 BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -ne 0 ]
  [[ "$output" == *"missing local arm64 image"* ]]
  NATIVE_DIGEST="$AMD" BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -ne 0 ]
  [[ "$output" == *"unexpected cached identity"* ]]
  ARCH=arm64 BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -ne 0 ]
  [[ "$output" == *"target image is not linux/amd64"* ]]
  INDEX="${INDEX/arm64/amd64}" BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -ne 0 ]
  [[ "$output" == *"expected exactly one AMD64 image"* ]]
  [ ! -s "$TRACE" ]
}

@test "rock1 refuses incompatible native and target bootc versions" {
  mock_rock1_probe
  VERSION=1.16.0 BASH_ENV="$S/probe.env" run bash "$FLASH_SH" --probe-amd64-on-rock1
  [ "$status" -ne 0 ]
  [[ "$output" == *"need matching bootc versions"* ]]
}
