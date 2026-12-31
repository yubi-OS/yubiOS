#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# PID 1 on a disposable QEMU disk. Never run against the host's /usr.
set -Eeuo pipefail
[[ $$ == 1 && $0 == /ci/init && -f /ci/probe.rpm ]] || exit 64
export PATH=/usr/bin:/usr/sbin LC_ALL=C HOME=/root
mount -t proc proc /proc
ln -s /proc/self/fd /dev/fd
mount -t sysfs sysfs /sys
mount -t tmpfs tmpfs /run
[[ $(findmnt -nro MAJ:MIN /) == "$(cat /sys/class/block/vda/dev)" ]]
trap 'echo "OMN211 FAIL line=$LINENO" >&2' ERR
trap 'sync; echo b > /proc/sysrq-trigger' EXIT
phase=$1
id=$(cat /proc/sys/kernel/random/boot_id)
echo "OMN211 boot=$phase id=$id kernel=$(uname -r)"
cd /ci
for module in loop erofs overlay; do modprobe "$module"; done
probe() { python3 -I -B -S /ci/probe.py "$@"; }

# Keep all runtime tools in the second lower. Only composefs supplies true.
# Reuse the same ext4 disk across boots, with fresh /run and mount state.
case "$phase" in
  1)
    mkdir -p base/bin objects upper work
    mv /usr/bin/true base/bin/true
    mkcomposefs --digest-store=/ci/objects --print-digest base meta > expected
    probe seal
    rpmkeys --import probe.asc
    rpmkeys --checksig probe.rpm
    rpm -i probe.rpm
    echo "$id" > first-boot
    ;;
  2)
    [[ $id != "$(cat first-boot)" ]]
    probe metadata
    probe tamper
    ;;
  *) exit 64 ;;
esac

ab=/run/yubiOS/ab
mkdir -p "$ab"/{usr-a,usr-b/lower,usr-base} /run/meta
mount --bind /ci "$ab/usr-a"
mount --bind /usr "$ab/usr-b/lower"
[[ ! -e "$ab/usr-b/lower/bin/true" && ! -e upper/bin/true ]]
mount -t erofs -o ro,loop /ci/meta /run/meta
mount -t overlay overlay -o ro,metacopy=on,redirect_dir=on,lowerdir=/run/meta::/ci/objects,verity=require "$ab/usr-base"
findmnt -nro OPTIONS "$ab/usr-base" | tr , '\n' | grep -Fx verity=require
mount -t overlay overlay -o "lowerdir=$ab/usr-b/lower:$ab/usr-base,upperdir=$ab/usr-a/upper,workdir=$ab/usr-a/work" /usr

# Use exactly the inventory and read-only policy run at boot by yubiOS.
sed -n '/^# ADR-035 begin/,/^# ADR-035 end/p' /usr/lib/yubiOS/ab-etc-merge.sh > /run/policy
grep -q '^# ADR-035 end' /run/policy
# shellcheck disable=SC1091
source /run/policy

manifest=/run/yubiOS/usr-upper.manifest
marker=share/yubios-reseal-probe/marker
digest() {
  local d
  d=$(cat /run/yubiOS/usr-upper.sha256)
  [[ $d =~ ^[0-9a-f]{64}$ && $d == "$(sha256sum "$manifest" | cut -d' ' -f1)" ]] || return 1
  echo "$d"
}
readonly_check() {
  findmnt -nro OPTIONS /usr | tr , '\n' | grep -Fx ro
  probe write
  [[ ! -e upper/bin/yubios-tamper ]]
}
check_package() {
  rpm -q yubios-reseal-probe
  cmp "/usr/$marker" "upper/$marker"
  cmp "/usr/$marker" original
  local sum
  sum=$(sha256sum original | cut -d' ' -f1)
  grep -Fx "$(printf '%s\tf\t%s\t644\t0\t0' "$marker" "$sum")" "$manifest"
}
readonly_check
if [[ $phase == 1 ]]; then
  cmp /usr/bin/true base/bin/true
  /usr/bin/true
  echo "OMN211 clean execution succeeded"
  [[ ! -s $manifest ]]
  digest > before
  cp "/usr/$marker" original
  yubiOS-usr-txn dnf -q -y --disablerepo='*' --setopt=localpkg_gpgcheck=1 reinstall /ci/probe.rpm
  readonly_check
  check_package
  digest > after
  [[ $(cat before) != "$(cat after)" ]]
  echo "OMN211 managed reinstall before=$(cat before) after=$(cat after)"
else
  check_package
  [[ $(digest) == "$(cat after)" && $(digest) != "$(cat before)" ]]
  echo "OMN211 persisted upper=$(digest)"
  probe execute
fi
echo "OMN211 PASS boot=$phase id=$id"
