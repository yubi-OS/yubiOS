#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Two cold boots of a private ext4 file. No host block devices or KVM required.
set -euo pipefail
cd "$(dirname "$0")/../../.."
src=tests/ci/runtime-integrity
pin=$(awk -F'\x60' '/\(RPM reseal test\)/ {print $4}' PINNED.md)
[[ $pin =~ ^sha256:[a-f0-9]{64}$ ]]
ref="docker.io/0mniteck/yubios@$pin"
work=$(mktemp -d)
export GNUPGHOME="$work/gnupg"
ctr=''
cleanup() {
  gpgconf --kill all || true
  if [[ -n $ctr ]]; then sudo podman rm -f "$ctr" >/dev/null || true; fi
  rm -rf -- "$work"
}
trap cleanup EXIT

# Reuse the data-only reseal fixture. Only the public key goes into the VM.
mkdir -m 700 "$GNUPGHOME"
rpmbuild -bb --define "_topdir $work/rpmbuild" tests/ci/rpm-reseal/probe.spec
rpm="$work/rpmbuild/RPMS/noarch/yubios-reseal-probe-1-1.noarch.rpm"
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
  'yubiOS disposable integrity test <integrity@example.invalid>' rsa3072 sign 1d
key=$(gpg --batch --with-colons --list-secret-keys integrity@example.invalid |
  awk -F: '$1 == "fpr" && !key {key=$10} END {if (!key) exit 1; print key}')
rpmsign --define "_openpgp_sign_id $key" --define "_gpg_name $key" --define "__gpg /usr/bin/gpg" --addsign "$rpm"
gpg --batch --armor --export "$key" > "$work/probe.asc"

arch=$(uname -m)
echo "OMN211 input=$ref arch=$arch"
image=$(sudo podman pull --quiet "$ref")
ctr=$(sudo podman create --pull=never --network=none "$image" /bin/true)
root=$(sudo podman mount "$ctr")
[[ $root == /* && $root != / ]]
sudo mkdir "$root/ci"
sudo install -m 755 "$src/guest.sh" "$root/ci/init"
sudo install -m 644 "$src/probe.py" "$work/probe.asc" "$root/ci/"
sudo install -m 644 "$rpm" "$root/ci/probe.rpm"
sudo install -m 755 usr/lib/yubiOS/{ab-etc-merge,usr-txn}.sh "$root/usr/lib/yubiOS/"
# The runner owns the output so it can unwrap the arm64 kernel below.
# shellcheck disable=SC2016,SC2024
sudo bash -ec 'set -- "$1"/usr/lib/modules/*/vmlinuz; [[ $# == 1 ]]; cat "$1"' -- "$root" > "$work/kernel"
truncate -s 8G "$work/disk"
sudo mkfs.ext4 -q -F -O verity -d "$root" "$work/disk"
sudo podman unmount "$ctr"

case "$arch" in
  x86_64) machine=pc; console=ttyS0 ;;
  aarch64)
    machine=virt
    console=ttyAMA0
    # Older QEMU cannot direct-boot Fedora's zstd EFI zboot wrapper.
    python3 - "$work/kernel" <<'PY'
from pathlib import Path
import struct
import subprocess
import sys
kernel = Path(sys.argv[1])
data = kernel.read_bytes()
if data[4:8] == b"zimg" and data[24:28] == b"zstd":
    offset, size = struct.unpack_from("<II", data, 8)
    data = subprocess.check_output(["zstd", "-dc"], input=data[offset:offset + size])
    kernel.write_bytes(data)
if data[56:60] != b"ARM\x64":
    raise SystemExit("Expected an arm64 Linux Image")
PY
    ;;
  *) echo "Unsupported guest architecture $arch" >&2; exit 1 ;;
esac

# A panic with -no-reboot can also exit zero. Require explicit completion in
# each boot and compare measurements across the two independent serial logs.
for phase in 1 2; do
  timeout 12m "qemu-system-$arch" -nodefaults -machine "$machine" -accel tcg -cpu max \
    -m 1536 -smp 2 -no-reboot -net none -display none -monitor none -serial stdio \
    -drive "file=$work/disk,format=raw,if=none,id=os" -device virtio-blk-pci,drive=os \
    -kernel "$work/kernel" \
    -append "console=$console panic=-1 quiet selinux=0 audit=1 root=/dev/vda rootfstype=ext4 rootwait=45 rw init=/ci/init -- $phase" |
    stdbuf -oL tr -d '\r' | tee "$work/boot$phase"
  grep -Eq "^OMN211 PASS boot=$phase id=[0-9a-f-]{36}$" "$work/boot$phase"
  grep -Eq '^OMN211 metadata=[0-9a-f]{64}$' "$work/boot$phase"
  grep -Fxq 'OMN211 errno=EROFS' "$work/boot$phase"
done
grep -Fxq 'OMN211 clean execution succeeded' "$work/boot1"
grep -Eq '^OMN211 managed reinstall before=[0-9a-f]{64} after=[0-9a-f]{64}$' "$work/boot1"
grep -Eq '^OMN211 persisted upper=[0-9a-f]{64}$' "$work/boot2"
grep -Fxq 'OMN211 errno=EIO' "$work/boot2"
[[ $(grep '^OMN211 metadata=' "$work/boot1") == "$(grep '^OMN211 metadata=' "$work/boot2")" ]]
echo "OMN211 PASS arch=$arch"
