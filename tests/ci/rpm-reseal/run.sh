#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Disposable, native-architecture experiment. Never mount a host ESP or sysroot.
set -euo pipefail
cd "$(dirname "$0")/../../.."
src=tests/ci/rpm-reseal
pin=$(awk -F'\x60' '/\(RPM reseal test\)/ {print $4}' PINNED.md)
[[ "$pin" =~ ^sha256:[a-f0-9]{64}$ ]]
ref="docker.io/0mniteck/yubios@$pin"
work=$(mktemp -d)
tag="localhost/yubios-reseal:$(cat /proc/sys/kernel/random/uuid)"
export GNUPGHOME="$work/gnupg"
ctr='' layered='' pack='' candidate=''
cleanup() {
  gpgconf --kill all || true
  if [[ -n "$candidate" ]]; then
    sudo podman image unmount "$candidate" >/dev/null 2>&1 || true
    sudo podman image rm --no-prune "$tag" >/dev/null || true
  fi
  if [[ -n "$pack" ]]; then sudo podman rm -f "$pack" >/dev/null || true; fi
  if [[ -n "$layered" ]]; then
    sudo podman image unmount "$layered" >/dev/null 2>&1 || true
    sudo podman image rm --no-prune "$tag-root" >/dev/null || true
  fi
  if [[ -n "$ctr" ]]; then
    sudo podman unmount "$ctr" >/dev/null 2>&1 || true
    sudo podman rm -f "$ctr" >/dev/null || true
  fi
  sudo rm -rf -- "$work"
}
trap cleanup EXIT
mkdir -m 700 "$GNUPGHOME" "$work/src" "$work/out" "$work/empty"

test_key() {
  gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
    "yubiOS disposable $1 test <$1@example.invalid>" rsa3072 sign 1d >&2
  gpg --batch --with-colons --list-secret-keys "$1@example.invalid" |
    awk -F: '$1 == "fpr" && !key {key=$10} END {if (!key) exit 1; print key}'
}

# The only package input is a data-only local fixture. Neither private GPG
# key nor the runner workspace is mounted into the image.
rpmbuild -bb --define "_topdir $work/rpmbuild" "$src/probe.spec"
rpm="$work/rpmbuild/RPMS/noarch/yubios-reseal-probe-1-1.noarch.rpm"
key=$(test_key rpm)
rpmsign --define "_openpgp_sign_id $key" --define "_gpg_name $key" --define "__gpg /usr/bin/gpg" --addsign "$rpm"
gpg --batch --armor --export "$key" > "$work/src/probe.asc"
cp "$rpm" "$work/src/probe.rpm"
cp "$src/seal.sh" usr/lib/yubiOS/uki/composefs-binding.py scripts/extract_uki_cmdline.py "$work/src/"

echo "INPUT=$ref ARCH=$(uname -m)"
image=$(sudo podman pull --quiet "$ref")
opts=(--pull=never --network=none --http-proxy=false --security-opt=no-new-privileges
      -v "$work/src:/run/src:ro")
# Main empties /sysroot/ostree during the build. Use rpm-ostree's container
# mode in a temporary repository. Hide both sets of remote RPM definitions.
ctr=$(sudo podman run -d "${opts[@]}" --tmpfs /sysroot/ostree:rw,size=512m \
  -v "$work/empty:/etc/yum.repos.d:ro" -v "$work/empty:/usr/share/dnf5/repos.d:ro" \
  "$image" /usr/bin/sleep infinity)
sudo podman exec "$ctr" bash -euc '
  test ! -e /run/ostree-booted
  test "$(findmnt -no FSTYPE -M /sysroot/ostree)" = tmpfs
  ostree --repo=/sysroot/ostree/repo init --mode=bare-split-xattrs
  rpmkeys --import /run/src/probe.asc
  rpmkeys --checksig --verbose /run/src/probe.rpm
  shopt -s nullglob
  old=(/boot/EFI/Linux/*.efi)
  test "${#old[@]}" = 1
  rm -- "${old[0]}"
'
# Keep the RPM key import and removal of the inherited UKI on the control
# side of the comparison. The verifier runs in a separate unchanged image.
root=$(sudo podman mount "$ctr")
inspect_tree() {
  sudo podman run --rm "${opts[@]}" -v "$1:/target:ro" -v "$work/out:/run/out:rw" \
    "$image" /bin/bash /run/src/seal.sh "$2"
}
inspect_tree "$root" before
sudo podman exec "$ctr" bash -euc '
  rpm-ostree install --disablerepo="*" -y /run/src/probe.rpm
  rpm -q yubios-reseal-probe
  test "$(cat /usr/share/yubios-reseal-probe/marker)" = yubios-reseal-probe-1
'
# Freeze the layer before sealing. Even querying the writable RPM database
# can update rpmdb.sqlite-shm and change the composefs measurement.
kver=$(sudo podman exec "$ctr" bash -euc 'set -- /usr/lib/modules/*/vmlinuz; basename "$(dirname "$1")"')
sudo podman stop --time 2 "$ctr" >/dev/null
layered=$(sudo podman commit --format oci --change 'CMD ["/sbin/init"]' "$ctr" "$tag-root")
inspect_tree "$(sudo podman image mount "$layered")" seal

# Never start this container. The only addition is the signed UKI. Reopen
# the final candidate and measure the root again after the OCI round trip.
pack=$(sudo podman create --pull=never --network=none --http-proxy=false "$layered")
sudo podman cp "$work/out/new.efi" "$pack:/boot/EFI/Linux/$kver.efi"
candidate=$(sudo podman commit --format oci "$pack" "$tag")
inspect_tree "$(sudo podman image mount "$candidate")" verify

# Exercise an independent local manifest signature without registry writes,
# CI release credentials or an OIDC token.
sudo skopeo inspect --raw "containers-storage:$tag" | tee "$work/manifest" >/dev/null
key=$(test_key manifest)
skopeo standalone-sign "$work/manifest" "$tag" "$key" --output "$work/signature"
skopeo standalone-verify "$work/manifest" "$tag" "$key" "$work/signature"
echo "PASS: local OCI manifest sha256:$(sha256sum < "$work/manifest" | cut -d' ' -f1) signed and verified"
