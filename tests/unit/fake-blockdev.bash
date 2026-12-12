# shellcheck shell=bash disable=SC2016
# Shared hermetic block-device fakes for the multi-disk LUKS2 unit tests
# (test-lib.bats, test-enroll-luks.bats, test-enroll-backup.bats). Loaded with
# `load fake-blockdev`; never run directly (bats only executes *.bats files).
#
# A table "$FAKE_BLK_TABLE" describes the machine, one device per line:
#   name|pkname|type|fstype|partlabel|label
# e.g. the fvf47 RockPro64: SD card mmcblk1 (boot) + onboard eMMC mmcblk2 with an
# Ubuntu LUKS volume on mmcblk2p3. Every fake command logs its argv to "$FAKE_LOG".

fake_blockdev_setup() {
  export FAKE_DIR="${BATS_TEST_TMPDIR:?}/fake"
  export FAKE_BLK_TABLE="$FAKE_DIR/blk.table"
  export FAKE_LOG="$FAKE_DIR/calls.log"
  mkdir -p "$FAKE_DIR/bin" "$FAKE_DIR/dev/mapper" "$FAKE_DIR/dev/lvm" "$FAKE_DIR/dev/disk/by-partuuid"
  : > "$FAKE_LOG"
  : > "$FAKE_BLK_TABLE"
  export PATH="$FAKE_DIR/bin:$PATH"
  export YUBIOS_TEST_FAKE_BLOCKDEVS=1
  export YUBIOS_DEV_DIR="$FAKE_DIR/dev"
  export YUBIOS_EFIVARS_DIR="$FAKE_DIR/efivars"
  cat > "$FAKE_DIR/bin/lsblk" <<'LSBLK'
#!/bin/bash
echo "lsblk $*" >> "$FAKE_LOG"
dev=""; pairs=0; col=""
for a in "$@"; do
  case "$a" in
    -*P*) pairs=1 ;;
  esac
  case "$a" in
    PKNAME|NAME) col="$a" ;;
    -*) ;;
    /*) dev="$a" ;;
  esac
done
base="$(basename "$dev")"
if [ "$pairs" = 1 ]; then
  while IFS='|' read -r n pk t fs pl lb; do
    [ -n "$n" ] || continue
    if [ "$n" = "$base" ] || [ "$pk" = "$base" ]; then
      printf 'NAME="%s/%s" TYPE="%s" FSTYPE="%s" PARTLABEL="%s" LABEL="%s"\n' "${YUBIOS_DEV_DIR:-/dev}" "$n" "$t" "$fs" "$pl" "$lb"
    fi
  done < "$FAKE_BLK_TABLE"
  exit 0
fi
while IFS='|' read -r n pk t fs pl lb; do
  if [ "$n" = "$base" ]; then
    if [ "$col" = PKNAME ]; then echo "$pk"; else echo "$n"; fi
    exit 0
  fi
done < "$FAKE_BLK_TABLE"
exit 32
LSBLK
  chmod +x "$FAKE_DIR/bin/lsblk"
}

# fake_stub <name> <body>: PATH stub that logs "<name> args" and runs <body>.
fake_stub() {
  printf '#!/bin/bash\necho "%s $*" >> "$FAKE_LOG"\n%s\n' "$1" "$2" > "$FAKE_DIR/bin/$1"
  chmod +x "$FAKE_DIR/bin/$1"
}

# fvf47 RockPro64 layout: boot SD mmcblk1 (+ optional p3) and eMMC mmcblk2 with Ubuntu LUKS.
fake_rockpro64_table() {
  cat > "$FAKE_BLK_TABLE" <<'TABLE'
mmcblk2||disk|||
mmcblk2p1|mmcblk2|part|vfat||
mmcblk2p2|mmcblk2|part|ext4||
mmcblk2p3|mmcblk2|part|crypto_LUKS||
mmcblk1||disk|||
mmcblk1p1|mmcblk1|part|vfat|ESP|EFI
mmcblk1p2|mmcblk1|part|ext4|yubiOS-root|yubiOS-root
TABLE
  touch "$YUBIOS_DEV_DIR/mmcblk1" "$YUBIOS_DEV_DIR/mmcblk1p1" "$YUBIOS_DEV_DIR/mmcblk1p2" \
        "$YUBIOS_DEV_DIR/mmcblk2" "$YUBIOS_DEV_DIR/mmcblk2p3"
}

# Write LoaderDevicePartUUID the way systemd-boot / U-Boot do: 4-byte attributes + UTF-16LE.
fake_loader_partuuid() {
  mkdir -p "$YUBIOS_EFIVARS_DIR"
  python3 -c 'import sys; open(sys.argv[1], "wb").write(b"\x06\x00\x00\x00" + sys.argv[2].encode("utf-16-le") + b"\x00\x00")' \
    "$YUBIOS_EFIVARS_DIR/LoaderDevicePartUUID-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f" "$1"
}
