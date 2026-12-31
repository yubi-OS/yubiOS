#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Always run the original image's tools, with the tree under test mounted read-only.
set -euo pipefail
umask 077
src=/run/src
out=/run/out
marker=/usr/share/yubios-reseal-probe/marker
binding="$src/composefs-binding.py"
fail() { echo "reseal: $*" >&2; exit 1; }
[[ ,$(findmnt -no VFS-OPTIONS -M /target), == *,ro,* ]] || fail "need read-only /target"

measure() {
  local digest
  digest=$(bootc container compute-composefs-digest "$@" /target)
  [[ "$digest" =~ ^[0-9a-f]{128}$ ]] || fail "unexpected bootc digest: $digest"
  printf '%s\n' "$digest"
}

check_pair() {
  local uki=$1 cmd
  sbverify --cert "$out/test.crt" "$uki"
  "$binding" "$v1" "$uki"
  cmd=$(python3 "$src/extract_uki_cmdline.py" "$uki")
  [[ " $cmd " == *" composefs.digest=v1-sha512-12:$v1 "* ]] || fail "missing primary digest"
  [[ " $cmd " == *" composefs=$v2 "* ]] || fail "wrong compatibility digest"
}

reject_pair() {
  local diagnostic
  if diagnostic=$("$binding" "$1" "$2" 2>&1); then
    fail "accepted a mismatched UKI"
  fi
  [[ "$diagnostic" == *".cmdline does not bind $1"* ]] || fail "$diagnostic"
}

case "${1:-}" in
  before)
    [[ ! -e /target$marker ]] || fail "probe already present"
    measure --erofs-version v1 > "$out/before"
    echo "CONTROL_ROOT=$(cat "$out/before")"
    exit 0 ;;
  seal|verify) ;;
  *) fail "expected before, seal or verify" ;;
esac

[[ "$(cat "/target$marker")" == yubios-reseal-probe-1 ]] || fail "probe payload missing"
before=$(cat "$out/before")
v1=$(measure --erofs-version v1 --write-dumpfile-to "$out/root.dump")
grep -Fq "$marker " "$out/root.dump" || fail "probe absent from the composefs tree"
[[ "$v1" != "$before" ]] || fail "RPM installation did not change the root digest"
v2=$(measure --erofs-version v2)
[[ "$v1" != "$v2" ]] || fail "unexpected identical V1 and V2 measurements"
echo "LAYERED_ROOT_V1=$v1"
echo "LAYERED_ROOT_V2=$v2"

shopt -s nullglob
ukis=(/target/boot/EFI/Linux/*.efi)
if [[ "$1" == verify ]]; then
  [[ "${#ukis[@]}" == 1 ]] || fail "expected exactly one candidate UKI"
  cmp "$out/new.efi" "${ukis[0]}"
  check_pair "${ukis[0]}"
  echo "PASS: local OCI image contains the probe and the matching signed UKI"
  exit 0
fi

[[ "${#ukis[@]}" == 0 ]] || fail "inherited UKI still in the build tree"
kernels=(/target/usr/lib/modules/*/vmlinuz)
[[ "${#kernels[@]}" == 1 ]] || fail "expected one kernel"
modules=${kernels[0]%/*}
[[ -s "$modules/initramfs.img" ]] || fail "missing initramfs"

# Keep the key outside both the tree and the result directory.
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
args=(--splash /target/usr/share/yubiOS/splash/yubios-owner-orbit.bmp --output "$work/new.efi")
case "$(uname -m)" in
  x86_64) ;;
  aarch64)
    for board in rk3399-rockpro64 rk3588-rock-5b; do
      args+=("--devicetree-auto=$modules/dtb/rockchip/$board.dtb")
    done ;;
  *) fail "unsupported architecture" ;;
esac
bootc container ukify --rootfs /target -- "${args[@]}"
"$binding" "$v1" "$work/new.efi"
openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 1 -subj '/CN=yubiOS disposable reseal test/' \
  -keyout "$work/test.key" -out "$out/test.crt" 2>"$work/req.log" || { cat "$work/req.log" >&2; exit 1; }
sign() { sbsign --key "$work/test.key" --cert "$out/test.crt" --output "$2" "$1"; }
sign "$work/new.efi" "$out/new.efi"
check_pair "$out/new.efi"
reject_pair "$before" "$out/new.efi"

# A valid signature by the same test key must not make the old UKI acceptable.
old=(/boot/EFI/Linux/*.efi)
[[ "${#old[@]}" == 1 ]] || fail "expected one published UKI"
sbverify --cert /usr/lib/yubiOS/secureboot/db.crt "${old[0]}"
sign "${old[0]}" "$work/stale.efi"
sbverify --cert "$out/test.crt" "$work/stale.efi"
reject_pair "$v1" "$work/stale.efi"
echo "PASS: fresh UKI signed and both mismatched root/UKI pairs rejected"
