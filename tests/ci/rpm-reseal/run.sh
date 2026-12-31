#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Exercise the CLI's build helpers on a native hosted runner. No host ESP,
# sysroot, release credentials, registry writes or hardware key are required.
set -euo pipefail
cd "$(dirname "$0")/../../.."
src=tests/ci/rpm-reseal
layer=usr/lib/yubiOS/uki/rpm-layer.sh
binding=usr/lib/yubiOS/uki/composefs-binding.py
pin=$(awk -F'\x60' '/\(RPM reseal test\)/ {print $4}' PINNED.md)
[[ "$pin" =~ ^sha256:[a-f0-9]{64}$ ]]
ref="docker.io/0mniteck/yubios@$pin"
tag="localhost/yubios-reseal:$(cat /proc/sys/kernel/random/uuid)"
work=$(mktemp -d)
export GNUPGHOME="$work/gnupg"
private='' ctr=''
fail() { echo "reseal: $*" >&2; exit 1; }
cleanup() {
  gpgconf --kill all || true
  if [[ -n $ctr ]]; then sudo podman rm -f "$ctr" >/dev/null || true; fi
  sudo podman image rm --ignore --no-prune "$tag" "$tag-root" "$tag-base" >/dev/null || true
  if [[ -n $private ]]; then sudo rm -rf -- "$private"; fi
  rm -rf -- "$work"
}
trap cleanup EXIT
mkdir -m 700 "$GNUPGHOME" "$work/src"
private=$(sudo mktemp -d "$(realpath -e /var/tmp)/yubios-reseal.XXXXXXXX")
sudo mkdir -m 700 "$private/negative" "$private/build"
out=$private/build/out

test_key() {
  gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
    "yubiOS disposable $1 test <$1@example.invalid>" rsa3072 sign 1d >&2
  gpg --batch --with-colons --list-secret-keys "$1@example.invalid" |
    awk -F: '$1 == "fpr" && !key {key=$10} END {if (!key) exit 1; print key}'
}

# Only the throwaway base gets the public key for the data-only fixture.
# The production helper has no key import option.
rpmbuild -bb --define "_topdir $work/rpmbuild" "$src/probe.spec"
rpm="$work/rpmbuild/RPMS/noarch/yubios-reseal-probe-1-1.noarch.rpm"
cp "$rpm" "$work/unsigned.rpm"
key=$(test_key rpm)
rpmsign --define "_openpgp_sign_id $key" --define "_gpg_name $key" --define "__gpg /usr/bin/gpg" --addsign "$rpm"
gpg --batch --armor --export "$key" > "$work/src/probe.asc"

echo "INPUT=$ref ARCH=$(uname -m)"
image=$(sudo podman pull --quiet "$ref")
opts=(--pull=never --network=none --http-proxy=false --security-opt=no-new-privileges)
ctr=$(sudo podman create "${opts[@]}" -v "$work/src:/run/src:ro" "$image" rpmkeys --import /run/src/probe.asc)
sudo podman start --attach "$ctr"
[[ $(sudo podman inspect --format '{{.State.ExitCode}}' "$ctr") == 0 ]] || fail "fixture key import failed"
base=$(sudo podman commit --format oci --change 'CMD ["/sbin/init"]' "$ctr" "$tag-base")
base=${base#sha256:}
[[ $base =~ ^[a-f0-9]{64}$ ]] || fail "invalid fixture base ID"

if sudo "$layer" "$base" "$tag" "$private/negative" prepare "$work/unsigned.rpm" 2>&1 | tee "$work/negative.log"; then
  fail "accepted the unsigned RPM"
fi
grep -Fq 'reseal: RPM_SIGNATURE_REQUIRED ' "$work/negative.log" || fail "unexpected unsigned RPM failure"
echo "PASS: rejected the unsigned RPM before installing it"

sudo "$layer" "$base" "$tag" "$private/build" prepare "$rpm"
[[ $(sudo cat "$out/packages") == yubios-reseal-probe-1-1.noarch ]] || fail "wrong package inventory"
before=$(sudo cat "$out/before")
v1=$(sudo cat "$out/v1")
v2=$(sudo cat "$out/v2")
kver=$(sudo cat "$out/kver")
[[ $before =~ ^[0-9a-f]{128}$ && $before != "$v1" ]] || fail "invalid control digest"
sudo python3 -I "$binding" pair "$v1" "$v2" "$out/unsigned.efi"

# The disposable signing key stays outside all container mounts.
sudo openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 1 -subj '/CN=yubiOS disposable reseal test/' \
  -keyout "$private/test.key" -out "$out/db.crt" 2>"$work/req.log" || { cat "$work/req.log" >&2; exit 1; }
sign() {
  sudo sbsign --key "$private/test.key" --cert "$out/db.crt" --output "$2" "$1"
  sudo sbverify --cert "$out/db.crt" "$2"
}
reject_pair() {
  local diagnostic
  if diagnostic=$(sudo python3 -I "$binding" "$1" "$2" 2>&1); then
    fail "accepted a mismatched UKI"
  fi
  [[ $diagnostic == *".cmdline does not bind $1"* ]] || fail "$diagnostic"
}
sign "$out/unsigned.efi" "$out/new.efi"
sudo python3 -I "$binding" pair "$v1" "$v2" "$out/new.efi"
reject_pair "$before" "$out/new.efi"

# The untouched published UKI is still in the key-import container. Even
# after adding a valid signature from this key, its root must be rejected.
sudo podman cp "$ctr:/boot/EFI/Linux/$kver.efi" "$private/old.efi"
sudo podman cp "$ctr:/usr/lib/yubiOS/secureboot/db.crt" "$private/published.crt"
sudo sbverify --cert "$private/published.crt" "$private/old.efi"
sign "$private/old.efi" "$private/stale.efi"
reject_pair "$v1" "$private/stale.efi"
echo "PASS: fresh UKI signed and both mismatched root/UKI pairs rejected"

sudo "$layer" "$base" "$tag" "$private/build" finish
candidate=$(sudo cat "$out/candidate")
sudo grep -Fq '/usr/share/yubios-reseal-probe/marker ' "$out/root.dump" || fail "probe absent from composefs"
sudo podman rm "$ctr" >/dev/null
ctr=$(sudo podman create "${opts[@]}" "$candidate")
sudo podman cp "$ctr:/usr/share/yubios-reseal-probe/marker" "$private/marker"
[[ $(sudo cat "$private/marker") == yubios-reseal-probe-1 ]] || fail "probe payload missing"
echo "PASS: local OCI image contains the probe and the matching signed UKI"

# Sign the exact local manifest bytes with the same test key, then exercise
# Skopeo's independent OpenPGP path with a second disposable GPG identity.
sudo skopeo inspect --raw "containers-storage:$tag" | tee "$work/manifest" >/dev/null
[[ $(jq -er '.config.digest' "$work/manifest") == "sha256:${candidate#sha256:}" ]] || fail "candidate image changed"
sudo openssl dgst -sha256 -sign "$private/test.key" -out "$private/manifest.sig" "$work/manifest"
sudo openssl x509 -in "$out/db.crt" -noout -pubkey -out "$private/db.pub"
verify_manifest() {
  sudo openssl dgst -sha256 -verify "$private/db.pub" -signature "$private/manifest.sig" "$1"
}
verify_manifest "$work/manifest"
cp "$work/manifest" "$work/changed"
printf '\n' >> "$work/changed"
if verify_manifest "$work/changed" >/dev/null 2>&1; then fail "accepted changed manifest bytes"; fi
echo "PASS: detached test signature verified and changed manifest rejected"
key=$(test_key manifest)
skopeo standalone-sign "$work/manifest" "$tag" "$key" --output "$work/signature"
skopeo standalone-verify "$work/manifest" "$tag" "$key" "$work/signature"
echo "PASS: local OCI manifest sha256:$(sha256sum < "$work/manifest" | cut -d' ' -f1) signed and verified"
