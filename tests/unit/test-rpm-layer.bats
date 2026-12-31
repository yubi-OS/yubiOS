#!/usr/bin/env bats
# SPDX-License-Identifier: LGPL-2.1-or-later
# Exercise the actual CLI, signer selection, driver receipt and boot health.
# The image builder and PE signatures run separately in native hosted CI.
# shellcheck disable=SC2016
bats_require_minimum_version 1.5.0
stub() {
  printf '#!/bin/bash\nset -eu\necho "%s $*" >> "$W/log"\n%s\n' "$1" "$2" > "$W/bin/$1"
  chmod +x "$W/bin/$1"
}

setup() {
  export W="$BATS_TEST_TMPDIR" U="$PWD/usr/lib/yubiOS"
  export YUBIOS_NO_KMSG=1 YUBIOS_TEST_ALLOW_NONROOT=1 YUBIOS_LIB_SH="$U/lib.sh"
  export YUBIOS_STATE_DIR="$W/state" YUBIOS_EFIVARS="$W/vars" YUBIOS_ESP="$W/esp" YUBIOS_ESP_DIR="$W/esp"
  export YUBIOS_SB_KEYDIR="$W/keys" YUBIOS_SYSTEM_SB_KEYDIR="$W/ci"
  export YUBIOS_SB_ENROLLED_MARK="$W/state/.sb-enrolled" YUBIOS_PKCS11_LIB="$W/module"
  export YUBIOS_BOOT_ID_FILE="$W/boot-id" YUBIOS_PROC_CMDLINE="$W/cmdline"
  export YUBIOS_DEPLOY_ROOTS="$W/roots" YUBIOS_COMPOSEFS_REPO="$W/composefs"
  export YUBIOS_LAYER_BUILDER="$W/bin/builder" YUBIOS_UKI_BINDING_HELPER="$W/bin/binding"
  export YUBIOS_UKI_SYNC_SH="$U/uki/uki-sync-and-sign.sh" YUBIOS_IMA_ETC_CLEAN_SH="$W/bin/clean"
  export YUBIOS_RUN_DIR="$W/run" YUBIOS_TEE_PTA_HELPER="$W/missing"
  export YUBIOS_UPGRADE_SH="$U/yubios-upgrade.sh" YUBIOS_LAYER_MARKER="$W/marker"
  export YUBIOS_CRYPT_MAPPER="$W/crypt" YUBIOS_REBOOT_CMD=fake-reboot
  export YUBIOS_BLESS_BOOT_BIN="$W/bin/bless" YUBIOS_BOOT_ENTRIES_DIR="$W/other"
  export PATH="$W/bin:$PATH"
  export A B C ID DRIVER E D PKG REAL
  REAL=$(command -v openssl)
  A=$(printf 'a%.0s' {1..128})
  B=$(printf 'b%.0s' {1..128})
  C=$(printf 'c%.0s' {1..128})
  ID=$(printf 'd%.0s' {1..64})
  case "$(uname -m)" in
    x86_64) DRIVER=yubios-ima-mokvar-x64.efi ;;
    aarch64) DRIVER=yubios-ima-mokvar-aa64.efi ;;
    *) return 1 ;;
  esac
  PKG=layer-probe-1-1.noarch
  E="$W/esp/loader/entries"
  D="$W/esp/EFI/Linux/bootc"
  mkdir -p "$E" "$D" "$W"/{keys,state,vars,bin}
  touch "$W/module" "$YUBIOS_SB_ENROLLED_MARK" "$W/probe.rpm"
  echo first > "$W/boot-id"
  echo "composefs.digest=v1-sha512-12:$A" > "$W/cmdline"
  local root k g=8be4df61-93ca-11d2-aa0d-00e098032b8c gd=d719b2cb-3d3a-4596-a3bc-dad00e67656f
  for root in "$W/roots/$A" "$W/roots/$B"; do
    mkdir -p "$root"/usr/{lib/{systemd/boot/efi/drivers,yubiOS/ima},share/rpm}
    echo YUBIOS_SVN=1 > "$root/usr/lib/os-release"
    touch "$root/usr/lib/systemd/boot/efi/drivers/$DRIVER"
    echo driver > "$root/usr/lib/yubiOS/ima/$DRIVER.patched"
  done
  echo "$PKG" > "$W/roots/$B/usr/lib/yubiOS/layered-rpms"
  echo "$PKG" > "$W/roots/$B/usr/share/rpm/rpmdb.sqlite"
  printf '\007\0\0\0\0' > "$W/vars/SetupMode-$g"
  printf '\007\0\0\0\1' > "$W/vars/SecureBoot-$g"
  for k in PK KEK; do
    echo "$k" > "$W/keys/$k.esl"
    { printf '\007\0\0\0'; cat "$W/keys/$k.esl"; } > "$W/vars/$k-$g"
  done
  for k in db db-backup; do
    openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=$k/" \
      -keyout "$W/$k.key" -out "$W/keys/$k.crt" 2>/dev/null
    openssl x509 -in "$W/keys/$k.crt" -outform DER >> "$W/keys/db.esl"
  done
  { printf '\007\0\0\0'; cat "$W/keys/db.esl"; } > "$W/vars/db-$gd"
  export TOKEN=db
  printf '%s\nSIG:db.crt\n' "$A" > "$D/bootc_composefs-$A.efi"
  printf 'uki /EFI/Linux/bootc/bootc_composefs-%s.efi\n' "$A" > "$E/base.conf"
  printf '{"config":{"digest":"sha256:%s"}}' "$ID" > "$W/manifest"
  jq -n --arg d "$A" --arg i "sha256:$ID" '
    {status:{rollbackQueued:false,rollback:null,staged:null,booted:{
      downloadOnly:false,composefs:{verity:$d,bootType:"Uki",bootloader:"systemd",missingVerityAllowed:false},
      image:{image:{transport:"registry",image:"docker.io/0mniteck/yubios:dev"},imageDigest:$i}}}}' > "$W/status"

  stub ykman '[[ "$1" == list ]] && exit 0
    [[ "$*" == "piv keys export 9a "* ]]
    "$REAL" pkey -in "$W/$TOKEN.key" -pubout -out "$5"'
  stub openssl 'if [[ "$*" == "dgst -sha256 -provider default -provider pkcs11 -sign pkcs11:"* ]]; then
      shift 8; exec "$REAL" dgst -sha256 -sign "$W/$TOKEN.key" "$@"
    fi
    exec "$REAL" "$@"'
  stub systemd-sbsign '[[ $2 == --private-key && $3 == pkcs11:* && $5 == provider:pkcs11 ]]
    [[ ! -e $W/no-touch ]]
    { cat "${12}"; echo "SIG:$(basename "$7")"; } > "${11}"'
  stub sbverify 'grep -Fxq "SIG:$(basename "$2")" "$3"'
  stub clean 'true'
  stub binding 'case "$1" in
    cmdline) cut -d: -f2 "$2" ;;
    pair) grep -Fxq "$2 $3" "$4" ;;
    *) [[ ! -e $W/bad-verity || $1 != "$B" ]] && grep -q "^$1" "$2" ;;
  esac'
  stub podman 'case "$1 $2" in
    "pull --quiet") echo "$ID" ;;
    "image mount") echo "$W/roots/$A" ;;
    "image inspect") echo 1 ;;
    "image unmount"|"image rm") ;;
    *) exit 1 ;;
  esac'
  stub skopeo 'cat "$W/manifest"'
  stub builder 'out=$3/out
    case "$4" in
      prepare)
        [[ "$5" == "$W/probe.rpm" ]]
        mkdir "$out"
        echo "$A" > "$out/before"; echo "$B" > "$out/v1"; echo "$C" > "$out/v2"
        echo "$PKG" > "$out/packages"; echo "$B $C" > "$out/unsigned.efi" ;;
      finish) cp "$out/new.efi" "$W/new.efi"; echo "$ID" > "$out/candidate" ;;
      *) exit 1 ;;
    esac'
  stub rpm '[[ $1 == --dbpath && $2 == "$W/roots/$B/usr/share/rpm" ]]; cat "$2/rpmdb.sqlite"'
  stub bootc 'case "$1 ${2:-}" in
    "rollback ") jq ".status.rollbackQueued=true" "$W/status" > "$W/edit" ;;
    "status --json") jq ".spec.image = (.status.staged.image.image // .status.booted.image.image)" "$W/status"; exit ;;
    "container compute-composefs-digest") echo "${MEASURE:-$A}"; exit ;;
    "switch --download-only")
      [[ "$3 $4" == "--transport containers-storage" ]]
      mkdir "$E.staged"
      if [[ ! -e $W/no-fallback ]]; then cp "$E/base.conf" "$E.staged"; fi
      cp "$W/new.efi" "$D/bootc_composefs-$B.efi"
      echo "uki /EFI/Linux/bootc/bootc_composefs-$B.efi" > "$E.staged/new.conf"
      h=$(sha256sum < "$W/manifest")
      jq --arg b "$B" --arg t "$5" --arg h "sha256:${HASH:-${h%% *}}" ".status |=
        (.staged=.booted | .staged.downloadOnly=true | .staged.composefs.verity=\$b |
         .staged.image.image={transport:\"containers-storage\",image:\$t} | .staged.image.imageDigest=\$h)" "$W/status" > "$W/edit" ;;
    "switch --from-downloaded")
      [[ -e "$E.staged/new+3.conf" && -s "$W/state/layers/$B/manifest.sig" ]]
      jq ".status.staged.downloadOnly=false" "$W/status" > "$W/edit" ;;
    *) exit 1 ;;
  esac
  mv "$W/edit" "$W/status"'
  stub systemctl '[[ "$1" == get-default ]] && echo multi-user.target; exit 0'
  stub findmnt 'echo erofs'
  stub bless 'true'
  stub fake-reboot 'true'
}

stage_layer() {
  run "$YUBIOS_UPGRADE_SH" layer "$W/probe.rpm"
  [ "$status" -eq 0 ] || { echo "$output"; return 1; }
  [[ $output == *"RPM_LAYER_STAGED digest=$B"* && $output == *"signer=piv-slot-9a:$TOKEN"* ]]
  grep -Fxq "podman pull --quiet docker.io/0mniteck/yubios@sha256:$ID" "$W/log"
  grep -Fxq 'bootc switch --from-downloaded' "$W/log"
}

boot_layer() {
  jq '.status |= (.rollback=.booted | .booted=.staged | .staged=null)' "$W/status" > "$W/edit"
  mv "$W/edit" "$W/status"
  mv "$E" "$E.old"; mv "$E.staged" "$E"
  echo "composefs.digest=v1-sha512-12:$B" > "$W/cmdline"
  echo second > "$W/boot-id"
}

@test "layer: signed trial, reboot verification, health blessing and rollback on the native architecture" {
  stage_layer
  run "$YUBIOS_UPGRADE_SH" --verify
  [ "$status" -ne 0 ]
  [[ $output == *RPM_LAYER_PENDING* && $output != *ROLLED_BACK* ]]
  run "$YUBIOS_UPGRADE_SH" rollback
  [ "$status" -ne 0 ]
  [[ $output == *"Pending RPM trial"* ]]
  boot_layer
  run "$U/boot-health.sh"
  [ "$status" -eq 0 ] || { echo "$output"; return 1; }
  [[ $output == *"RPM_LAYER_BOOT_OK"* && $output == *"blessed=yes"* ]]
  run "$YUBIOS_UPGRADE_SH" --verify
  [ "$status" -eq 0 ]
  [[ $output == *"UPGRADE_BOOT_OK booted=$B"* ]]
  run "$YUBIOS_UPGRADE_SH" upgrade
  [ "$status" -ne 0 ]
  [[ $output == *"trusted registry"* ]]
  run "$YUBIOS_UPGRADE_SH" --rollback
  [ "$status" -eq 0 ] || { echo "$output"; return 1; }
  [[ $output == *"ROLLBACK_STAGED target=$A"* ]]
  run "$YUBIOS_UPGRADE_SH" --rollback
  [ "$status" -ne 0 ]
  [ "$(grep -cx 'bootc rollback' "$W/log")" -eq 1 ]
  jq '.status |= (.booted as $b | .booted=.rollback | .rollback=$b | .rollbackQueued=false)' "$W/status" > "$W/edit"
  mv "$W/edit" "$W/status"
  echo third > "$W/boot-id"; echo "composefs.digest=v1-sha512-12:$A" > "$W/cmdline"
  run "$U/boot-health.sh"
  [ "$status" -eq 0 ] || { echo "$output"; return 1; }
  [[ $output == *"UPGRADE_BOOT_OK booted=$A"* && $output == *BOOT_HEALTH_OK* ]]
  run "$YUBIOS_UPGRADE_SH" --verify
  [ "$status" -eq 0 ]
  [[ $output == *"UPGRADE_BOOT_OK booted=$A"* ]]
  # A later registry update can leave this same layer as the fallback.
  # A rollback to it must use that transition's new fallback and IMA receipt.
  mv "$W/roots/$A" "$W/roots/$C"
  sed -i "s/$A/$C/g" "$E/base.conf" "$W/cmdline" "$W/status"
  sed "s/$A/$C/g" "$D/bootc_composefs-$A.efi" > "$D/bootc_composefs-$C.efi"
  run "$YUBIOS_UPGRADE_SH" rollback
  [ "$status" -eq 0 ] || { echo "$output"; return 1; }
  jq '.status |= (.booted as $b | .booted=.rollback | .rollback=$b | .rollbackQueued=false)' "$W/status" > "$W/edit"
  mv "$W/edit" "$W/status"
  mv "$E/new.conf" "$E/new+3.conf"
  echo fourth > "$W/boot-id"; echo "composefs.digest=v1-sha512-12:$B" > "$W/cmdline"
  run "$U/boot-health.sh"
  [ "$status" -eq 0 ] || { echo "$output"; return 1; }
  [[ $output == *"RPM_LAYER_BOOT_OK"* && $output == *"blessed=yes"* ]]
}

@test "layer: backup signs, changed manifest prevents blessing and an exhausted trial reports fallback" {
  export TOKEN=db-backup
  stage_layer
  boot_layer
  echo x >> "$W/state/layers/$B/manifest"
  run "$U/boot-health.sh"
  [ "$status" -ne 0 ]
  [[ $output == *"owner manifest signature"* && $output == *BOOT_HEALTH_FAIL_REBOOT* ]]
  [ -f "$E/new+3.conf" ]
  run ! grep -q '^bless ' "$W/log"
  mv "$E/new+3.conf" "$E/new+0-3.conf"
  echo "composefs.digest=v1-sha512-12:$A" > "$W/cmdline"
  jq '.status |= (.booted as $b | .booted=.rollback | .rollback=$b | .rollbackQueued=true)' "$W/status" > "$W/edit"
  mv "$W/edit" "$W/status"
  run "$YUBIOS_UPGRADE_SH" --verify
  [ "$status" -ne 0 ]
  [[ $output == *UPGRADE_BOOT_ROLLED_BACK* && $output == *auto_fallback=yes* ]]
}

@test "layer: bad base, absent key, refused touch and existing stage never switch" {
  MEASURE=$C run "$YUBIOS_UPGRADE_SH" layer "$W/probe.rpm"
  [ "$status" -ne 0 ]
  [[ $output == *"base differs"* ]]
  TOKEN=missing run "$YUBIOS_UPGRADE_SH" layer "$W/probe.rpm"
  [ "$status" -ne 0 ]
  [[ $output == *"enrolled primary"* ]]
  touch "$W/no-touch"
  run "$YUBIOS_UPGRADE_SH" layer "$W/probe.rpm"
  [ "$status" -ne 0 ]
  grep -q '^systemd-sbsign ' "$W/log"
  jq '.status.staged=.status.booted' "$W/status" > "$W/edit"
  mv "$W/edit" "$W/status"
  run "$YUBIOS_UPGRADE_SH" layer "$W/probe.rpm"
  [ "$status" -ne 0 ]
  [[ $output == *"no pending"* ]]
  run ! grep -q '^bootc switch' "$W/log"
}

@test "layer: reject mismatched bootc manifest, missing fallback, wrong measurement and unavailable IMA driver while locked" {
  local reason
  for reason in manifest fallback measurement driver; do
    cp "$W/status" "$W/orig"
    case $reason in
      manifest) export HASH="$ID" ;;
      fallback) touch "$W/no-fallback" ;;
      measurement) touch "$W/bad-verity" ;;
      driver) rm "$W/roots/$B/usr/lib/yubiOS/ima/$DRIVER.patched" ;;
    esac
    run "$YUBIOS_UPGRADE_SH" layer "$W/probe.rpm"
    [ "$status" -ne 0 ]
    jq -e '.status.staged.downloadOnly == true' "$W/status"
    run ! grep -q 'bootc switch --from-downloaded' "$W/log"
    [ ! -e "$W/state/upgrade.state" ]
    unset HASH
    mv "$W/orig" "$W/status"
    rm -rf "$E.staged" "$W/no-fallback" "$W/bad-verity"
  done
}

@test "layer: reject missing RPM, altered UKI, disabled Secure Boot and an unrelated rollback" {
  stage_layer
  boot_layer
  : > "$W/roots/$B/usr/share/rpm/rpmdb.sqlite"
  run "$YUBIOS_UPGRADE_SH" --verify
  [ "$status" -ne 0 ]
  [[ $output == *"missing $PKG"* ]]
  echo "$PKG" > "$W/roots/$B/usr/share/rpm/rpmdb.sqlite"
  echo "$B $B" > "$D/bootc_composefs-$B.efi"
  echo SIG:db.crt >> "$D/bootc_composefs-$B.efi"
  run "$YUBIOS_UPGRADE_SH" verify-layer
  [ "$status" -ne 0 ]
  cp "$W/new.efi" "$D/bootc_composefs-$B.efi"
  sed -i "s/^rollback_digest=.*/rollback_digest=$C/" "$W/state/upgrade.state"
  run "$YUBIOS_UPGRADE_SH" rollback
  [ "$status" -ne 0 ]
  run ! grep -q '^bootc rollback' "$W/log"
  rm "$W/vars"/SecureBoot-*
  run "$YUBIOS_UPGRADE_SH" verify-layer
  [ "$status" -ne 0 ]
  [[ $output == *SB_LOCKDOWN_FAIL* ]]
}

@test "layer: a stale owner-signed IMA driver blocks blessing even with no reboot target" {
  stage_layer
  boot_layer
  echo altered >> "$W/esp/EFI/systemd/drivers/$DRIVER"
  run "$U/boot-health.sh"
  [ "$status" -ne 0 ]
  [[ $output == *"changed IMA driver"* && $output == *BOOT_HEALTH_FAIL_REBOOT* ]]
  rm "$E/base.conf"
  run "$U/boot-health.sh"
  [ "$status" -ne 0 ]
  [[ $output == *"BOOT_HEALTH_WARN"* ]]
  [ "$(grep -c '^fake-reboot ' "$W/log")" -eq 1 ]
  run ! grep -q '^bless ' "$W/log"
  grep -Fxq 'Requires=yubiOS-boot-health.service' usr/lib/systemd/system/boot-complete.target.d/yubiOS-boot-health.conf
}
