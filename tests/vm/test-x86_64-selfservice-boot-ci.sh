#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# tests/vm/test-x86_64-selfservice-boot-ci.sh (OMN-213, OMN-209 x86_64 leg, ADR-036)
#
# Boots a writable copy of the self-service x86_64-uefi media that
# scripts/build-board-sd-image.sh just produced (owner-setup-mode, from the
# digest-pinned production :latest), under QEMU q35 + OVMF in Setup Mode:
#   * OVMF_CODE_4M.secboot.fd (SMM, enforcing build) with a FRESH copy of the
#     distro's blank OVMF_VARS_4M.fd, so the firmware has no PK: SetupMode=1,
#     SecureBoot=0, exactly what an owner's x86_64 box looks like before
#     enroll-sb.sh runs.
#   * swtpm TPM 2.0 (tpm-tis), so systemd-stub measures the UKI and
#     yubiOS-enroll.service's ConditionSecurity=measured-os can hold.
#   * The image is attached as a removable USB stick (qemu-xhci + usb-storage),
#     the documented install medium (docs/INSTALL.md, ADR-036).
#
# Nothing on the image is modified before boot. The in-guest probe arrives as
# SMBIOS Type 11 system credentials (systemd.system-credentials(7)):
#   systemd.extra-unit.yubios-selfservice-probe.service   the probe unit
#   systemd.unit-dropin.multi-user.target                 Wants= the probe
#   yubios.selfservice-probe                              the probe script
#   io.systemd.stub.kernel-cmdline-extra                  console=ttyS0 (honored
#                                                         only with SecureBoot=0)
# The probe writes its verdict straight to /dev/ttyS0 and /dev/kmsg, so the
# production 'splash quiet' cmdline does not hide it.
#
# Checks:
#   offline (before boot, read-only loop of the writable copy)
#     GPT: ESP (c12a7328-...) + DPS x86-64 root (4f68bce3-...) named yubiOS-root;
#     root fs ext4 LABEL=yubiOS-root; ESP carries KEY_STAGING=owner-setup-mode,
#     no *.auth/*.esl/*.key/*.crt/*.cer/*.der/*.pem/*.p12, no entry under
#     loader/keys/ (systemd-boot auto-enroll content), no PEM blocks, no 'YUBIOS Test Slot 9a' (the
#     SIGNKEY=test slot 9a cert) anywhere on the ESP outside the Authenticode
#     signature table of a CI-signed PE (that table holds the signer cert by
#     design and enroll-sb.sh re-signs with the owner key); root carries no
#     /etc/yubiOS/.dev-image, /usr/lib/yubiOS/.dev-image or /etc/yubiOS/dev-mode.
#   runtime (in-guest probe)
#     SetupMode=1 and SecureBoot=0 from efivars; dev_mode=absent (.dev-image
#     and dev-mode markers); swu2f=absent (passless binary, its uhid
#     modules-load.d, udev rule, any *passless*/*swu2f*/*soft*fido* unit);
#     autologin=absent (Containerfile.dev getty drop-ins); composefs=mounted
#     (composefs= on /proc/cmdline, / is overlay/erofs, /sysroot is the
#     LABEL=yubiOS-root device); yubiOS-enroll.service observed past its
#     CHIPSEC ExecCondition gate (SubState start-pre or start: the wizard is
#     on the console waiting for the owner's U2F/HSM; with no key attached
#     wait_for_u2f_hsm gives up after about 30 s, so the probe polls every
#     second); zero failed units at that moment. On a FAIL verdict the probe
#     also writes systemctl status of the failed units, the enroll and CHIPSEC
#     units and the CHIPSEC status file to serial.
#   The CI verdict is the exact line
#     [yubiOS] SELF_SERVICE_X86_BOOT_OK SetupMode=1 SecureBoot=0 dev_mode=absent composefs=mounted
#
# Usage (root, x86_64 host):
#   sudo -E bash tests/vm/test-x86_64-selfservice-boot-ci.sh \
#     --image dist/yubios-x86_64-uefi.img.zst \
#     [--manifest dist/yubios-x86_64-uefi.MANIFEST.txt] [--work DIR] [--timeout SEC]
# Env: YUBIOS_SELFSERVICE_DISK_BUS=usb|virtio (default usb).
# Exit: 0 pass, 1 fail, 2 usage error.
set -euo pipefail

die()  { printf '::error::[selfservice-boot] %s\n' "$*" >&2; exit 1; }
log()  { printf '=== [selfservice-boot] %s ===\n' "$*"; }
need() { command -v "$1" >/dev/null 2>&1 || die "missing required tool: $1"; }

IMAGE="" MANIFEST="" WORK="${RUNNER_TEMP:-/tmp}/selfservice-boot" BOOT_TIMEOUT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --image) IMAGE="${2:-}"; shift 2 ;;
    --manifest) MANIFEST="${2:-}"; shift 2 ;;
    --work) WORK="${2:-}"; shift 2 ;;
    --timeout) BOOT_TIMEOUT="${2:-}"; shift 2 ;;
    -h|--help) sed -n '2,58p' "$0"; exit 0 ;;
    *) printf 'usage error: unknown argument %s\n' "$1" >&2; exit 2 ;;
  esac
done
[ -n "$IMAGE" ] || { printf 'usage error: --image is required\n' >&2; exit 2; }
[ -f "$IMAGE" ] || die "image $IMAGE not found"
[ "$(id -u)" -eq 0 ] || die "run as root (losetup, mount, swtpm)"
[ "$(uname -m)" = x86_64 ] || die "x86_64-uefi media must be booted on an x86_64 host"
for t in zstd losetup sfdisk blkid mount umount findmnt qemu-system-x86_64 swtpm base64 sha256sum timeout python3; do need "$t"; done

DISK_BUS="${YUBIOS_SELFSERVICE_DISK_BUS:-usb}"
case "$DISK_BUS" in usb|virtio) ;; *) die "YUBIOS_SELFSERVICE_DISK_BUS must be usb or virtio" ;; esac
OVMF_DIR=/usr/share/OVMF
OVMF_CODE="$OVMF_DIR/OVMF_CODE_4M.secboot.fd"
OVMF_VARS_BLANK="$OVMF_DIR/OVMF_VARS_4M.fd"
[ -f "$OVMF_CODE" ] || die "missing $OVMF_CODE (ovmf package)"
[ -f "$OVMF_VARS_BLANK" ] || die "missing $OVMF_VARS_BLANK (ovmf package)"
if [ -c /dev/kvm ] && [ -w /dev/kvm ]; then
  ACCEL=kvm CPU=host SMP=4 BOOT_TIMEOUT="${BOOT_TIMEOUT:-1200}"
else
  echo "::warning::/dev/kvm unavailable: booting under TCG (slow)"
  ACCEL=tcg CPU=max SMP=2 BOOT_TIMEOUT="${BOOT_TIMEOUT:-3000}"
fi

OK_MARKER='[yubiOS] SELF_SERVICE_X86_BOOT_OK SetupMode=1 SecureBoot=0 dev_mode=absent composefs=mounted'
ESP_TYPE=c12a7328-f81f-11d2-ba4b-00a0c93ec93b
ROOT_TYPE=4f68bce3-e8cd-4db1-96e7-fbcaf984b709

rm -rf "$WORK"
mkdir -p "$WORK/evidence" "$WORK/cred" "$WORK/mnt/esp" "$WORK/mnt/root"
EVID="$WORK/evidence"
RAW="$WORK/selfservice-boot.img"
LOOP="" SWTPM_PID="" QEMU_PID="" TPMDIR=""
cleanup() {
  set +e
  [ -z "$QEMU_PID" ] || kill "$QEMU_PID" 2>/dev/null
  mountpoint -q "$WORK/mnt/esp" && umount "$WORK/mnt/esp"
  mountpoint -q "$WORK/mnt/root" && umount "$WORK/mnt/root"
  [ -z "$LOOP" ] || losetup --detach "$LOOP" 2>/dev/null
  [ -z "$SWTPM_PID" ] || kill "$SWTPM_PID" 2>/dev/null
  if [ -n "$TPMDIR" ]; then
    cp -f "$TPMDIR/swtpm.log" "$EVID/swtpm.log" 2>/dev/null
    rm -rf "$TPMDIR"
  fi
  rm -f "$RAW"
  chmod -R a+rX "$EVID" 2>/dev/null
}
trap cleanup EXIT

# ---------------------------------------------------------------- writable copy
log "Writable copy of the shipped media: $IMAGE -> $RAW"
case "$IMAGE" in
  *.zst) zstd -d -q --long=27 --sparse -f -o "$RAW" "$IMAGE" ;;
  *) cp --sparse=always -f "$IMAGE" "$RAW" ;;
esac
size="$(stat -c '%s' "$RAW")"
if [ -n "$MANIFEST" ] && [ -f "$MANIFEST" ]; then
  cp -f "$MANIFEST" "$EVID/"
  want="$(sed -n 's/^decompressed_size_bytes=//p' "$MANIFEST" | head -n1)"
  [ -z "$want" ] || [ "$want" = "$size" ] || die "decompressed size $size != MANIFEST decompressed_size_bytes=$want"
  grep -q '^secure_boot_key_staging=owner-setup-mode' "$MANIFEST" || die "MANIFEST does not declare owner-setup-mode key staging"
fi
echo "raw_size_bytes=$size" > "$EVID/offline-audit.txt"

# ---------------------------------------------------------------- offline audit
log "Offline audit: GPT, ESP key staging, root dev markers"
LOOP="$(losetup --find --show --partscan --read-only "$RAW")"
case "$LOOP" in /dev/loop[0-9]*) ;; *) die "losetup returned '$LOOP'" ;; esac
udevadm settle 2>/dev/null || true
sfdisk --json "$LOOP" > "$EVID/sfdisk.json"
python3 - "$EVID/sfdisk.json" "$ESP_TYPE" "$ROOT_TYPE" <<'PY'
import json, sys
parts = json.load(open(sys.argv[1]))["partitiontable"]["partitions"]
esp_t, root_t = sys.argv[2].lower(), sys.argv[3].lower()
types = [p.get("type", "").lower() for p in parts]
if len(parts) != 2:
    sys.exit(f"FAIL: expected 2 GPT partitions (ESP + root), found {len(parts)}")
if types[0] != esp_t:
    sys.exit(f"FAIL: partition 1 type {types[0]} is not the ESP {esp_t}")
if types[1] != root_t:
    sys.exit(f"FAIL: partition 2 type {types[1]} is not the DPS x86-64 root {root_t}")
if parts[1].get("name") != "yubiOS-root":
    sys.exit(f"FAIL: partition 2 name {parts[1].get('name')!r} is not yubiOS-root")
print("PASS gpt: ESP + DPS x86-64 root (yubiOS-root)")
PY
[ "$(blkid -o value -s TYPE "${LOOP}p1")" = vfat ] || die "p1 is not vfat"
[ "$(blkid -o value -s TYPE "${LOOP}p2")" = ext4 ] || die "p2 is not ext4"
[ "$(blkid -o value -s LABEL "${LOOP}p2")" = yubiOS-root ] || die "p2 filesystem label is not yubiOS-root"
blkid "${LOOP}p1" "${LOOP}p2" >> "$EVID/offline-audit.txt"

mount -o ro "${LOOP}p1" "$WORK/mnt/esp"
ESP="$WORK/mnt/esp"
(cd "$ESP" && find . -type f -printf '%10s %p\n' | sort -k2) > "$EVID/esp-files.txt"
[ "$(cat "$ESP/EFI/yubiOS/KEY_STAGING" 2>/dev/null || true)" = owner-setup-mode ] \
  || die "ESP lacks EFI/yubiOS/KEY_STAGING=owner-setup-mode"
[ -f "$ESP/EFI/BOOT/BOOTX64.EFI" ] || die "ESP lacks the removable-media loader EFI/BOOT/BOOTX64.EFI"
keyfiles="$(find "$ESP" -type f \( -iname '*.auth' -o -iname '*.esl' -o -iname '*.key' -o -iname '*.crt' \
  -o -iname '*.cer' -o -iname '*.der' -o -iname '*.pem' -o -iname '*.p12' -o -iname '*.pfx' \) -printf '%P\n')"
[ -z "$keyfiles" ] || die "ESP carries Secure Boot variable payloads or key material: $(echo "$keyfiles" | tr '\n' ' ')"
# bootctl install always creates an empty loader/keys/ (systemd bootctl-install.c
# esp_subdirs); systemd-boot only auto-enrolls from loader/keys/<name>/*.auth, so the
# check fails on any entry below loader/keys/, and on loader/keys being a non-directory.
sdkeys="$(find "$ESP" -maxdepth 2 -ipath "$ESP/loader/keys" 2>/dev/null | head -n1 || true)"
if [ -n "$sdkeys" ]; then
  [ -d "$sdkeys" ] || die "ESP loader/keys is not a directory"
  if find "$sdkeys" -mindepth 1 | grep -q .; then
    die "ESP carries systemd-boot loader/keys/ auto-enroll content: $(cd "$sdkeys" && find . -mindepth 1 | tr '\n' ' ')"
  fi
  echo "note: empty loader/keys/ present (bootctl install esp_subdirs), no auto-enroll content" >> "$EVID/offline-audit.txt"
fi
if grep -rlaF -e '-----BEGIN' "$ESP" | grep -q .; then
  die "ESP carries a PEM block: $(grep -rlaF -e '-----BEGIN' "$ESP" | tr '\n' ' ')"
fi
# Every CI-signed PE on the ESP embeds its signer certificate (the image db.crt,
# CN=YUBIOS Test Slot 9a under SIGNKEY=test) in its Authenticode WIN_CERTIFICATE
# table, PE data directory 4. That table is the signature that sbverify checked
# and that enroll-sb.sh replaces with the owner's slot 9a signature, so the scan
# skips it and fails on the slot 9a CN in any other byte range of any ESP file.
slot9a="$(python3 - "$ESP" <<'PY'
import os
import struct
import sys

NEEDLE = b"YUBIOS Test Slot 9a"
root = sys.argv[1]


def cert_table(b):
    """Return the (start, end) byte range of the Authenticode table, or None."""
    if len(b) < 0x40 or b[:2] != b"MZ":
        return None
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    if pe + 24 > len(b) or b[pe:pe + 4] != b"PE\0\0":
        return None
    opt = pe + 24
    magic = struct.unpack_from("<H", b, opt)[0]
    if magic == 0x10B:
        dd = opt + 96
    elif magic == 0x20B:
        dd = opt + 112
    else:
        return None
    if dd + 40 > len(b) or struct.unpack_from("<I", b, dd - 4)[0] < 5:
        return None
    off, size = struct.unpack_from("<II", b, dd + 32)
    if size == 0 or off + size > len(b):
        return None
    return off, off + size


for dirpath, _dirs, names in sorted(os.walk(root)):
    for name in sorted(names):
        path = os.path.join(dirpath, name)
        rel = os.path.relpath(path, root)
        with open(path, "rb") as f:
            b = f.read()
        hits = []
        i = b.find(NEEDLE)
        while i != -1:
            hits.append(i)
            i = b.find(NEEDLE, i + 1)
        if not hits:
            continue
        table = cert_table(b)
        outside = [h for h in hits if not (table and table[0] <= h < table[1])]
        if outside:
            print(f"STAGED {rel} offsets={','.join(map(str, outside))}")
        else:
            print(f"SIGNER {rel} authenticode_table={table[0]}+{table[1] - table[0]} hits={len(hits)}")
PY
)" || die "slot 9a certificate scan of the ESP failed"
printf '%s\n' "$slot9a" | sed -n 's/^SIGNER /note: slot 9a CN only inside the Authenticode signature: /p' >> "$EVID/offline-audit.txt"
staged="$(printf '%s\n' "$slot9a" | sed -n 's/^STAGED //p')"
[ -z "$staged" ] || die "ESP carries the SIGNKEY=test slot 9a certificate outside an Authenticode signature: $(echo "$staged" | tr '\n' ' ')"
if [ -f "$ESP/loader/loader.conf" ]; then
  { echo "--- loader/loader.conf"; cat "$ESP/loader/loader.conf"; } >> "$EVID/offline-audit.txt"
  if grep -Eq '^[[:space:]]*secure-boot-enroll[[:space:]]+(force|manual|if-safe)' "$ESP/loader/loader.conf"; then
    die "loader.conf enables systemd-boot secure-boot-enroll on owner-setup-mode media"
  fi
fi
if command -v sbverify >/dev/null 2>&1; then
  while IFS= read -r -d '' efi; do
    { echo "--- sbverify --list ${efi#"$ESP"/}"; sbverify --list "$efi" 2>&1 | sed -n '1,12p'; } >> "$EVID/offline-audit.txt" || true
  done < <(find "$ESP/EFI" -type f -iname '*.efi' -print0)
fi
echo "PASS esp: KEY_STAGING=owner-setup-mode, no PK/KEK/db payloads, no key material, no loader/keys content, no SIGNKEY=test slot 9a cert outside Authenticode signatures"
umount "$ESP"

mount -o ro,noload "${LOOP}p2" "$WORK/mnt/root" 2>/dev/null || mount -o ro "${LOOP}p2" "$WORK/mnt/root"
ROOT="$WORK/mnt/root"
ls -la "$ROOT" >> "$EVID/offline-audit.txt"
devmarks="$(find "$ROOT" -xdev \( -path '*/etc/yubiOS/.dev-image' -o -path '*/usr/lib/yubiOS/.dev-image' \
  -o -path '*/etc/yubiOS/dev-mode' \) -printf '%P\n' 2>/dev/null || true)"
[ -z "$devmarks" ] || die "root carries dev-image markers: $(echo "$devmarks" | tr '\n' ' ')"
echo "PASS root: no .dev-image or dev-mode marker on the deployed /etc or /usr"
umount "$ROOT"
losetup --detach "$LOOP"; LOOP=""

# ---------------------------------------------------------------- firmware + TPM
log "Firmware: $OVMF_CODE + fresh blank $(basename "$OVMF_VARS_BLANK") (SetupMode=1, SecureBoot=0)"
cp -f "$OVMF_CODE" "$WORK/OVMF_CODE.fd"
cp -f "$OVMF_VARS_BLANK" "$WORK/OVMF_VARS.fd"
cmp -s "$WORK/OVMF_VARS.fd" "$OVMF_VARS_BLANK" || die "VARS copy differs from the distro blank store"
{
  echo "ovmf_code=$OVMF_CODE sha256=$(sha256sum "$OVMF_CODE" | cut -d' ' -f1)"
  echo "ovmf_vars_blank=$OVMF_VARS_BLANK sha256=$(sha256sum "$OVMF_VARS_BLANK" | cut -d' ' -f1)"
  echo "ovmf_pkg=$(dpkg-query -W -f='${Version}' ovmf 2>/dev/null || echo n/a)"
  echo "qemu=$(qemu-system-x86_64 --version | head -n1)"
  echo "swtpm=$(swtpm --version 2>&1 | head -n1)"
  echo "accel=$ACCEL cpu=$CPU smp=$SMP disk_bus=$DISK_BUS boot_timeout=${BOOT_TIMEOUT}s"
} > "$EVID/firmware.txt"
cat "$EVID/firmware.txt"

# swtpm state lives under /tmp: Ubuntu's usr.bin.swtpm AppArmor profile grants
# /tmp/** rwk unconditionally (the path mkosi relies on), while $RUNNER_TEMP is
# only covered by its owner @{HOME}/** rule.
TPMDIR="$(mktemp -d /tmp/yubios-swtpm.XXXXXX)"
swtpm socket --tpm2 \
  --tpmstate dir="$TPMDIR" \
  --ctrl type=unixio,path="$TPMDIR/swtpm.sock" \
  --log file="$TPMDIR/swtpm.log",level=5 \
  --pid file="$TPMDIR/swtpm.pid" \
  --daemon
for _ in $(seq 1 20); do [ -S "$TPMDIR/swtpm.sock" ] && break; sleep 0.5; done
[ -S "$TPMDIR/swtpm.sock" ] || die "swtpm control socket did not appear (see $TPMDIR/swtpm.log)"
SWTPM_PID="$(cat "$TPMDIR/swtpm.pid")"

# ---------------------------------------------------------------- in-guest probe
cat > "$WORK/cred/probe.sh" <<'PROBE'
#!/bin/sh
# yubios.selfservice-probe (CI-injected system credential; never part of the image)
G=8be4df61-93ca-11d2-aa0d-00e098032b8c
out() {
  for t in /dev/ttyS0 /dev/kmsg; do
    [ -w "$t" ] && printf '%s\n' "$1" > "$t" 2>/dev/null
  done
  printf '%s\n' "$1"
}
efivar() {
  f="/sys/firmware/efi/efivars/$1-$G"
  if [ -r "$f" ]; then od -An -t u1 -j4 -N1 "$f" | tr -d ' \n'; else printf missing; fi
}
unit_prop() { systemctl show -P "$2" "$1" 2>/dev/null; }
out "[yubiOS] SELF_SERVICE_X86_PROBE_START uptime=$(cut -d' ' -f1 /proc/uptime)"

# First-boot readiness: wait until the enrollment wizard is past its CHIPSEC
# ExecCondition gate (SubState start-pre = the 5 s settle sleep, start =
# enroll.sh on the console waiting for the owner's U2F/HSM), or until its fate
# is settled. Poll every second: with no key attached, wait_for_u2f_hsm gives
# up after about 30 s and the unit turns failed.
waited=0
enroll=not-ready
while :; do
  # Separate reads can mix inactive with a new activation's condition timestamp.
  snapshot="$(systemctl show -p ActiveState -p SubState -p ConditionTimestampMonotonic \
    -p ConditionResult -p Result yubiOS-enroll.service 2>/dev/null)" || snapshot=
  est='' esub='' stamp=0 econd='' eres=''
  while IFS='=' read -r key value; do
    case "$key" in
      ActiveState) est="$value" ;;
      SubState) esub="$value" ;;
      ConditionTimestampMonotonic) stamp="$value" ;;
      ConditionResult) econd="$value" ;;
      Result) eres="$value" ;;
    esac
  done <<STATE
$snapshot
STATE
  case "$est/$esub" in
    activating/start-pre|activating/start|active/?*) enroll=ready; break ;;
    failed/*) break ;;
    inactive/dead) [ "${stamp:-0}" -gt 0 ] && break ;;
  esac
  [ "$waited" -ge 600 ] && break
  sleep 1
  waited=$((waited + 1))
done
chipsec="$(sed -n 's/^RESULT=//p' /run/yubiOS/chipsec-firstboot.status 2>/dev/null | tail -n1)"
chipsec_unit="$(unit_prop yubiOS-chipsec-firstboot.service ActiveState)/$(unit_prop yubiOS-chipsec-firstboot.service Result)"

sm="$(efivar SetupMode)"
sb="$(efivar SecureBoot)"

dev_mode=absent
for m in /etc/yubiOS/.dev-image /usr/lib/yubiOS/.dev-image /etc/yubiOS/dev-mode; do
  [ -e "$m" ] && dev_mode="present:$m"
done

swu2f=absent
for m in /usr/bin/passless /usr/lib/modules-load.d/yubiOS-swu2f-uhid.conf /usr/lib/udev/rules.d/90-passless.rules; do
  [ -e "$m" ] && swu2f="present:$m"
done
swunits="$(systemctl list-units --all --no-legend --plain '*passless*' '*swu2f*' '*soft-fido*' '*softfido*' 2>/dev/null | awk '{print $1}' | tr '\n' ',')"
swfiles="$(systemctl list-unit-files --no-legend --plain '*passless*' '*swu2f*' '*soft-fido*' '*softfido*' 2>/dev/null | awk '{print $1}' | tr '\n' ',')"
[ -z "$swunits$swfiles" ] || swu2f="present:units=${swunits}${swfiles}"

autologin=absent
for m in /usr/lib/systemd/system/serial-getty@.service.d/10-yubiOS-test-autologin.conf \
         /usr/lib/systemd/system/getty@.service.d/10-yubiOS-test-autologin.conf \
         /usr/lib/systemd/system-generators/yubios-dev-serial-getty-generator; do
  [ -e "$m" ] && autologin="present:$m"
done

rootfs="$(findmnt -n -o FSTYPE / 2>/dev/null)"
sysroot_src="$(findmnt -n -o SOURCE /sysroot 2>/dev/null | head -n1)"
sysroot_src="${sysroot_src%%[[]*}"
label_dev="$(readlink -f /dev/disk/by-label/yubiOS-root 2>/dev/null)"
sysroot_dev="$(readlink -f "$sysroot_src" 2>/dev/null)"
composefs=missing
if grep -Eq '(^| )composefs(=|\.digest=)' /proc/cmdline \
   && { [ "$rootfs" = overlay ] || [ "$rootfs" = erofs ] || [ "$rootfs" = composefs ]; } \
   && [ -n "$label_dev" ] && [ "$sysroot_dev" = "$label_dev" ]; then
  composefs=mounted
fi

failed_list="$(systemctl --failed --no-legend --plain 2>/dev/null | awk '{print $1}' | tr '\n' ',')"
failed="$(printf '%s' "$failed_list" | tr ',' '\n' | grep -c . || true)"
channel="$(sed -n 's/^IMAGE_ID=//p; s/^VARIANT_ID=//p' /etc/os-release 2>/dev/null | tr '\n' ',')"

out "[yubiOS] SELF_SERVICE_X86_PROBE setup_mode=$sm secure_boot=$sb dev_mode=$dev_mode swu2f=$swu2f autologin=$autologin composefs=$composefs rootfs=$rootfs sysroot=$sysroot_src label_dev=$label_dev enroll=$enroll enroll_state=$est/$esub enroll_condition=$econd enroll_result=$eres enroll_wait=${waited}s chipsec=${chipsec:-none} chipsec_unit=$chipsec_unit failed=$failed failed_units=${failed_list:-none} system=$(systemctl is-system-running 2>/dev/null) os=$channel kernel=$(uname -r)"
out "[yubiOS] SELF_SERVICE_X86_CMDLINE $(cat /proc/cmdline)"

reasons=""
[ "$sm" = 1 ] || reasons="$reasons setup_mode=$sm"
[ "$sb" = 0 ] || reasons="$reasons secure_boot=$sb"
[ "$dev_mode" = absent ] || reasons="$reasons dev_mode"
[ "$swu2f" = absent ] || reasons="$reasons swu2f"
[ "$autologin" = absent ] || reasons="$reasons autologin"
[ "$composefs" = mounted ] || reasons="$reasons composefs"
[ "$enroll" = ready ] || reasons="$reasons enroll=$est"
[ "$failed" = 0 ] || reasons="$reasons failed_units=$failed_list"

if [ -n "$reasons" ] && [ -w /dev/ttyS0 ]; then
  {
    echo "[yubiOS] SELF_SERVICE_X86_DIAG_BEGIN"
    for u in $(printf '%s' "$failed_list" | tr ',' ' ') yubiOS-enroll.service yubiOS-chipsec-firstboot.service; do
      systemctl status --no-pager --full -n 25 "$u" 2>&1
    done
    echo "--- /run/yubiOS/chipsec-firstboot.status"
    cat /run/yubiOS/chipsec-firstboot.status 2>&1
    echo "[yubiOS] SELF_SERVICE_X86_DIAG_END"
  } > /dev/ttyS0 2>/dev/null
fi
for _ in 1 2 3; do
  if [ -z "$reasons" ]; then
    out "[yubiOS] SELF_SERVICE_X86_BOOT_OK SetupMode=1 SecureBoot=0 dev_mode=absent composefs=mounted"
  else
    out "[yubiOS] SELF_SERVICE_X86_BOOT_FAIL reasons=$(echo $reasons | tr ' ' ',')"
  fi
  sleep 1
done
systemctl --no-block poweroff
PROBE

cat > "$WORK/cred/probe.service" <<'UNIT'
[Unit]
Description=yubiOS CI self-service first-boot probe (OMN-213, OMN-209)
After=basic.target

[Service]
Type=oneshot
RemainAfterExit=yes
ImportCredential=yubios.selfservice-probe
ExecStart=/bin/sh -c 'exec /bin/sh "$${CREDENTIALS_DIRECTORY}/yubios.selfservice-probe"'
StandardOutput=journal+console
StandardError=journal+console
TimeoutStartSec=900
UNIT

printf '[Unit]\nWants=yubios-selfservice-probe.service\n' > "$WORK/cred/multi-user.dropin"

smbios_cred() { # name file -> SMBIOS type 11 value file
  printf 'io.systemd.credential.binary:%s=%s' "$1" "$(base64 -w0 "$2")" > "$WORK/cred/smbios-$3.txt"
}
smbios_cred yubios.selfservice-probe "$WORK/cred/probe.sh" probe
smbios_cred systemd.extra-unit.yubios-selfservice-probe.service "$WORK/cred/probe.service" unit
smbios_cred systemd.unit-dropin.multi-user.target "$WORK/cred/multi-user.dropin" dropin
printf 'io.systemd.stub.kernel-cmdline-extra=console=tty0 console=ttyS0,115200' > "$WORK/cred/smbios-cmdline.txt"
cp -f "$WORK/cred/probe.sh" "$WORK/cred/probe.service" "$WORK/cred/multi-user.dropin" "$EVID/"

# ---------------------------------------------------------------- boot
# Commas inside these words are QEMU -device/-drive option syntax (SC2054).
# shellcheck disable=SC2054
case "$DISK_BUS" in
  usb) DISK_ARGS=(-device qemu-xhci,id=xhci
                  -drive "file=$RAW,format=raw,if=none,id=stick,cache=unsafe"
                  -device usb-storage,bus=xhci.0,drive=stick,removable=on,bootindex=1) ;;
  virtio) DISK_ARGS=(-drive "file=$RAW,format=raw,if=none,id=stick,cache=unsafe"
                     -device virtio-blk-pci,drive=stick,bootindex=1) ;;
esac
SERIAL="$EVID/serial.log"
: > "$SERIAL"
# shellcheck disable=SC2054
QEMU_ARGS=(
  -machine "q35,smm=on,accel=$ACCEL"
  -global driver=cfi.pflash01,property=secure,value=on
  -cpu "$CPU" -smp "$SMP" -m 4096
  -drive "if=pflash,format=raw,unit=0,readonly=on,file=$WORK/OVMF_CODE.fd"
  -drive "if=pflash,format=raw,unit=1,file=$WORK/OVMF_VARS.fd"
  "${DISK_ARGS[@]}"
  -chardev "socket,id=chrtpm,path=$TPMDIR/swtpm.sock"
  -tpmdev emulator,id=tpm0,chardev=chrtpm
  -device tpm-tis,tpmdev=tpm0
  -device virtio-rng-pci
  -smbios "type=11,path=$WORK/cred/smbios-cmdline.txt"
  -smbios "type=11,path=$WORK/cred/smbios-probe.txt"
  -smbios "type=11,path=$WORK/cred/smbios-unit.txt"
  -smbios "type=11,path=$WORK/cred/smbios-dropin.txt"
  -chardev "file,id=ser0,path=$SERIAL"
  -serial chardev:ser0
  -nic none
  -display none
  -monitor none
  -no-reboot
)
printf '%q ' qemu-system-x86_64 "${QEMU_ARGS[@]}" > "$EVID/qemu-cmdline.txt"
log "Booting the shipped media in QEMU ($ACCEL, ${DISK_BUS}, limit ${BOOT_TIMEOUT}s)"
start=$(date +%s)
timeout "$BOOT_TIMEOUT" qemu-system-x86_64 "${QEMU_ARGS[@]}" > "$EVID/qemu-stderr.log" 2>&1 &
QEMU_PID=$!
strip_ansi() { sed -E 's/\x1b\[[0-9;?=]*[A-Za-z]//g; s/\x1b\][^\x07]*\x07//g; s/\r//g' "$SERIAL" > "$EVID/serial.txt"; }
while kill -0 "$QEMU_PID" 2>/dev/null; do
  strip_ansi
  if grep -Eq 'SELF_SERVICE_X86_BOOT_(OK|FAIL)' "$EVID/serial.txt"; then
    sleep 20   # let the guest power off cleanly
    kill "$QEMU_PID" 2>/dev/null || true
    break
  fi
  sleep 5
done
wait "$QEMU_PID" 2>/dev/null || true
QEMU_PID=""
strip_ansi
elapsed=$(( $(date +%s) - start ))
echo "=== serial (${elapsed}s, $(wc -l < "$EVID/serial.txt") lines) ==="
tail -n 200 "$EVID/serial.txt"
echo "=== end serial ==="

# ---------------------------------------------------------------- verdict
probe_line="$(grep -F '[yubiOS] SELF_SERVICE_X86_PROBE ' "$EVID/serial.txt" | tail -n1 || true)"
{
  echo "elapsed_s=$elapsed"
  echo "probe=${probe_line:-none}"
  grep -F 'SELF_SERVICE_X86_BOOT_' "$EVID/serial.txt" | tail -n1 || true
} > "$EVID/verdict.txt"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "### Self-service x86_64-uefi first boot (OMN-213, OMN-209)"
    echo '```'
    cat "$EVID/firmware.txt" "$EVID/verdict.txt"
    echo '```'
  } >> "$GITHUB_STEP_SUMMARY"
fi
if [ -z "$probe_line" ] && grep -Eq '[Vv]erification failed|Access Denied|Security Violation' "$EVID/serial.txt"; then
  die "firmware refused an image in Setup Mode (SecureBoot=0 must not verify): see serial.txt"
fi
[ -n "$probe_line" ] || die "in-guest probe never reported (systemd.extra-unit credential not honored, boot hung before basic.target, or the UKI never executed); see serial.txt and qemu-stderr.log"
if grep -Fq 'SELF_SERVICE_X86_BOOT_FAIL' "$EVID/serial.txt"; then
  die "probe verdict: $(grep -F 'SELF_SERVICE_X86_BOOT_FAIL' "$EVID/serial.txt" | tail -n1) | $probe_line"
fi
grep -Fq "$OK_MARKER" "$EVID/serial.txt" || die "no '$OK_MARKER' line on serial"
for kv in setup_mode=1 secure_boot=0 dev_mode=absent swu2f=absent autologin=absent composefs=mounted enroll=ready failed=0; do
  case " $probe_line " in *" $kv "*) ;; *) die "probe line lacks $kv: $probe_line" ;; esac
done
echo "$OK_MARKER"
log "PASS: shipped x86_64-uefi media boots in SetupMode=1/SecureBoot=0 to the first-boot enrollment wizard (production channel, composefs root)"
