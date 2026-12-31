#!/usr/bin/env bats
# Beta boot-log fixes from the fvf50/fvf51 ROCK 5B Boot 1 / Boot 2 UART logs, no hardware, no root:
#   F1  ab-etc-merge.sh pins the /usr upper mtime to the image /usr before the overlay
#       mount, so ldconfig.service (ConditionNeedsUpdate=/etc) does not rerun on Boot 2
#   F2  ab-etc-merge.sh makes the /run/yubiOS/ab/usr-base bind private and detaches it
#       right after the overlay mount (no run-yubiOS-ab-usr\x2dbase.mount at shutdown)
#   F4  bootloader-update.service masked in /usr/lib as well as /etc (preset-all error)
#   F5  yubiOS-chipsec-firstboot.service is x86-64 only (ARM64 WARN)
#   ostree-composefs-sync.sh keeps working when /sysroot/boot is a vfat ESP (EPERM symlink,
#       ci_test-uki-local-oci-vm 2026-11-19) and never rm -rf's the ESP's loader/
#   OMN-211 VM leg in tests/vm/test-uki-local-oci-ci.sh (read-only /usr overlay + usr-txn)
# Hermetic: absolute /run paths are re-rooted under $BATS_TEST_TMPDIR and every mount
# tool is a PATH stub that records its argv.
# shellcheck disable=SC2016

resolve() {
  if [ -f "$1" ]; then printf '%s/%s\n' "$(pwd -P)" "$1"; else printf '/%s\n' "$1"; fi
}

setup() {
  AB_SH="$(resolve usr/lib/yubiOS/ab-etc-merge.sh)"
  SYNC_SH="$(resolve usr/lib/yubiOS/ostree-composefs-sync.sh)"
  OVL_UNIT="$(resolve usr/lib/systemd/system/yubiOS-lvm-usr-overlay.service)"
  CHIPSEC_UNIT="$(resolve usr/lib/systemd/system/yubiOS-chipsec-firstboot.service)"
  DROPIN="$(resolve usr/lib/systemd/system/bootloader-update.service.d/10-skip-bcvk-virtiofs-root.conf)"
  CF="$(resolve Containerfile)"
  CFD="$(resolve Containerfile.dev)"
  VM_SH="$(resolve tests/vm/test-uki-local-oci-ci.sh)"
  W="$BATS_TEST_TMPDIR"
  R="$W/root"
  export LOG="$W/calls.log"
  : > "$LOG"
  # $R/dev: the re-rooted `2>/dev/null` redirects land in $R/dev/null
  mkdir -p "$W/bin" "$R/dev"
}

# `! cmd` never fails a bats test unless it is the last command (SC2314); refute does.
refute() {
  if "$@"; then
    echo "refuted command succeeded: $*" >&2
    return 1
  fi
}

stub() { # name body
  printf '#!/bin/bash\necho "%s $*" >> "$LOG"\n%s\n' "$1" "$2" > "$W/bin/$1"
  chmod +x "$W/bin/$1"
}

line_of() { # fixed-string file -> first line number
  grep -nF -- "$1" "$2" | head -n1 | cut -d: -f1
}

# The not-yet-overlay branch of ab-etc-merge.sh Part 2, re-rooted exactly like
# test-ab-etc-merge.bats does it.
ab_overlay_block() {
  sed 's#\([^A-Za-z0-9_.$}/-]\)/\(etc\|var\|dev\|usr\|run\)/#\1'"$R"'/\2/#g' "$AB_SH" \
    | sed -n '/^if \[ "$(findmnt -n -o FSTYPE \/usr /,/^fi$/p' > "$W/ab-block.sh"
  [ -s "$W/ab-block.sh" ]
}

# ── F1 + F2: ab-etc-merge.sh ─────────────────────────────────────────────────

@test "F1/F2: bind -> make-private -> upper mtime pin -> overlay -> detach, all before the ADR-035 block" {
  bind="$(line_of 'mount --bind /usr /run/yubiOS/ab/usr-base' "$AB_SH")"
  priv="$(line_of 'mount --make-private /run/yubiOS/ab/usr-base' "$AB_SH")"
  pin="$(line_of 'touch -c -m -r /run/yubiOS/ab/usr-base /run/yubiOS/ab/usr-a/upper' "$AB_SH")"
  ov="$(line_of 'mount -t overlay overlay' "$AB_SH")"
  det="$(line_of 'umount -l /run/yubiOS/ab/usr-base' "$AB_SH")"
  b="$(grep -n '^# ADR-035 begin' "$AB_SH" | cut -d: -f1)"
  for n in "$bind" "$priv" "$pin" "$ov" "$det" "$b"; do [ -n "$n" ]; done
  [ "$bind" -lt "$priv" ]
  [ "$priv" -lt "$pin" ]
  [ "$pin" -lt "$ov" ]
  [ "$ov" -lt "$det" ]
  [ "$det" -lt "$b" ]
  # still exactly one overlay mount line, and neither new command is fatal under set -e
  [ "$(grep -c 'mount -t overlay overlay' "$AB_SH")" -eq 1 ]
  grep -qF 'touch -c -m -r /run/yubiOS/ab/usr-base /run/yubiOS/ab/usr-a/upper 2>/dev/null || true' "$AB_SH"
  grep -qF 'umount -l /run/yubiOS/ab/usr-base 2>/dev/null || true' "$AB_SH"
  grep -qF 'mount --make-private /run/yubiOS/ab/usr-base 2>/dev/null || true' "$AB_SH"
  # the ADR-035 block (extracted and run on its own by test-runtime-integrity) is unchanged in scope
  run bash -c "sed -n '/^# ADR-035 begin/,/^# ADR-035 end/p' '$AB_SH' | grep -E 'usr-base|touch -c'"
  [ "$status" -ne 0 ]
}

@test "F1: the overlay branch pins the upper root mtime (ns) to the image /usr bind" {
  ab_overlay_block
  base="$R/run/yubiOS/ab/usr-base"
  upper="$R/run/yubiOS/ab/usr-a/upper"
  mkdir -p "$base" "$upper" "$R/run/yubiOS/ab/usr-a/work" "$R/run/yubiOS/ab/usr-b/lower"
  touch -m -d '@1700000000.123456789' "$base"
  touch -m -d '@1790000000.5' "$upper"
  stub findmnt 'echo ext4'
  stub mountpoint 'exit 1'
  stub mount 'exit 0'
  stub umount 'exit 0'
  run env PATH="$W/bin:$PATH" bash -c "set -euo pipefail; . '$W/ab-block.sh'"
  [ "$status" -eq 0 ]
  [ "$(stat -c %y "$upper")" = "$(stat -c %y "$base")" ]
  [ "$(stat -c %Y "$upper")" -eq 1700000000 ]
}

@test "F2: overlay branch call order ends with a lazy detach of the base bind" {
  ab_overlay_block
  mkdir -p "$R/run/yubiOS/ab/usr-base" "$R/run/yubiOS/ab/usr-a/upper"
  stub findmnt 'echo ext4'
  stub mountpoint 'exit 1'
  stub mount 'exit 0'
  stub umount 'exit 0'
  run env PATH="$W/bin:$PATH" bash -c "set -euo pipefail; . '$W/ab-block.sh'"
  [ "$status" -eq 0 ]
  cat "$LOG"
  b="$R/run/yubiOS/ab/usr-base"
  mapfile -t calls < <(grep -E '^(mount|umount) ' "$LOG")
  [ "${calls[0]}" = "mount --bind /usr $b" ]
  [ "${calls[1]}" = "mount -o remount,ro,bind $b" ]
  [ "${calls[2]}" = "mount --make-private $b" ]
  [[ "${calls[3]}" == "mount -t overlay overlay -o lowerdir=$R/run/yubiOS/ab/usr-b/lower:$b,upperdir=$R/run/yubiOS/ab/usr-a/upper,workdir=$R/run/yubiOS/ab/usr-a/work /usr" ]]
  [ "${calls[4]}" = "umount -l $b" ]
  [ "${#calls[@]}" -eq 5 ]
}

@test "F1/F2: a missing upper or a failing umount never fails the unit; an existing overlay skips the branch" {
  ab_overlay_block
  stub findmnt 'echo ext4'
  stub mountpoint 'exit 0'
  stub mount 'exit 0'
  stub umount 'exit 32'
  run env PATH="$W/bin:$PATH" bash -c "set -euo pipefail; . '$W/ab-block.sh'"
  [ "$status" -eq 0 ]
  [ ! -e "$R/run/yubiOS/ab/usr-a/upper" ]          # touch -c never creates it
  refute grep -q -- '--bind /usr' "$LOG"           # base already mounted: no re-bind
  grep -q 'umount -l' "$LOG"
  : > "$LOG"
  stub findmnt 'echo overlay'
  run env PATH="$W/bin:$PATH" bash -c "set -euo pipefail; . '$W/ab-block.sh'"
  [ "$status" -eq 0 ]
  refute grep -qE '^(mount|umount) ' "$LOG"
}

@test "F2: nothing outside ab-etc-merge.sh reads /run/yubiOS/ab/usr-base at runtime" {
  root="$(cd "$(dirname "$AB_SH")/../../.." && pwd -P)"
  [ -f "$root/Containerfile" ] || skip "repo checkout not available"
  run bash -c "grep -rlF '/run/yubiOS/ab/usr-base' '$root/usr' '$root/scripts' 2>/dev/null | sed 's#^$root/##' | LC_ALL=C sort"
  [ "$status" -eq 0 ]
  echo "$output"
  [ "$output" = "$(printf '%s\n' usr/lib/systemd/system/yubiOS-lvm-usr-overlay.service usr/lib/yubiOS/ab-etc-merge.sh)" ]
  # the unit only ever unmounts it (ExecStop, best effort); its ExecStart/Condition stay as tested
  grep -qx 'ExecStart=/usr/lib/yubiOS/ab-etc-merge.sh' "$OVL_UNIT"
  grep -qx 'ConditionPathExists=/dev/mapper/crypt' "$OVL_UNIT"
  run grep -oF '/run/yubiOS/ab/usr-base' "$OVL_UNIT"
  [ "${#lines[@]}" -eq 1 ]
  grep -qF 'umount -l /run/yubiOS/ab/usr-base 2>/dev/null || true' "$OVL_UNIT"
}

@test "Wave 2B: ExecStop lazily detaches the yubios-var binds after /var/home and before vgchange -an" {
  stop="$(grep '^ExecStop=' "$OVL_UNIT")"
  [ "$(grep -c '^ExecStop=' "$OVL_UNIT")" -eq 1 ]
  [[ "$stop" == *'umount /var/home 2>/dev/null || true; umount -l /var/lib/yubiOS/oci /var/lib/containers /run/yubiOS/var-bulk 2>/dev/null || true; umount -l /usr 2>/dev/null || true;'* ]]
  [[ "$stop" == *"; lvm vgchange -an lvm 2>/dev/null || true'" ]]
  h="${stop%%umount /var/home*}"; v="${stop%%umount -l /var/lib/yubiOS/oci*}"; g="${stop%%lvm vgchange -an*}"
  [ "${#h}" -lt "${#v}" ] && [ "${#v}" -lt "${#g}" ]
  # the unit never orders itself against the display manager
  refute grep -qE 'gdm\.service|display-manager\.service' "$OVL_UNIT"
  grep -qx 'ExecStart=/usr/lib/yubiOS/ab-etc-merge.sh' "$OVL_UNIT"
  grep -qx 'ConditionPathExists=/dev/mapper/crypt' "$OVL_UNIT"
}

@test "Wave 2B: journald drop-in caps the persistent and runtime journal so p2 never fills" {
  J="$(resolve usr/lib/systemd/journald.conf.d/yubiOS-journal.conf)"
  [ -f "$J" ]
  [ "$(head -n1 "$J")" = '# SPDX-License-Identifier: LGPL-2.1-or-later' ]
  grep -qx '\[Journal\]' "$J"
  grep -qx 'SystemMaxUse=128M' "$J"
  grep -qx 'SystemKeepFree=512M' "$J"
  grep -qx 'RuntimeMaxUse=64M' "$J"
  # only [Journal] keys, no Storage= override (persistent stays the default)
  run grep -vE '^(#.*|\[Journal\]|SystemMaxUse=128M|SystemKeepFree=512M|RuntimeMaxUse=64M|)$' "$J"
  [ "$status" -ne 0 ]
}

# ── F4: bootloader-update.service mask ───────────────────────────────────────

@test "F4: bootloader-update.service is masked in /usr/lib and /etc in Containerfile and Containerfile.dev" {
  for f in "$CF" "$CFD"; do
    [ -f "$f" ] || skip "Containerfiles are repo-only"
    e="$(line_of "ln -sf /dev/null /etc/systemd/system/bootloader-update.service && \\" "$f")"
    u="$(line_of "ln -sf /dev/null /usr/lib/systemd/system/bootloader-update.service && \\" "$f")"
    [ -n "$e" ] && [ -n "$u" ]
    [ "$u" -eq $((e + 1)) ]
    # same precedent as geoclue: both masks in the same RUN chain, no pipe added
    grep -qF "ln -sf /dev/null /usr/lib/systemd/system/geoclue.service && \\" "$f"
    run sed -n "${u}p" "$f"
    [[ "$output" != *"|"* ]]
  done
  # the bcvk ExecCondition drop-in still ships (test-bootloader-update-unit.bats)
  [ -f "$DROPIN" ]
}

# ── F5: CHIPSEC x86-64 only ─────────────────────────────────────────────────

@test "F5: yubiOS-chipsec-firstboot.service carries ConditionArchitecture=x86-64 in [Unit]" {
  unit_end="$(grep -n '^\[Service\]' "$CHIPSEC_UNIT" | cut -d: -f1)"
  arch="$(grep -n '^ConditionArchitecture=x86-64$' "$CHIPSEC_UNIT" | cut -d: -f1)"
  [ -n "$arch" ] && [ "$arch" -lt "$unit_end" ]
  [ "$(grep -c '^ConditionArchitecture=' "$CHIPSEC_UNIT")" -eq 1 ]
  grep -qx 'ConditionFirstBoot=yes' "$CHIPSEC_UNIT"
  grep -qx 'ConditionSecurity=measured-os' "$CHIPSEC_UNIT"
  if command -v systemd-analyze >/dev/null 2>&1 && systemd-analyze condition --help >/dev/null 2>&1; then
    run systemd-analyze condition 'ConditionArchitecture=x86-64'
    case "$(uname -m)" in
      x86_64) [ "$status" -eq 0 ] ;;
      *) [ "$status" -ne 0 ] ;;
    esac
  fi
}

# ── ostree-composefs-sync.sh on a vfat /sysroot/boot ─────────────────────────

sync_fn() { # extract boot_symlink_capable() into $W/fn.sh
  sed -n '/^boot_symlink_capable() {/,/^}/p' "$SYNC_SH" > "$W/fn.sh"
  [ -s "$W/fn.sh" ]
}

@test "sync: boot_symlink_capable accepts a symlink-capable dir and leaves no probe behind" {
  sync_fn
  mkdir -p "$W/boot"
  run bash -c ". '$W/fn.sh'; boot_symlink_capable '$W/boot'"
  [ "$status" -eq 0 ]
  [ -z "$(ls -A "$W/boot")" ]
}

@test "sync: boot_symlink_capable rejects a dir where ln -s fails (vfat EPERM) and cleans up" {
  sync_fn
  mkdir -p "$W/boot"
  stub ln 'echo "ln: failed to create symbolic link: Operation not permitted" >&2; exit 1'
  run env PATH="$W/bin:$PATH" bash -c ". '$W/fn.sh'; boot_symlink_capable '$W/boot'"
  [ "$status" -eq 1 ]
  [ -z "$(ls -A "$W/boot")" ]
}

@test "sync: the vfat fallback runs before the loader rm -rf / ln -sfn and keeps the ESP at /run/yubiOS/efi" {
  probe="$(line_of 'if ! boot_symlink_capable "$sysroot/boot"; then' "$SYNC_SH")"
  esp="$(line_of 'mount --bind "$sysroot/boot" /run/yubiOS/efi' "$SYNC_SH")"
  tmp="$(line_of 'mount --bind /run/yubiOS/ostree-boot "$sysroot/boot"' "$SYNC_SH")"
  rmrf="$(line_of 'rm -rf "$sysroot/boot/loader"' "$SYNC_SH")"
  lns="$(line_of 'ln -sfn loader.1 "$sysroot/boot/loader"' "$SYNC_SH")"
  efi="$(line_of 'if findmnt -rn -t vfat /boot >/dev/null 2>&1 && ! mountpoint -q /run/yubiOS/efi; then' "$SYNC_SH")"
  for n in "$probe" "$esp" "$tmp" "$rmrf" "$lns" "$efi"; do [ -n "$n" ]; done
  [ "$efi" -lt "$probe" ]
  [ "$probe" -lt "$esp" ]
  [ "$esp" -lt "$tmp" ]
  [ "$tmp" -lt "$rmrf" ]
  [ "$rmrf" -lt "$lns" ]
  bash -n "$SYNC_SH"
}

@test "sync: on a vfat /sysroot/boot the fallback binds the ESP to /run/yubiOS/efi and tmpfs over /sysroot/boot" {
  sync_fn
  sed 's#\([^A-Za-z0-9_.$}/-]\)/run/#\1'"$R"'/run/#g' "$SYNC_SH" \
    | sed -n '/^  mkdir -p "$sysroot\/boot" 2>\/dev\/null || true$/,/^  fi$/p' > "$W/fallback.sh"
  [ -s "$W/fallback.sh" ]
  sysroot="$W/sysroot"
  mkdir -p "$sysroot/boot/loader/entries" "$R/run/yubiOS/efi"
  printf 'title esp\n' > "$sysroot/boot/loader/entries/esp.conf"
  stub ln 'exit 1'
  stub findmnt '[ "$1 $2 $3" = "-rn -t vfat" ] && exit 0; exit 1'
  stub mountpoint 'exit 1'
  stub mount 'exit 0'
  run env PATH="$W/bin:$PATH" sysroot="$sysroot" bash -c "set -euo pipefail; . '$W/fn.sh'; . '$W/fallback.sh'"
  [ "$status" -eq 0 ]
  cat "$LOG"
  grep -qx "mount --bind $sysroot/boot $R/run/yubiOS/efi" "$LOG"
  grep -qx "mount --make-private $R/run/yubiOS/efi" "$LOG"
  grep -qx "mount --bind $R/run/yubiOS/ostree-boot $sysroot/boot" "$LOG"
  grep -qx "mount --make-private $sysroot/boot" "$LOG"
  [ -d "$R/run/yubiOS/ostree-boot" ]
  # the ESP's own loader/ is untouched by the fallback
  [ -s "$sysroot/boot/loader/entries/esp.conf" ]
  [[ "$output" == *"cannot hold symlinks"* ]]
}

@test "sync: a symlink-capable /sysroot/boot (ext4 on hardware, fvf50/fvf51) mounts nothing new" {
  sync_fn
  sed 's#\([^A-Za-z0-9_.$}/-]\)/run/#\1'"$R"'/run/#g' "$SYNC_SH" \
    | sed -n '/^  mkdir -p "$sysroot\/boot" 2>\/dev\/null || true$/,/^  fi$/p' > "$W/fallback.sh"
  sysroot="$W/sysroot"
  mkdir -p "$sysroot"
  stub mount 'exit 0'
  run env PATH="$W/bin:$PATH" sysroot="$sysroot" bash -c "set -euo pipefail; . '$W/fn.sh'; . '$W/fallback.sh'"
  [ "$status" -eq 0 ]
  [ -d "$sysroot/boot" ]
  refute grep -q '^mount' "$LOG"
  [ -z "$(ls -A "$sysroot/boot")" ]
}

# ── OMN-211 VM leg + vfat regression in test-uki-local-oci-ci.sh ─────────────

@test "VM: test-uki-local-oci-ci.sh --self-test covers the sync script and yubiOS-usr-txn" {
  [ -f "$VM_SH" ] || skip "tests/vm is repo-only"
  run "$VM_SH" --self-test
  [ "$status" -eq 0 ]
  [[ "$output" == *"PASS: ADR-034 self-test syntax verified"* ]]
  grep -qF '"${REPO_ROOT}/usr/lib/yubiOS/ostree-composefs-sync.sh"' "$VM_SH"
  grep -qF '"${REPO_ROOT}/usr/lib/yubiOS/usr-txn.sh"; do' "$VM_SH"
  # usr-txn.sh ships into the guest checkout tarball
  grep -qE '^  usr/lib/yubiOS/usr-txn.sh \\$' "$VM_SH"
}

@test "VM: assertion 2f reproduces the vfat /sysroot/boot EPERM state and checks the ESP survives" {
  [ -f "$VM_SH" ] || skip "tests/vm is repo-only"
  grep -qF 'mount -t vfat -o loop "$WORK/vfat-esp.img" /sysroot/boot' "$VM_SH"
  grep -qF 'if ln -s loader.1 /sysroot/boot/.symlink-probe 2>/dev/null; then' "$VM_SH"
  grep -qF 'test -L /sysroot/boot/loader' "$VM_SH"
  grep -qF 'test "$(readlink /sysroot/boot/loader)" = "loader.1"' "$VM_SH"
  grep -qF 'test -s "/run/yubiOS/efi/loader/entries/$(basename "$BLS_CONF")"' "$VM_SH"
  # the reproduction runs before the sync script
  [ "$(line_of '/sysroot/boot/.symlink-probe' "$VM_SH")" -lt "$(line_of 'ostree-composefs-sync.sh" --boot-sync' "$VM_SH")" ]
}

@test "VM: assertion 2g (OMN-211) checks EROFS on the ro /usr overlay and usr-txn namespace writes" {
  [ -f "$VM_SH" ] || skip "tests/vm is repo-only"
  grep -qF 'Assertion 2g: OMN-211' "$VM_SH"
  grep -qF 'mount -o remount,bind,ro "$WORK/usr-merged"' "$VM_SH"
  grep -qF 'touch "$WORK/usr-merged/bin/yubios-tamper" 2>"$WORK/tamper.err"' "$VM_SH"
  grep -qF 'grep -q "Read-only file system" "$WORK/tamper.err"' "$VM_SH"
  grep -qF 'export YUBIOS_USR_DIR="$WORK/usr-merged"' "$VM_SH"
  grep -qF 'export YUBIOS_USR_UPPER_DIR="$WORK/usr-a/upper"' "$VM_SH"
  grep -qF '"$TXN" --refresh-manifest' "$VM_SH"
  grep -qF 'test "$after" != "$before"' "$VM_SH"
  grep -qF 'if "$TXN" /bin/false; then' "$VM_SH"
  # 2g sits inside the in-guest block, after 2f, before the block closes
  g="$(line_of 'Assertion 2g: OMN-211' "$VM_SH")"
  f="$(line_of 'Assertion 2f:' "$VM_SH")"
  close="$(line_of "' || die \"in-guest ADR-034 UKI re-sign" "$VM_SH")"
  [ "$f" -lt "$g" ] && [ "$g" -lt "$close" ]
  # the env hooks the VM leg relies on exist in usr-txn.sh
  TXN_SH="$(resolve usr/lib/yubiOS/usr-txn.sh)"
  grep -qF 'USR_DIR="${YUBIOS_USR_DIR:-/usr}"' "$TXN_SH"
  grep -qF 'UPPER_DIR="${YUBIOS_USR_UPPER_DIR:-/run/yubiOS/ab/usr-a/upper}"' "$TXN_SH"
  grep -qF 'MANIFEST="${YUBIOS_USR_UPPER_MANIFEST:-/run/yubiOS/usr-upper.manifest}"' "$TXN_SH"
  grep -qF 'DIGEST="${YUBIOS_USR_UPPER_SHA256:-/run/yubiOS/usr-upper.sha256}"' "$TXN_SH"
}

@test "VM: the in-guest single-quoted block holds no single quote that would end it early" {
  [ -f "$VM_SH" ] || skip "tests/vm is repo-only"
  start="$(line_of "log \"2. Mount 3-way OverlayFS" "$VM_SH")"
  close="$(line_of "' || die \"in-guest ADR-034 UKI re-sign" "$VM_SH")"
  run bash -c "sed -n '$((start + 2)),$((close - 1))p' '$VM_SH' | grep -c \"'\""
  [ "$output" = "0" ]
  bash -n "$VM_SH"
}
