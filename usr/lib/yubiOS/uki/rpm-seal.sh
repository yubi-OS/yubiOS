#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Internal, runs inside the base image. Only the install invocation is committed.
set -euo pipefail
umask 077
export LC_ALL=C
src=/run/src out=/run/out marker=/usr/lib/yubiOS/layered-rpms
fail() { echo "reseal: $*" >&2; exit 1; }
shopt -s nullglob
rpms=("$src"/*.rpm)
(( ${#rpms[@]} )) || fail "no RPM inputs"
[[ ! -e /run/ostree-booted && -e /run/.containerenv ]] || fail "need a build container"

if [[ ${1:-} == install ]]; then
  [[ $(findmnt -no FSTYPE -M /sysroot/ostree) == tmpfs ]] || fail "missing temporary OSTree repo"
  [[ ! -e $marker && ! -L $marker && $(realpath -e /usr/lib/yubiOS) == /usr/lib/yubiOS ]] || fail "already layered or unsafe marker"
  install -m 0644 "$src/packages" "$marker"
  old=(/boot/EFI/Linux/*.efi)
  [[ ${#old[@]} == 1 ]] || fail "need a single original UKI"
  rm -- "${old[0]}"
  ostree --repo=/sysroot/ostree/repo init --mode=bare-split-xattrs
  rpm-ostree install --disablerepo='*' -y "${rpms[@]}"
  # As in Containerfile, checkpoint the RPM database before freezing. A later
  # query on a writable tree can change sqlite-shm and invalidate the seal.
  python3 -I -B - <<'PY'
import sqlite3
db = sqlite3.connect("file:/usr/share/rpm/rpmdb.sqlite?mode=rw", uri=True)
if db.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
    raise SystemExit("cannot checkpoint RPM database")
db.close()
PY
  exit 0
fi

[[ ,$(findmnt -no VFS-OPTIONS -M /target), == *,ro,* ]] || fail "need read-only /target"
measure() {
  local digest
  digest=$(bootc container compute-composefs-digest "$@" /target)
  [[ $digest =~ ^[0-9a-f]{128}$ ]] || fail "invalid composefs digest"
  printf '%s\n' "$digest"
}

# Compare the actual composefs records, including file hashes, for the boot
# inputs. Adding the marker only changes its parent directory's mtime.
protected() {
  awk '
    $1 == "/usr/lib/yubiOS/layered-rpms" {next}
    $1 == "/usr/lib/yubiOS" {$8 = 0}
    $1 ~ "^/usr/lib/(modules|kernel|bootc|os-release|systemd/boot|yubiOS)(/|$)" ||
    $1 ~ "^/etc/(bootc|kernel|ima|keys/ima|os-release)(/|$)" ||
    $1 ~ "^/usr/(share/yubiOS/|bin/yubiOS-)" {print}
  ' "$out/root.dump"
}

fmt='%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}\n'
case "${1:-}" in
  before)
    [[ ! -e $marker && ! -L $marker ]] || fail "base already layered"
    # Check the complete set against existing keys before any scriptlet can
    # run. A successful digest-only checksig is insufficient.
    for rpmfile in "${rpms[@]}"; do
      # rpm also accepts text manifests containing additional file names.
      [[ $(od -An -tx1 -N4 "$rpmfile" | tr -d '[:space:]') == edabeedb ]] || fail "not an RPM payload"
      report=$(rpmkeys --define '_pkgverify_level all' --checksig --verbose "$rpmfile") ||
        fail "RPM_SIGNATURE_REQUIRED $rpmfile"
      printf '%s\n' "$report"
      grep -Eq 'OpenPGP .*signature, key fingerprint: [0-9a-fA-F]+: OK$' <<< "$report" ||
        fail "RPM_SIGNATURE_REQUIRED $rpmfile"
      pkg=$(rpm -qp --qf "$fmt" "$rpmfile")
      [[ $pkg =~ ^[A-Za-z0-9._+~^-]+$ && ( $pkg == *.noarch || $pkg == *."$(uname -m)" ) ]] ||
        fail "expected a native or noarch package"
      echo "$pkg" >> "$out/packages"
    done
    rpm -qa --qf "$fmt" > "$out/base-packages"
    sort "$out/base-packages" "$out/packages" > "$out/expected"
    measure --erofs-version v1 --write-dumpfile-to "$out/root.dump" > "$out/before"
    protected > "$out/protected"
    grep -Eq '^/usr/lib/modules/[^/]+/vmlinuz ' "$out/protected" || fail "missing kernel records"
    echo "CONTROL_ROOT=$(cat "$out/before")"
    exit 0 ;;
  seal|verify) ;;
  *) fail "expected before, install, seal or verify" ;;
esac

[[ $(realpath -e "/target$marker") == "/target$marker" && -f /target$marker ]] || fail "invalid package marker"
cmp "$out/packages" "/target$marker"
# Query the read-only database with the base image's rpm, never the candidate's tools.
db=/target/usr/share/rpm
[[ -f $db/rpmdb.sqlite && $(realpath -e "$db/rpmdb.sqlite") == "$db/rpmdb.sqlite" &&
   ! -s $db/rpmdb.sqlite-wal ]] || fail "unexpected or uncheckpointed RPM database"
rpm --dbpath "$db" -qa --qf "$fmt" | sort > /tmp/layer-packages
cmp "$out/expected" /tmp/layer-packages || fail "expected only additive RPM changes"

v1=$(measure --erofs-version v1 --write-dumpfile-to "$out/root.dump")
[[ $v1 != "$(<"$out/before")" ]] || fail "RPM installation did not change the root"
grep -q "^$marker " "$out/root.dump" || fail "package marker absent from composefs"
protected | cmp "$out/protected" - || fail "protected boot inputs changed"
v2=$(measure --erofs-version v2)
[[ $v1 != "$v2" ]] || fail "unexpected identical V1 and V2 measurements"
echo "LAYERED_ROOT_V1=$v1"
echo "LAYERED_ROOT_V2=$v2"

kernels=(/target/usr/lib/modules/*/vmlinuz)
[[ ${#kernels[@]} == 1 ]] || fail "need one kernel"
modules=${kernels[0]%/*}
kver=${modules##*/}
[[ -s "$modules/initramfs.img" && $kver =~ ^[a-zA-Z0-9._+-]+$ ]] || fail "invalid kernel or initramfs"
# bootc excludes /boot from composefs. Check the bootloader, keys and driver
# independently, allowing just the expected UKI to differ.
[[ $(realpath -e /target/boot/EFI/Linux) == /target/boot/EFI/Linux ]] || fail "unsafe UKI directory"
extra=$(find /target/boot -name "$kver.efi" ! -path "/target/boot/EFI/Linux/$kver.efi" -print -quit)
[[ -z $extra && -f /boot/EFI/Linux/$kver.efi ]] || fail "unexpected UKI path"
diff -qr --no-dereference --exclude="$kver.efi" /boot /target/boot || fail "changed boot payload"
ukis=(/target/boot/EFI/Linux/*.efi)
binding() { python3 -I "$src/composefs-binding.py" pair "$v1" "$v2" "$1"; }
if [[ $1 == verify ]]; then
  [[ $v1 == "$(<"$out/v1")" && $v2 == "$(<"$out/v2")" ]] || fail "digest changed after packing"
  [[ ${#ukis[@]} == 1 && ${ukis[0]} == "/target/boot/EFI/Linux/$kver.efi" && ! -L ${ukis[0]} ]] || fail "unexpected UKI"
  cmp "$out/new.efi" "${ukis[0]}"
  sbverify --cert "$out/db.crt" "${ukis[0]}"
  binding "${ukis[0]}"
  echo "PASS: verified signed UKI and both composefs digests after packaging"
  exit 0
fi

[[ ${#ukis[@]} == 0 ]] || fail "inherited UKI still present"
args=(--splash /target/usr/share/yubiOS/splash/yubios-owner-orbit.bmp --output "$out/unsigned.efi")
case "$(uname -m)" in
  x86_64) ;;
  aarch64)
    for board in rk3399-rockpro64 rk3588-rock-5b; do
      args+=("--devicetree-auto=$modules/dtb/rockchip/$board.dtb")
    done ;;
  *) fail "unsupported architecture" ;;
esac
bootc container ukify --rootfs /target -- "${args[@]}"
binding "$out/unsigned.efi"
echo "$kver" > "$out/kver"
echo "$v1" > "$out/v1"
echo "$v2" > "$out/v2"
