#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Sourced by yubiOS-upgrade. Use its ESP, strict binding, SVN and driver checks.
# shellcheck shell=bash
LAYER_DIR="$YUBIOS_STATE_DIR/layers"
LAYER_BUILDER="${YUBIOS_LAYER_BUILDER:-$UPGRADE_DIR/uki/rpm-layer.sh}"
BOOT_ID_FILE="${YUBIOS_BOOT_ID_FILE:-/proc/sys/kernel/random/boot_id}"
LAYER_MARKER="${YUBIOS_LAYER_MARKER:-/usr/lib/yubiOS/layered-rpms}"

layer_lockdown() {
  [[ -e "$SB_MARK" ]] || yubiOS_die "Owner Secure Boot enrollment required"
  YUBIOS_ESP="$ESP" "$UPGRADE_DIR/verify-sb-lockdown.sh" --context boot --no-replay --no-heal
}

layer_cert() {
  local cert="$KEYDIR/$1.crt"
  [[ $1 == db || $1 == db-backup ]] || yubiOS_die "Expected an owner db signer"
  yubiOS_cert_in_efivar "$cert" "${YUBIOS_EFIVARS:-/sys/firmware/efi/efivars}/db-d719b2cb-3d3a-4596-a3bc-dad00e67656f" ||
    yubiOS_die "Signing certificate not found in firmware db"
}

# Only accept a sealed, non-staged registry deployment. Always pull by its
# platform manifest digest, even if the upstream tag has advanced.
layer_base() {
  bootc status --json | jq -er '
    .status | select(.staged == null and .rollbackQueued == false)
    | .booted | select(.downloadOnly == false and .composefs.bootType == "Uki"
      and .composefs.bootloader == "systemd" and .composefs.missingVerityAllowed == false
      and .image.image.transport == "registry")
    | [.composefs.verity, .image.image.image, .image.imageDigest] | @tsv'
}

layer_manifest() {
  local dir=$1 cert=$2
  openssl dgst -sha256 -verify <(openssl x509 -in "$cert" -pubkey -noout) \
    -signature "$dir/manifest.sig" "$dir/manifest" >/dev/null ||
    yubiOS_die "RPM_LAYER_FAIL owner manifest signature"
}

# Verify the signed manifest against the deployment bootc actually imported.
# Never consult a tag or the live /usr overlay to prove package installation.
layer_verify() {
  local role=$1 d=$2 dir=$3 locked=$4 root signer manifest uki packages pkg
  [[ "$d" =~ ^[0-9a-f]{128}$ ]] || yubiOS_die "RPM_LAYER_FAIL invalid root"
  uki="$ESP/EFI/Linux/bootc/bootc_composefs-$d.efi"
  require_binding "$role" "$d" owner
  signer=$(pe_signer "$uki")
  layer_cert "$signer"
  "$BINDING" pair "$d" "$(<"$dir/v2")" "$uki"
  layer_manifest "$dir" "$KEYDIR/$signer.crt"
  manifest=$(sha256sum < "$dir/manifest")
  bootc status --json | jq -e --arg role "$role" --arg d "$d" --arg ref "$(<"$dir/tag")" \
    --arg digest "sha256:${manifest%% *}" --argjson locked "$locked" '
    .status[$role] | .composefs.verity == $d and .composefs.bootType == "Uki"
      and .composefs.missingVerityAllowed == false and .composefs.bootloader == "systemd"
      and .image.imageDigest == $digest and .image.image.transport == "containers-storage"
      and .image.image.image == $ref and .downloadOnly == $locked' >/dev/null ||
    yubiOS_die "RPM_LAYER_FAIL $role bootc image, root or lock mismatch"
  root=$(deployment_root "$d")
  [[ -n $root && -s $dir/packages && -f $root/usr/share/rpm/rpmdb.sqlite ]] ||
    yubiOS_die "RPM_LAYER_FAIL cannot open deployment database"
  cmp "$dir/packages" "$root/usr/lib/yubiOS/layered-rpms"
  packages=$(rpm --dbpath "$root/usr/share/rpm" -qa --qf '%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}\n')
  while IFS= read -r pkg; do
    grep -Fxq -- "$pkg" <<< "$packages" || yubiOS_die "RPM_LAYER_FAIL missing $pkg"
  done < "$dir/packages"
  yubiOS_milestone "RPM_LAYER_VERIFIED deployment=$role digest=$d manifest=sha256:${manifest%% *} signer=$signer"
}

layer_check_stage() {
  local d=$1 current=$2 locked=$3
  bootc status --json | jq -e --arg d "$current" --arg s "$d" --argjson locked "$locked" '
    .status | .booted.composefs.verity == $d and .rollbackQueued == false
      and .staged.composefs.verity == $s and .staged.downloadOnly == $locked' >/dev/null ||
    yubiOS_die "RPM_LAYER_FAIL deployment changed while staging"
  [[ $(staged_entry_for_digest "$d") == "$ESP/loader/entries.staged/"* ]] ||
    yubiOS_die "RPM_LAYER_FAIL missing staged boot menu"
  require_binding booted "$current" owner
  require_staged_binding "$d" "$current" owner
  [[ $(bootcount_of "$(staged_entry_for_digest "$current")") == blessed ]] ||
    yubiOS_die "RPM_LAYER_FAIL fallback must be blessed"
}

layer_cleanup() {
  local rc=$?
  trap - EXIT
  if [[ -n $layer_mount ]]; then podman image unmount "$layer_mount" >/dev/null || true; fi
  if [[ $keep_tag == no ]]; then podman image rm --no-prune "$layer_tag" >/dev/null 2>&1 || true; fi
  podman image rm --no-prune "$layer_tag-root" >/dev/null 2>&1 || true
  rm -rf -- "$layer_work"
  umount_deployment_roots
  if (( rc )); then
    yubiOS_warn "RPM layer incomplete. Stay on this boot and inspect bootc status --json. Never unlock an unverified download."
  fi
  exit "$rc"
}

cmd_layer() {
  need_root layer
  if [[ $# -eq 0 || -n $OPT_IMAGE || -n $OPT_CHANNEL ]]; then usage; fi
  umask 077
  local initial current ref digest base image root measured svn selected cert uri signer out d v2
  local candidate manifest src armed receipt bootid
  layer_lockdown
  initial=$(layer_base) || yubiOS_die "Need a sealed registry boot with no pending deployment or rollback"
  read -r current ref digest <<< "$initial"
  [[ "$current" =~ ^[a-f0-9]{128}$ && "$digest" =~ ^sha256:[0-9a-f]{64}$ &&
     "$ref" =~ ^[a-zA-Z0-9][a-zA-Z0-9._:/@-]*/[a-zA-Z0-9._:/@-]+$ ]] || yubiOS_die "Invalid booted image reference"
  require_binding booted "$current" owner
  [[ $(bootcount_of "$(entry_for_digest "$current")") == blessed ]] || yubiOS_die "Finish the current trial boot first"
  bootid=$(<"$BOOT_ID_FILE")
  [[ -n $bootid ]] || yubiOS_die "Missing boot ID"
  base="$(image_repo "$ref")@$digest"
  image=$(podman pull --quiet "$base")
  [[ $image =~ ^(sha256:)?[0-9a-f]{64}$ ]] || yubiOS_die "Invalid base image ID"
  layer_tag="localhost/yubios-reseal:$(cat /proc/sys/kernel/random/uuid)"
  layer_work=$(mktemp -d "$(realpath -e /var/tmp)/yubios-layer.XXXXXXXX")
  layer_mount='' keep_tag=no
  trap layer_cleanup EXIT
  root=$(podman image mount "$image")
  layer_mount=$image
  measured=$(TMPDIR="$layer_work" bootc container compute-composefs-digest --erofs-version v1 "$root")
  [[ "$measured" == "$current" ]] || yubiOS_die "RPM_LAYER_FAIL base differs from the booted root"
  svn=$(podman image inspect --format '{{index .Labels "org.yubios.svn"}}' "$image")
  if [[ ! $svn =~ ^[0-9]{1,9}$ ]] || ! grep -Fxq "YUBIOS_SVN=$svn" "$root/usr/lib/os-release"; then
    yubiOS_die "Base SVN missing or inconsistent"
  fi
  svn_gate "$base" "$svn" UPGRADE
  podman image unmount "$image" >/dev/null
  layer_mount=''
  "$LAYER_BUILDER" "$image" "$layer_tag" "$layer_work" prepare "$@"
  out="$layer_work/out"
  d=$(<"$out/v1")
  v2=$(<"$out/v2")
  [[ "$(<"$out/before")" == "$current" && "$d" != "$current" && "$d" =~ ^[0-9a-f]{128}$ &&
     "$v2" =~ ^[0-9a-f]{128}$ && "$v2" != "$d" && -s $out/packages ]] || yubiOS_die "Invalid layer measurements"
  "$BINDING" pair "$d" "$v2" "$out/unsigned.efi"
  yubiOS_log "Packages to sign on $base (composefs $d)"
  cat "$out/packages"
  yubiOS_pkcs11_env "" || yubiOS_die "Missing YubiKey PKCS#11 module"
  selected=$(yubiOS_select_db_signer "$KEYDIR") || yubiOS_die "Insert the enrolled primary or backup key"
  IFS=$'\t' read -r cert uri signer <<< "$selected"
  layer_cert "$signer"
  [[ $uri == pkcs11:* ]] || yubiOS_die "Expected a PIV key"
  cp "$cert" "$out/db.crt"
  systemd-sbsign sign --private-key "$uri" --private-key-source provider:pkcs11 \
    --certificate "$cert" --certificate-source file --output "$out/new.efi" "$out/unsigned.efi"
  sbverify --cert "$cert" "$out/new.efi"
  "$BINDING" pair "$d" "$v2" "$out/new.efi"
  "$LAYER_BUILDER" "$image" "$layer_tag" "$layer_work" finish
  candidate=$(<"$out/candidate")
  [[ $candidate =~ ^(sha256:)?[a-f0-9]{64}$ ]] || yubiOS_die "Invalid image ID"
  skopeo inspect --raw "containers-storage:$layer_tag" > "$out/manifest"
  [[ $(jq -er '.config.digest' "$out/manifest") == "sha256:${candidate#sha256:}" ]] ||
    yubiOS_die "RPM_LAYER_FAIL candidate image changed"
  openssl dgst -sha256 -provider default -provider pkcs11 -sign "$uri" -out "$out/manifest.sig" "$out/manifest"
  layer_manifest "$out" "$cert"
  manifest=$(sha256sum < "$out/manifest")
  printf '%s\n' "$layer_tag" > "$out/tag"
  mkdir -p "$LAYER_DIR"
  receipt="$LAYER_DIR/$d"
  [[ ! -e $receipt ]] || yubiOS_die "An owner receipt already exists for $d"
  [[ $(layer_base) == "$initial" ]] || yubiOS_die "Base or pending deployment changed during build"
  clear_etc_ima_xattr_for_merge strict
  bootc switch --download-only --transport containers-storage "$layer_tag"
  layer_check_stage "$d" "$current" true
  cmp "$out/new.efi" "$ESP/EFI/Linux/bootc/bootc_composefs-$d.efi"
  layer_verify staged "$d" "$out" true
  sync_deployment_ukis "$d" yubios-rpm-layer --drivers-only
  [[ ${ima_driver_sync:?} == verified ]] || yubiOS_die "RPM_LAYER_FAIL IMA driver $ima_driver_sync"
  armed=$(arm_staged_boot_counter "$d")
  [[ $armed == *"+$BOOT_TRIES.conf" ]] || yubiOS_die "RPM_LAYER_FAIL cannot arm trial"
  sync -f "$ESP"

  # Publish evidence before removing bootc's finalization lock. No private key
  # or mutable root is needed by the next boot's health check.
  src=$(mktemp -d "$LAYER_DIR/.pending.XXXXXXXX")
  cp "$out"/{v2,tag,packages,manifest,manifest.sig} "$src/"
  printf '%s\n' "$ref" > "$src/upstream"
  mv -T "$src" "$receipt"
  write_state "$d" "$current" "$bootid"
  sync -f "$STATE"
  layer_check_stage "$d" "$current" true
  layer_driver_readback
  keep_tag=yes
  bootc switch --from-downloaded
  layer_check_stage "$d" "$current" false
  layer_verify staged "$d" "$receipt" false
  [[ $(staged_entry_for_digest "$d") == "$ESP/loader/entries.staged/$armed" ]] ||
    yubiOS_die "RPM_LAYER_FAIL lost trial counter"
  yubiOS_milestone "RPM_LAYER_STAGED digest=$d manifest=sha256:${manifest%% *} signer=piv-slot-9a:$signer rollback=$current tries=$BOOT_TRIES entry=$armed ima_driver_sync=verified"
}

is_layer() {
  [[ -e "$LAYER_MARKER" || ( "$1" =~ ^[0-9a-f]{128}$ && -d "$LAYER_DIR/$1" ) ]]
}

layer_driver_readback() {
  local driver hash expected
  case "${YUBIOS_ARCH:-$(uname -m)}" in
    aarch64|arm64) driver=yubios-ima-mokvar-aa64.efi ;;
    x86_64|amd64) driver=yubios-ima-mokvar-x64.efi ;;
    *) yubiOS_die "Unsupported architecture" ;;
  esac
  owner_signed "$ESP/EFI/systemd/drivers/$driver" || yubiOS_die "RPM_LAYER_FAIL driver signature"
  expected=$(sed -n 's/^layer_driver_sha256=//p' "$STATE")
  hash=$(sha256sum < "$ESP/EFI/systemd/drivers/$driver")
  [[ "${hash%% *}" == "$expected" ]] || yubiOS_die "RPM_LAYER_FAIL changed IMA driver"
}

cmd_verify_layer() {
  need_root verify-layer
  local d prior
  d=$(booted_cmdline_digest)
  layer_lockdown
  layer_verify booted "$d" "$LAYER_DIR/$d" false
  if [[ $(bootcount_of "$(entry_for_digest "$d")") != blessed ]] ||
     grep -Fxq "staged_digest=$d" "$STATE"; then
    # Use the current transaction. A later rollback into this same layer
    # can have a different fallback and a freshly signed driver.
    prior=$(sed -n 's/^layer_boot_id=//p' "$STATE")
    [[ -n $prior && -r "$BOOT_ID_FILE" && "$prior" != "$(<"$BOOT_ID_FILE")" ]] ||
      yubiOS_die "RPM_LAYER_FAIL trial has not rebooted"
    grep -Fxq "staged_digest=$d" "$STATE" || yubiOS_die "RPM_LAYER_FAIL unexpected trial"
    layer_check_order "$d" "$(sed -n 's/^rollback_digest=//p' "$STATE")"
    layer_driver_readback
  fi
  yubiOS_milestone "RPM_LAYER_BOOT_OK digest=$d"
}

layer_check_order() {
  local d=$1 prev=$2
  bootc status --json | jq -e --arg d "$d" --arg prev "$prev" '
    .status | .booted.composefs.verity == $d and .rollback.composefs.verity == $prev
      and .staged == null and .rollbackQueued == false' >/dev/null ||
    yubiOS_die "RPM_LAYER_FAIL unexpected boot or fallback"
  require_binding rollback "$prev" owner
}

# bootc rollback swaps the two live entries and toggles an existing request.
# Check both sides and the driver before changing the boot order.
layer_rollback() {
  local current=$1 target=$2 svn bootid
  local -a entries_live=("$ESP"/loader/entries/*.conf)
  [[ $target =~ ^[0-9a-f]{128}$ && $current =~ ^[0-9a-f]{128}$ &&
     $current != "$target" && ${#entries_live[@]} == 2 ]] ||
    yubiOS_die "RPM_LAYER_FAIL need two distinct live deployments"
  layer_lockdown
  layer_check_order "$current" "$target"
  if [[ -d $LAYER_DIR/$current ]]; then
    grep -Fxq "rollback_digest=$target" "$STATE" || yubiOS_die "Unexpected layer rollback target"
  fi
  if [[ -d $LAYER_DIR/$target ]]; then
    layer_verify rollback "$target" "$LAYER_DIR/$target" false
  fi
  require_binding booted "$current" owner
  svn=$(deployment_svn "$target")
  [[ $svn =~ ^[0-9]{1,9}$ ]] || yubiOS_die "Rollback SVN unavailable"
  svn_gate "rollback:$target" "$svn" ROLLBACK
  clear_etc_ima_xattr_for_merge strict
  sync_deployment_ukis "$target" yubios-rollback --drivers-only
  [[ $ima_driver_sync == verified ]] || yubiOS_die "RPM_LAYER_FAIL rollback driver $ima_driver_sync"
  bootid=$(<"$BOOT_ID_FILE")
  [[ -n $bootid ]] || yubiOS_die "Missing boot ID"
  bootc rollback
  bootc status --json | jq -e --arg target "$target" --arg current "$current" '
    .status | .rollbackQueued == true and .staged == null
      and .rollback.composefs.verity == $target and .booted.composefs.verity == $current' >/dev/null ||
    yubiOS_die "RPM_LAYER_FAIL rollback order not confirmed"
  require_binding rollback "$target" owner
  require_binding booted "$current" owner
  write_state "$target" "$current" "$bootid"
  sync -f "$ESP"
  sync -f "$STATE"
  yubiOS_milestone "ROLLBACK_STAGED target=$target signer=$(pe_signer "$ESP/EFI/Linux/bootc/bootc_composefs-$target.efi") from=$current ima_driver_sync=verified"
}
