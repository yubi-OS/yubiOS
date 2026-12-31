#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Called by yubiOS-upgrade after authenticating the fixed base image ID.
# The owner signs out/unsigned.efi between prepare and finish. No signer,
# private key, live ESP or host sysroot is passed to a container.
set -euo pipefail
umask 077
fail() { echo "rpm-layer: $*" >&2; exit 1; }
[[ $EUID == 0 && $# -ge 4 ]] || fail "need root and BASE_ID TAG WORK prepare RPM... | finish"
image=${1#sha256:}
tag=$2 work=$3 step=$4
shift 4
[[ $image =~ ^[a-f0-9]{64}$ && $tag =~ ^localhost/yubios-reseal:[a-f0-9-]+$ ]] || fail "invalid image ID or candidate tag"
[[ $work =~ ^/[a-zA-Z0-9/._-]+$ && $(realpath -e "$work") == "$work" &&
   $(stat -c '%u:%a' "$work") == 0:700 && -d $work ]] || fail "need a private root-owned workspace"
src=$work/src out=$work/out
here=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")
ctr='' mounted=''
cleanup() {
  if [[ -n $mounted ]]; then podman image unmount "$mounted" >/dev/null || true; fi
  if [[ -n $ctr ]]; then podman rm -f "$ctr" >/dev/null || true; fi
}
trap cleanup EXIT
opts=(--pull=never --network=none --http-proxy=false --security-opt=no-new-privileges)
inspect_tree() {
  local root
  root=$(podman image mount "$1")
  mounted=$1
  # The verifier is the trusted base. Never start the layer being measured.
  podman run --rm "${opts[@]}" -v "$src:/run/src:ro,Z" -v "$out:/run/out:rw,Z" \
    -v "$root:/target:ro" "$image" /bin/bash /run/src/rpm-seal.sh "$2"
  podman image unmount "$mounted" >/dev/null
  mounted=''
}

case "$step" in
  prepare)
    (( $# )) || fail "supply at least one signed local RPM"
    mkdir "$src" "$out" "$work/empty"
    cp "$here"/{rpm-seal.sh,composefs-binding.py} "$src/"
    i=0
    for path in "$@"; do
      [[ -f $path && ! -L $path ]] || fail "expected a regular RPM file"
      dest="$src/$((++i)).rpm"
      cp -P -- "$path" "$dest"
      [[ -f $dest && ! -L $dest ]] || fail "unsafe RPM input"
    done
    inspect_tree "$image" before
    cp "$out/packages" "$src/packages"
    # The installation gets only read-only inputs. Hide both repo directories,
    # including dnf5's vendor defaults. Keep the OSTree scratch repo ephemeral.
    ctr=$(podman create "${opts[@]}" --tmpfs /sysroot/ostree:rw,size=512m \
      -v "$work/empty:/etc/yum.repos.d:ro,Z" -v "$work/empty:/usr/share/dnf5/repos.d:ro,Z" \
      -v "$src:/run/src:ro,Z" "$image" /bin/bash /run/src/rpm-seal.sh install)
    podman start --attach "$ctr"
    [[ $(podman inspect --format '{{.State.ExitCode}}' "$ctr") == 0 ]] || fail "RPM install failed"
    layered=$(podman commit --format oci --change 'CMD ["/sbin/init"]' "$ctr" "$tag-root")
    inspect_tree "$layered" seal
    printf '%s\n' "$layered" > "$out/layered"
    ;;
  finish)
    [[ $# == 0 && -s $out/new.efi && -s $out/db.crt ]] || fail "need signed UKI and owner certificate"
    layered=$(<"$out/layered")
    kver=$(<"$out/kver")
    [[ ${layered#sha256:} =~ ^[a-f0-9]{64}$ && $kver =~ ^[a-zA-Z0-9._+-]+$ ]] || fail "invalid layer or kernel"
    ctr=$(podman create "${opts[@]}" "$layered")
    podman cp "$out/new.efi" "$ctr:/boot/EFI/Linux/$kver.efi"
    candidate=$(podman commit --format oci "$ctr" "$tag")
    inspect_tree "$candidate" verify
    printf '%s\n' "$candidate" > "$out/candidate"
    ;;
  *) fail "expected prepare or finish" ;;
esac
